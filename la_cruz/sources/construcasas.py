from .client import Client, BeautifulSoup, re, norm
from parse import areas
from urllib.parse import unquote

name = "Construcasas"
host = "https://www.construcasas.com.co"


def collect():
    c = Client(host)
    c.check("/")
    xml = norm(unquote(c.get("/sitemap.xml")))
    if re.search("terminos|condiciones-de-uso", xml):
        raise PermissionError()
    candidates = re.findall(
        r"/inmueble/(\d+)-((?:apartamento|apartaestudio|casa|amoblados)-arriendo-medellin-[^<\s]+)",
        xml,
    )
    if not candidates:
        raise ValueError()
    for i, slug in dict(candidates).items():
        if "manrique" not in slug and not areas(slug.replace("-", " ")):
            continue
        url = host + "/inmueble/" + i
        s = BeautifulSoup(c.get(url), "html.parser")
        fields = {
            norm(a.text): b.get_text(" ", strip=True)
            for tr in s.select("tr")
            if len(cols := tr.select("td")) == 2
            for a, b in [cols]
        }
        if fields.get("codigo") != i or not s.h1:
            raise ValueError()
        t = (
            norm(s.get_text(" ", strip=True))
            .split(norm(s.h1.text), 1)[-1]
            .split("te gusta")[0]
        )
        if norm(fields.get("municipio")) != "medellin" or "arriendo" not in norm(
            s.h1.text
        ):
            continue
        if areas(t + " " + fields.get("barrio", "")):
            yield dict(
                Texto=s.h1.text + " " + t,
                Barrio=fields.get("barrio", ""),
                Canon=fields.get("precio"),
                m2=re.split("[mM]", fields.get("area", ""))[0],
                _url=url,
                _id=i,
                _agency=name,
            )
