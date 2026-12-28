import json, re, unicodedata, hashlib
from pathlib import Path

cfg = json.loads(Path("config.json").read_text())


def norm(x):
    return " ".join(
        unicodedata.normalize("NFKD", str(x))
        .encode("ascii", "ignore")
        .decode()
        .lower()
        .split()
    )


def digest(x):
    return hashlib.sha256(str(x).encode()).hexdigest()[:16]


def areas(t):
    t = re.sub(
        r"\b(?:no\.?|nro\.?|numero|n)\s*(?=[12]\b)", "", norm(t).replace("-", " ")
    )
    t = re.sub(r"\bii\b", "2", re.sub(r"\bi\b", "1", t))
    out = []
    for i, group in enumerate(cfg["areas"], 1):
        for a in group:
            key = norm(a).replace("no. ", "").replace("san jose ", "")
            if re.search(r"\b" + key + r"\b", t):
                out.append((a, i))
                t = re.sub(r"\b" + key + r"\b", " ", t)
    return out


def amount(x):
    m = re.fullmatch(r"\$?\s*(\d{1,3}(?:[., ]\d{3})+|\d{3,8})\s*(mil)?", norm(x))
    if m:
        v = int(re.sub(r"\D", "", m[1]))
        if v >= 100000000 or (m[2] and v >= 100000):
            return
        return v * 1000 if m[2] or 100 <= v <= 999 else v


money = r"\$?\s*(?:\d{1,3}(?:[., ]\d{3})+|\d{3,8})(?:\s*mil\b)?(?!\d|[.,]\d)"


def rent(t):
    t = norm(t)
    vals = set()
    for m in re.finditer(money, t):
        left = t[: m.start()].strip()
        right = t[m.end() :].strip()
        if re.search(
            r"(?:deposito|administracion|admin|servicios|cel|telefono|whatsapp|info|tel|contacto|calle|carrera)\s*[:$-]?\s*$",
            left,
        ) or re.match(r"(?:m2|metros|diarios|de deposito|de administracion)", right):
            continue
        if (
            re.search(
                r"(?:canon|mensual(?:idad)?|arriendo|alquiler|precio|valor|arrienda)\s*(?:de|por|en)?\s*[:=$-]?$",
                left,
            )
            or re.match(r"(?:al mes|mensual)", right)
            or (
                re.search(r"\b(?:arriendo|arrienda|alquilo|alquiler)\b", t)
                and (
                    "$" in m[0]
                    or "mil" in m[0]
                    or re.search(r"(?:^|[,;: ]+)(?:por|en)$", left)
                    or not right
                )
            )
        ):
            vals.add(amount(m[0]))
    if len(vals) == 1:
        return vals.pop()


def link(raw):
    m = re.fullmatch(
        r"https://(?:www\.|m\.)?facebook\.com/(marketplace/item/\d+|groups/\d+/posts/\d+)/?(?:\?.*)?",
        str(raw),
    )
    if m and not re.search(r"(?<!\d)3\d{9}(?!\d)", m[1]):
        return "https://www.facebook.com/" + m[1]


