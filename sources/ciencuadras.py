import re, json
from core import norm, number
from .portal import page, make

name = "Ciencuadras"
host = "https://www.ciencuadras.com"
sampled = True


def parse(s):
    cards = {
        a["href"]: a.get_text(" ", strip=True)
        for a in s.select('a[href^="/inmueble/"]')
        if a.select_one("article")
    }
    for node in json.loads(s.select_one("#searchResults-schema").string)[
        "itemListElement"
    ]:
        x = node["item"]
        url = x["url"]
        if not url.startswith(host + "/inmueble/apartamento-en-arriendo-"):
            continue
        path = url[len(host) :]
        m = re.search(r"-medellin-(\d+)$", path)
        if not m:
            continue
        o = x["offers"]
        offered = o.get("itemOffered", {})
        if o.get("priceCurrency") != "COP" or offered.get("@type") != "Apartment":
            continue
        t = norm(cards.get(path, ""))
        loc = re.search(
            r"apartamento en arriendo medellin, (.+?)\s+\d+(?:[.,]\d+)?\s*m", t
        )
        if not loc:
            continue
        hood = loc[1].split(",")[-1].strip()
        if hood in ("otras", "otros", "medellin"):
            hood = None

        def val(k):
            a = re.search(k + r"\.?\s+(\d+)", t)
            return int(a[1]) if a else None

        r = make(
            name,
            host,
            m[1],
            path,
            hood,
            offered.get("floorSize", {}).get("value"),
            o.get("price"),
            t,
            bedrooms=val("habit"),
            bathrooms=number(offered.get("numberOfBathroomsTotal")),
            parking=val("garaje"),
        )
        if r:
            yield r


def collect():
    return parse(page(host, "/arriendo/apartamentos/medellin"))
