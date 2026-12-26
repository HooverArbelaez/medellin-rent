from bs4 import BeautifulSoup
from core import listing, norm, number, re
from httpclient import Client, UnavailableListing
from urllib.parse import unquote


def parse(html, i, name, host):
    s = BeautifulSoup(html, "html.parser")
    if not s.h1:
        raise ValueError("Missing heading")
    heading = norm(s.h1.get_text(" ", strip=True))
    if not s.select_one("table tr td"):
        return compact(s, i, name, host, heading)
    d = {
        norm(a.text): b.get_text(" ", strip=True)
        for tr in s.select("table tr")
        if len(pair := tr.select("td")) == 2
        for a, b in [pair]
    }
    if d.get("codigo") != i or not s.h1:
        raise ValueError("Listing layout changed")
    title = s.h1.get_text(" ", strip=True)
    t = (
        norm(s.get_text(" ", strip=True).split(title, 1)[-1])
        .split("¿te gusta")[0]
        .split("te gusta este inmueble")[0]
    )
    if norm(d.get("municipio")) != "medellin" or not re.match(
        "(apartamento|amoblados) para arriendo", norm(title)
    ):
        return
    if norm(title).startswith("amoblados") and not re.search(
        r"\b(apartamento|apto)\b", t
    ):
        return

    def count(k):
        m = re.search(k + r":\s*(\d+)", t)
        return int(m[1]) if m else None

    park = next(
        (j for j, w in enumerate(["sin", "un", "dos", "tres"]) if w + " garaje" in t),
        None,
    )
    area = re.split("[mM]", d["area"])[0].strip().replace(".", ",")
    return listing(
        name,
        i,
        host + "/inmueble/" + i,
        d.get("barrio"),
        area,
        d.get("precio"),
        title + " " + t,
        estrato=number(d.get("estrato")),
        bedrooms=count("alcobas"),
        bathrooms=count("banos"),
        parking=park,
        title=(
            title
            if re.fullmatch(r"[\w ]+, Código \d+", title)
            else "Apartamento en arriendo " + i
        ),
    )


def collect(name, host):
    c = Client(host)
    m = unquote(c.get("/sitemap.xml"))
    if re.search("terminos|condiciones-de-uso", norm(m)):
        raise RuntimeError("Review new terms")
    ids = sorted(
        set(
            re.findall(
                r"/inmueble/(\d+)-(?:apartamento|amoblados)-arriendo-medellin-", norm(m)
            )
        ),
        reverse=True,
    )
    if not ids:
        raise RuntimeError("Zero candidate URLs")
    missing = 0
    for i in ids:
        try:
            page = c.get("/inmueble/" + i)
        except UnavailableListing:
            missing += 1
            if missing > max(1, len(ids) // 5):
                raise RuntimeError("Multiple catalog redirects. Scan incomplete.")
            continue
        r = parse(page, i, name, host)
        if r:
            yield r


def compact(s, i, name, host, heading):
    """Parse only the current property. Never retain the contact block."""
    t = re.sub(r"\s+", " ", s.get_text(" ", strip=True))
    t = t.split(s.h1.get_text(" ", strip=True), 1)[-1]
    if heading == "apartamento en arriendo":
        # The agency places its facts panel after the related-property section.
        t = re.sub(
            r"Propiedades relacionadas.*?(?=Medell[ií]n, [^$]{1,70}\$[\d.,]+ C[oó]digo "
            + i
            + r"\b)",
            " ",
            t,
            flags=re.I,
        )
    t = re.split(
        r"Datos de contacto|Contáctenos|Propiedades relacionadas|Inmuebles similares",
        t,
        flags=re.I,
    )[0]
    if heading.startswith("apartamento disponible para el arriendo"):
        if not re.search(r"codigo:\s*" + i + r"\b", heading):
            raise ValueError("Unexpected ID")
        m = re.search(
            r"^\s*Medell[ií]n,\s*([^$]{1,70})\s*(\$[\d.,]+)\s+[ÁA]rea\s+([\d.,]+)\s*m",
            t,
            re.I,
        )
    elif heading == "apartamento en arriendo":
        m = re.search(
            r"Medell[ií]n,\s*([^$]{1,70})\s*(\$[\d.,]+)\s+C[oó]digo\s+"
            + i
            + r"\s+Destinaci[oó]n Arriendo Tipo Apartamento .{0,100}?[ÁA]rea\s+([\d.,]+)\s*m",
            t,
            re.I,
        )
    else:
        if not heading.startswith("apartamento"):
            return
        raise ValueError("Unknown apartment layout")
    if not m:
        if not re.search(r"en medellin\b", norm(s.title.get_text())):
            return
        raise ValueError("Unverified property data")

    def field(k):
        match = re.search(r"\b(?:" + k + r")\s*:?\s*(\d+)\b", norm(t)[m.start() :])
        return int(match[1]) if match else None

    return listing(
        name,
        i,
        host + "/inmueble/" + i,
        m[1].strip(),
        m[3].replace(".", ","),
        m[2],
        t,
        bedrooms=field("habitaciones|alcobas"),
        bathrooms=field("banos"),
        parking=field("garajes"),
        estrato=field("estrato"),
    )
