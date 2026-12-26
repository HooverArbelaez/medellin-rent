from .portal import page, make
from core import norm, number
import json

name = "Metrocuadrado"
host = "https://www.metrocuadrado.com"
sampled = True


def parse(s):
    for script in s.select("script"):
        if (
            "initialResults" not in script.text
            or "self.__next_f.push(" not in script.text
        ):
            continue
        part = json.loads(script.text.split("push(", 1)[1].rsplit(")", 1)[0])[1]
        if '"initialResults":{' not in part:
            continue
        results = json.JSONDecoder().raw_decode(part.split('"initialResults":', 1)[1])[
            0
        ]
        for x in results["results"]:
            if (
                norm((x.get("mciudad") or {}).get("nombre")) != "medellin"
                or norm((x.get("mtipoinmueble") or {}).get("nombre")) != "apartamento"
                or norm(x.get("mtiponegocio")) != "arriendo"
            ):
                continue
            path = x.get("link") or ""
            if not path.startswith("/inmueble/arriendo-apartamento-"):
                continue
            fee = number((x.get("data") or {}).get("mvaloradministracion"))
            r = make(
                name,
                host,
                x["midinmueble"],
                path,
                x.get("mbarrio"),
                x.get("marea"),
                number(x.get("mvalorarriendo")),
                str(x.get("title") or "") + " " + str(x.get("comment") or ""),
                bedrooms=number(x.get("mnrocuartos")),
                bathrooms=number(x.get("mnrobanos")),
                parking=number(x.get("mnrogarajes")),
                estrato=number(x.get("estrato")),
                admin=fee if fee and fee > 0 else None,
            )
            if r:
                yield r
        return
    raise RuntimeError("No public results in page")


def collect():
    return parse(page(host, "/apartamentos/arriendo/medellin/"))
