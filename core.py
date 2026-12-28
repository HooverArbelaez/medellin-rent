import json, re, unicodedata
from statistics import mean
from pathlib import Path

C = json.loads(Path("config.json").read_text())


def norm(s):
    return (
        unicodedata.normalize("NFD", str(s or ""))
        .encode("ascii", "ignore")
        .decode()
        .lower()
        .strip()
    )


def number(s):
    if isinstance(s, (int, float)):
        return s
    t = re.sub(r"(?i)cop|\$|\s|m[²2]", "", str(s)).replace("'", ".")
    if not re.fullmatch(r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?", t):
        return None
    v = float(t.replace(".", "").replace(",", "."))
    return int(v) if v.is_integer() else v


def within(x, limits):
    a, b = limits
    return x is not None and (a is None or x >= a) and (b is None or x <= b)


SOUTH = ("Caldas", "La Estrella", "Sabaneta", "Itagüí", "Envigado")


def group(x):
    return next((g for g, r in C["groups"].items() if within(x, r)), None)


def select(r):
    g = "C" if r.get("city") in SOUTH else group(r["area"])
    if (
        not g
        or g != "C" and C["neighborhoods"]
        and norm(r["neighborhood"]) not in map(norm, C["neighborhoods"])
    ):
        return False
    if C["rent_range"] != [None, None] and not within(r["rent"], C["rent_range"]):
        return False
    r["group"] = g
    p, a = r["rent"], r["area"]
    r["per_m2"] = round(p / a, 2) if p is not None and a else None
    r["total"] = (
        p
        if r["included"] is True
        else (
            p + r["admin"]
            if r["included"] is False and None not in (r["admin"], p)
            else None
        )
    )
    r["flag"] = ", ".join(
        k + " needs review"
        for k in ("rent", "area", "per_m2")
        if not within(r[k], C["review_" + k])
    )
    return True


def update(state, source, rows, day, sampled=False):
    records = state.setdefault("records", {})
    counts = state.setdefault("counts", {}).setdefault(source, [])
    seen = {source + ":" + r["id"]: r for r in rows}
    if not seen:
        return [], "ALERT zero listings. History frozen."
    if counts and len(seen) < mean(counts[-7:]) * 0.5:
        return [], "ALERT down over 50% from recent average. History frozen."
    first = not counts
    events = []
    for key, r in seen.items():
        old = records.get(key, {})
        history = old.get("history", [])[:]
        p = r["rent"]
        if not old or old["miss"] >= 3:
            events.append(("baseline" if first else "new", key, None))
        elif history and p is not None and p != history[-1][1]:
            events.append(("change", key, history[-1][1]))
        if p is not None and (not history or history[-1][1] != p):
            history.append([day, p])
        records[key] = dict(
            r,
            first_seen=old.get("first_seen", day),
            last_seen=day,
            miss=0,
            history=history,
        )
    for key, r in records.items():
        if r["source"] == source and key not in seen and r["miss"] < 3:
            if sampled:
                # The search ranking can change without availability changing.
                # Exclude from the current sample and retain the record indefinitely.
                r["outside_sample"] = True
                continue
            r["miss"] += 1
            if r["miss"] == 3:
                events.append(("gone", key, None))
    counts.append(len(seen))
    del counts[:-7]
    return events, "OK"


def duplicates(rows):
    indexes = {}
    for r in sorted(rows, key=lambda x: x["miss"]):
        r["duplicate"] = ""
        exact = r.get("shared_ref") or r["url"]
        sig = (r.get("city", "Medellín"),) + tuple(
            norm(int(r[k]) if isinstance(r[k], float) and r[k].is_integer() else r[k])
            for k in ("neighborhood", "area", "bedrooms", "bathrooms", "rent")
        )
        if exact in indexes:
            r["duplicate"] = "duplicate of " + indexes[exact]["url"]
        elif all(sig) and sig in indexes and indexes[sig]["source"] != r["source"]:
            r["duplicate"] = "possible duplicate of " + indexes[sig]["url"]
        indexes.setdefault(exact, r)
        indexes.setdefault(sig, r)


def listing(source, i, url, hood, area, price, body, **extra):
    text = norm(body)
    if re.search(
        r"vacacion|airbnb|por (?:dias?|noches?|semanas?)|temporada|corta estancia|renta corta|alquiler diario|arriendo diario|se arrienda habitacion",
        text,
    ):
        return
    if hood and (re.search(r"\d{6}|[@+]|^[-=]", hood) or len(hood) > 65):
        hood = None
    furnished = None
    if re.search(r"sin amoblar|no amoblad|sin muebles|desamoblad", text):
        furnished = "unfurnished"
    elif re.search(r"\bamoblad[oa]s?\b", text):
        furnished = "furnished"
    if re.search(r"(con o sin|opcional|o sin amoblar)", text):
        furnished = None
    if isinstance(price, str) and re.fullmatch(r"\$?\s*\d{1,3}(,\d{3})+", price):
        price = price.replace(",", "")
    r = dict(
        source=source,
        id=i,
        url=url,
        title="Apartamento en arriendo · Medellín · " + i,
        neighborhood=hood,
        comuna=None,
        estrato=None,
        area=number(area),
        rent=number(price),
        admin=None,
        included=None,
        bedrooms=None,
        bathrooms=None,
        parking=None,
        furnished=furnished,
    )
    fee = re.search(
        r"(?:administracion|admon)\s*(?:de|:|por|valor)?\s*\$\s*([\d.,]+\d)", text
    )
    if fee:
        value = fee[1]
        if re.fullmatch(r"\d{1,3}(,\d{3})+", value):
            value = value.replace(",", "")
        r["admin"] = number(value)
    if re.search(
        r"no incluye (?:la )?administracion|administracion (?:no incluida|aparte)|mas administracion",
        text,
    ):
        r["included"] = False
    elif re.search(r"incluye (?:la )?administracion|administracion incluida", text):
        r["included"] = True
    match = re.search(r"\bcomuna\s+(\d{1,2})\b", text)
    if match:
        r["comuna"] = int(match[1])
    r.update(extra)
    if r.get("city"):
        r["title"] = r["title"].replace("Medellín", r["city"])
    if select(r):
        return r

