import json, re
from bs4 import BeautifulSoup
from httpclient import Client
from core import SOUTH
from core import norm, number
from .portal import page, make, safe_label

name = "Fincaraíz"
host = "https://www.fincaraiz.com.co"
sampled = True


def parse(s, city=None):
    data = json.loads(s.select_one("#__NEXT_DATA__").string)["props"]["pageProps"][
        "fetchResult"
    ]["searchFast"]["data"]
    for x in data:
        loc = x.get("locations") or {}
        if [norm(i["name"]) for i in loc.get("city", [])] != [norm(city or "Medellín")]:
            continue
        if city and not any(slug.startswith("city-colombia-05-")
                            for slug in loc["city"][0].get("slug", [])):
            continue
        if (
            norm((x.get("property_type") or {}).get("name")) != "apartamento"
            or norm((x.get("operation_type") or {}).get("name")) != "arriendo"
        ):
            continue
        p = x.get("price") or {}
        if p.get("hidePrice") or str((p.get("currency") or {}).get("id")) != "4":
            continue
        specs = {v["field"]: v.get("value") for v in x.get("technicalSheet") or []}
        main = loc.get("location_main") or {}
        hood = (
            main.get("name") if main.get("location_type") == "neighbourhood" else None
        )
        communes = loc.get("commune") or []
        body = " ".join(str(x.get(k) or "") for k in ["title", "description"])
        extra = {}
        if city:
            hoods = loc.get("neighbourhood") or []
            if not hood and len(hoods) == 1:
                hood = hoods[0].get("name")
            extra = dict(city=city, **amenities(x, body))
        r = make(
            name + " " + city if city else name,
            host,
            x["id"],
            x.get("link") or "",
            hood,
            x.get("m2") or x.get("m2Built"),
            p.get("amount"),
            body,
            **extra,
            comuna=safe_label(communes[0].get("name")) if len(communes) == 1 else None,
            bedrooms=number(specs.get("bedrooms")),
            bathrooms=number(specs.get("bathrooms")),
            parking=number(specs.get("garage")),
            estrato=number(specs.get("stratum")),
        )
        if r:
            fee = number(specs.get("commonExpenses"))
            if fee and fee > 0:
                r["admin"] = fee
            yield r


def collect():
    return parse(page(host, "/arriendo/apartamentos/medellin/antioquia"))


def amenities(x, body):
    tags = {norm(f.get("name")) for f in x.get("facilities") or []}
    result = {}
    for key, label in dict(pool="piscina", green="zonas verdes", gym="gimnasio",
                           elevator="ascensor", balcony="balcon").items():
        negative = re.search(r"\b(?:sin|no tiene|no cuenta con|no hay) (?:el |la )?" + label + r"\b", norm(body))
        result[key] = ("Yes" if label in tags else None) if not negative else (
            None if label in tags else "No")
    return result


class SouthernPage:
    sampled = True

    def __init__(self, city):
        self.city = city
        self.name = name + " " + city

    def collect(self):
        global client
        if client is None:
            client = Client(host)
        slug = norm(self.city).replace(" ", "-")
        html = client.get("/arriendo/apartamentos/" + slug + "/antioquia")
        s = BeautifulSoup(html, "html.parser")
        if not s.title or norm(self.city) not in norm(s.title.text):
            raise RuntimeError("Unexpected city results")
        return parse(s, self.city)


client = None
south = [SouthernPage(city) for city in SOUTH]
