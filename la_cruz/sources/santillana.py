from .client import Client, BeautifulSoup, re, norm
from parse import areas

name = "Santillana"
host = "https://inmobiliariasantillana.co"


def collect():
    c = Client(host)
    c.check("/", "/politica-de-privacidad-y-cookies/")
    root = BeautifulSoup(c.get("/"), "html.parser")
    paths = {"/arriendo/apartamentos/"}
    for a in root.select("a[href]"):
        path = a["href"].removeprefix(host)
        if re.fullmatch("/arriendo/(casas|apartaestudios)/", path):
            paths.add(path)
    seen = set()
    for path in sorted(paths):
        for n in range(1, 51):
            s = BeautifulSoup(
                c.get(path + ("?pag=" + str(n) if n > 1 else "")), "html.parser"
            )
            cards = s.select("article.stl-card")
            if not cards:
                raise ValueError()
            for card in cards:
                t = card.get_text(" ", strip=True)
                i, price = re.search(r"Arriendo N° (\d+) (\$[\d.]+) al mes", t).groups()
                if i in seen:
                    raise ValueError()
                seen.add(i)
                if "manrique" not in norm(t) and not areas(t):
                    continue
                url = card.select_one("a.stl-card-link")["href"]
                page = BeautifulSoup(c.get(url), "html.parser")
                hood, _, city = (
                    page.select_one(".stl-fic-loc").get_text(strip=True).rpartition("·")
                )
                if norm(city) != "medellin":
                    continue
                body = (
                    norm(page.get_text(" ", strip=True))
                    .split("arriendo codigo " + i, 1)[1]
                    .split("puntos de referencia")[0]
                )
                if areas(hood + " " + body):
                    # Only retain links containing a property number and no free-text slug
                    safe = (
                        url
                        if re.fullmatch(re.escape(host) + "/propiedad/" + i + "/?", url)
                        else None
                    )
                    yield dict(
                        Texto="arriendo " + body,
                        Barrio=hood,
                        Canon=price,
                        _agency=name,
                        _id=i,
                        _url=safe,
                    )
            if not any(
                a["href"].removeprefix(host) == path + "?pag=" + str(n + 1)
                for a in s.select("a[href]")
            ):
                break
        else:
            raise ValueError()
