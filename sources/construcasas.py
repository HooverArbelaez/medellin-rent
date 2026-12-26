from bs4 import BeautifulSoup
from core import listing, norm, number, re
from httpclient import Client
from urllib.parse import unquote

name = "Construcasas"
host = "https://www.construcasas.com.co"


def parse(html, i):
    s = BeautifulSoup(html, "html.parser")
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


def collect():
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
    for i in ids:
        r = parse(c.get("/inmueble/" + i), i)
        if r:
            yield r
