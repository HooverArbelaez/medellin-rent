from bs4 import BeautifulSoup
from core import listing, norm, number, re, group
from httpclient import Client

name = "Santillana"
host = "https://inmobiliariasantillana.co"


def parse(page, i, area, price):
    s = BeautifulSoup(page, "html.parser")
    loc = s.select_one(".stl-fic-loc")
    if not loc or not s.h1:
        raise ValueError("Missing location")
    hood, _, city = loc.get_text(strip=True).rpartition("·")
    if norm(city) != "medellin":
        return
    t = norm(s.get_text(" ", strip=True))
    if "arriendo codigo " + i + " apartamento" not in t:
        return
    t = t.split("arriendo codigo " + i + " apartamento", 1)[1].split(
        "puntos de referencia"
    )[0]
    if "mensual" not in t:
        return

    def find(k):
        m = re.search(r"(\d+) " + k, t)
        return int(m[1]) if m else None

    return listing(
        name,
        i,
        page_url(s),
        hood.split(",")[0].strip(),
        area,
        price,
        t,
        bedrooms=find("habitacion"),
        bathrooms=find("bano"),
        parking=find("parqueadero"),
        estrato=find("estrato"),
    )


def page_url(s):
    u = s.select_one("link[rel=canonical]")["href"]
    if not re.fullmatch(host + r"/propiedad/[\w%-]+/", u):
        raise ValueError("Unexpected listing link")
    return u


def collect():
    c = Client(host)
    policy = norm(
        BeautifulSoup(
            c.get("/politica-de-privacidad-y-cookies/"), "html.parser"
        ).get_text()
    )
    if "privacidad" not in policy or re.search(
        "scraping|robots|extraccion automatizada", policy
    ):
        raise RuntimeError("Review policy")
    path = "/arriendo/apartamentos/"
    seen = set()
    for n in range(1, 51):
        s = BeautifulSoup(
            c.get(path + ("?pag=" + str(n) if n > 1 else "")), "html.parser"
        )
        cards = s.select("article.stl-card")
        if not cards:
            raise ValueError("Empty page")
        for a in cards:
            text = a.get_text(" ", strip=True)
            i, price = re.search(r"Arriendo N° (\d+) (\$[\d.]+) al mes", text).groups()
            if i in seen:
                raise RuntimeError("Overlapping pages")
            seen.add(i)
            area = re.search(r"([\d,]+) m²", text)
            if not area or not group(number(area[1])):
                continue
            url = a.select_one("a.stl-card-link")["href"]
            if not url.startswith(host + "/propiedad/"):
                raise ValueError("External link")
            row = parse(c.get(url[len(host) :]), i, area[1], price)
            if row:
                if row["url"] != url:
                    raise RuntimeError("Listing URL changed")
                yield row
        if not s.find("a", href=path + "?pag=" + str(n + 1)):
            return
    raise RuntimeError("Pagination limit")
