import json
from core import norm, number
from .portal import page, make, safe_label

name = "Fincaraíz"
host = "https://www.fincaraiz.com.co"
sampled = True


def parse(s):
    data = json.loads(s.select_one("#__NEXT_DATA__").string)["props"]["pageProps"][
        "fetchResult"
    ]["searchFast"]["data"]
    for x in data:
        loc = x.get("locations") or {}
        if [norm(i["name"]) for i in loc.get("city", [])] != ["medellin"]:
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
        r = make(
            name,
            host,
            x["id"],
            x.get("link") or "",
            hood,
            x.get("m2") or x.get("m2Built"),
            p.get("amount"),
            body,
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