def extract(d):
    t = norm(str(d["Texto"]) + " " + str(d.get("Notas", "")))
    t = re.sub(
        r"\b(una?|dos|tres|cuatro|cinco) (?=habitacion|alcoba|cuarto|bano)",
        lambda m: dict(un="1", una="1", dos="2", tres="3", cuatro="4", cinco="5")[m[1]]
        + " ",
        t,
    )
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"(?<!\d)(?:\+?57[ -]*)?3(?:[ .-]*\d){9}(?!\d)", " ", t)

    def has(p):
        return re.search(p, t)

    if has(
        r"\b(?:santa cruz|comuna 2|venta|vendo|vende|local comercial|oficina|bodega|pieza|por dias?|diario|por noches?|airbnb|vacacional|temporada|busco|semanal)\b|(?:arriendo|arrienda|alquilo) (?:(?:una?|1) )?(?:habitacion|cuarto|alcoba|local)\b"
    ):
        return
    hint = norm(d.get("Barrio", ""))
    if re.search(r"\b(santa cruz|comuna 2)\b", hint):
        return
    found = set(areas(t) + areas(hint))
    if "Oriente" in cfg.get("excluded", []):
        remaining = re.sub(r"\bbello[ -]+oriente\b", "", t)
        if hint in ("oriente", "barrio oriente") or (
            re.search(r"\boriente\b", remaining) and (not found or re.search(r"\bbarrio oriente\b", remaining))
        ):
            return None
    hood, priority = next(iter(found)) if len(found) == 1 else (None, None)
    kind = next(
        (
            v
            for p, v in [
                (r"aparta ?estudio", "studio"),
                (r"\bcasa\b", "house"),
                (r"\b(?:apartamento|apto|aparta|apartamento)\b", "apartment"),
            ]
            if has(p)
        ),
        None,
    )

    def number(p, field=""):
        v = norm(d.get(field, ""))
        m = has(p)
        if not v and m:
            v = next(x for x in m.groups() if x)
        if re.fullmatch(r"\d{1,4}(?:[.,]\d{1,2})?", v):
            n = float(v.replace(",", "."))
            return int(n) if n.is_integer() else n

    def flag(pos, neg):
        return False if has(neg) else True if has(pos) else None

    def cost(key):
        m = has(key + r"\s*(?:de)?\s*[:=]?\s*(" + money + ")")
        return amount(m[1]) if m else None

    def doors(room):
        return flag(
            room + r".{0,14}con puertas?|con puertas? (?:en )?(?:las? |el )?" + room,
            room + r".{0,14}sin puertas?|sin puertas?.{0,35}" + room,
        )

    price = amount(d["Canon"]) if d.get("Canon") else rent(t)
    floor = number(r"piso\s*[:#]?\s*(\d{1,2})\b|\b(\d{1,2})(?:er|do|o)? piso")
    if has(r"primer(?:o)? piso"):
        floor = 1
    if has("segundo piso"):
        floor = 2
    low, high = cfg["review_bounds"]
    errors = []
    if (
        not hood
        or (hint and not areas(hint) and hint not in ("manrique", "medellin"))
        or has(r"cerca (?:de|a) " + r"(?:la cruz|la honda|bello oriente)")
    ):
        errors.append("verify location")
    if not d.get("_agency") and not d.get("Texto"):
        errors.append("missing post")
    if not kind:
        errors.append("verify residential type")
    if d.get("Canon") and rent(t) not in (None, price):
        errors.append("verify conflicting amounts")
    if price is None:
        errors.append("unclear monthly rent")
    elif not low <= price <= high:
        errors.append("unusual rent")
    if not has(r"arriend|alquil|canon|mensual|al mes") and not d.get("Canon"):
        errors.append("verify monthly rental")
    url = d.get("_url") or link(d.get("Enlace"))
    src = d.get("_agency") or (
        d.get("Fuente")
        if d.get("Fuente")
        in ["Facebook", "Marketplace", "WhatsApp", "Aviso", "Portal", "Otro"]
        else "Other"
    )
    return dict(
        source=src,
        listing_id=d.get("_id") or digest(url or (src, d["row"])),
        link=url,
        neighborhood=hood,
        priority=priority,
        type=kind,
        floor=floor,
        m2=number(r"(\d+(?:[.,]\d+)?)\s*(?:m2|metros)", "m2"),
        bedrooms=number(
            r"(\d+)\s*(?:habitaciones?|habitacion|alcobas?|hab\b|cuartos?)|(?:alcobas|habitaciones)\s*:?\s*(\d+)",
            "Alcobas",
        ),
        bathrooms=number(r"(\d+)\s*banos?|banos?\s*:?\s*(\d+)"),
        bedroom_doors=doors(r"(?:habitacion(?:es)?|alcobas?|cuartos?)"),
        bathroom_door=doors("banos?"),
        layout=(
            "separate"
            if has("cocina (?:separada|independiente|cerrada)")
            else (
                "combined"
                if has(
                    r"cocina (?:integrada|combinada|unida)|(?:sala y cocina|cocina y sala).{0,20}(?:mismo|un solo|un espacio|juntas)|sala cocina en un"
                )
                else None
            )
        ),
        finish=next(
            (
                v
                for p, v in [
                    ("cocina integral", "integral"),
                    ("baldosa", "tile"),
                    ("obra negra", "unfinished"),
                    ("obra gris", "gray finish"),
                    ("cocina sencilla", "basic"),
                ]
                if has(p)
            ),
            None,
        ),
        balcony=flag("balcon", "sin balcon|no tiene balcon"),
        patio=flag("patio", "sin patio"),
        laundry=flag("zona de ropas|lavadero|lavanderia", "sin zona de ropas"),
        utilities=(
            "independent"
            if has("servicios independientes")
            else "shared" if has("servicios compartidos") else None
        ),
        included=flag(
            "servicios (?:publicos )?incluidos|incluye servicios",
            "sin servicios|servicios (?:no incluidos|aparte)|no incluye servicios",
        ),
        furnished=flag(
            "amoblad|amueblad",
            "sin (?:amoblar|amueblar|muebles)|no amoblad|desamoblad|no amueblad",
        ),
        deposit=cost("deposito"),
        administration=cost("(?:administracion|admin)"),
        rent=price,
        review=", ".join(errors) or None,
    )
