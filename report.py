from core import *
import csv, io
from statistics import median, quantiles
from html import escape
from datetime import date, timedelta
from collections import defaultdict, Counter

NA = "not stated"


def money(n):
    return f"{n:,.0f}" if n is not None else NA


def sample(n):
    return f"n={n}" + (" · low sample" if n < 5 else "")


def pct(x, y):
    return f"{100*(x/y-1):+.1f}%" if y and x is not None else NA


def quart(v):
    return quantiles(v, n=4, method="inclusive") if len(v) > 1 else v * 3


def link(r):
    return (
        '<a href="'
        + escape(r["url"])
        + '">'
        + escape(r["neighborhood"] or NA)
        + " #"
        + escape(r["id"])
        + "</a> · "
        + str(r["area"])
        + " m² · "
        + money(r["rent"])
        + " · "
        + (r["furnished"] or NA)
    )


def render(state, events, status, day, ok):
    rec = state.get("records", {})
    active = [
        r
        for r in rec.values()
        if not r.get("outside_sample") and r["miss"] < 3 and select(r)
    ]
    duplicates(active)
    clean = [
        r
        for r in active
        if not r["flag"] and not r["duplicate"] and not r["miss"] and r["source"] in ok
    ]
    data = io.StringIO()
    fields = "source id url title neighborhood comuna estrato area rent admin included total per_m2 bedrooms bathrooms parking furnished first_seen last_seen history group flag duplicate miss".split()
    writer = csv.DictWriter(data, fields, extrasaction="ignore")
    writer.writeheader()
    for r in active:
        writer.writerow(dict(r, history=json.dumps(r["history"])))
    out = [
        '<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="font:15px/1.5 Arial;color:#163445;max-width:610px;margin:auto;padding:12px"><h2>Medellín · '
        + day
        + "</h2>"
    ]
    add = out.append
    count = Counter(x[0] for x in events)
    add("<b>Monthly asking rents in COP. Signed lease prices are unknown.</b><br>")
    add(
        (
            "Baseline · " + str(count["baseline"]) + " listings"
            if count["baseline"]
            else (
                f"{count['new']} new · {count['change']} price changes · {count['gone']} no longer active"
                if events
                else (
                    "No changes detected."
                    if ok
                    else "No fresh inventory. Changes unknown."
                )
            )
        )
        + "<br>"
    )
    totals = state.setdefault("totals", {})
    yesterday = totals.get(str(date.fromisoformat(day) - timedelta(days=1)))
    current = {g: sum(r["group"] == g for r in active) for g in C["groups"]}
    add(f"{len(active)} active · {len(clean)} usable observations<br>")
    if (
        yesterday
        and sorted(ok) == yesterday["coverage"]
        and current.keys() == yesterday["groups"].keys()
    ):
        add(
            "Active vs yesterday · "
            + " · ".join(
                f"{g} {n-yesterday['groups'][g]:+d}" for g, n in current.items()
            )
            + "<br>"
        )
    if ok:
        totals[day] = {"coverage": sorted(ok), "groups": current}

    add(
        (
            "Some sources failed or returned incomplete data. "
            if any("ALERT" in x for x in status)
            else ""
        )
        + "See source coverage below. Changes use the last successful check.<br>"
    )
    add(
        "<small>The three portals contribute first-page samples only. Leaving those pages does not confirm removal. Unknown furnishing is separate. Unverified, flagged and duplicate rows are omitted from statistics. All active rows appear in the CSV.</small>"
    )
    daily = state.setdefault("daily", {})
    today = {}
    for g, (lo, hi) in C["groups"].items():
        items = [r for r in clean if r["group"] == g]
        add(
            f"<h2>Group {g} · {lo}"
            + (f"–{hi}" if hi else "+")
            + " m²</h2>"
            + sample(len(items))
        )
        for kind, label in [
            ("baseline", "Baseline"),
            ("new", "New listings"),
            ("change", "Price movements"),
            ("gone", "No longer active"),
        ]:
            if kind == "new" and count["baseline"] and not count["new"]:
                continue
            lines = []
            for k, key, old in events:
                r = rec[key]
                if kind != k or r["group"] != g:
                    continue
                lines.append(
                    link(r)
                    + (
                        " · "
                        + money(old)
                        + " → "
                        + money(r["rent"])
                        + " ("
                        + pct(r["rent"], old)
                        + ")"
                        if k == "change"
                        else ""
                    )
                    + " "
                    + r["flag"]
                    + " "
                    + escape(r.get("duplicate", ""))
                )
            if lines or kind in ("new", "change"):
                add(
                    "<h3>"
                    + label
                    + "</h3>"
                    + ("<br>".join(lines) or ("None observed" if ok else "Unavailable"))
                )
        cells = defaultdict(list)
        for r in items:
            cells[(r["furnished"] or NA, r["neighborhood"] or NA)].append(r)
        best = []
        markets = []
        for (f, h), rs in sorted(cells.items()):
            q, m, u = quart([r["rent"] for r in rs])
            unit = median(r["per_m2"] for r in rs)
            markets.append(
                '<tr><td style="border-top:1px solid #ccd;padding:5px">'
                + escape(h)
                + " · "
                + f
                + "<br>"
                + sample(len(rs))
                + '</td><td style="border-top:1px solid #ccd">'
                + money(m)
                + "<br>"
                + money(q)
                + " – "
                + money(u)
                + "<br>"
                + money(unit)
                + "/m²</td></tr>"
            )
            if len(rs) > 1 and h != NA:
                for r in rs:
                    best.append(
                        (
                            r["per_m2"] / unit,
                            link(r)
                            + "<br>"
                            + money(r["per_m2"])
                            + "/m² vs "
                            + money(unit)
                            + " median · "
                            + pct(r["per_m2"], unit)
                            + " · "
                            + sample(len(rs)),
                        )
                    )
        add(
            "<h3>Best value · up to ten</h3>"
            + ("<br>".join(s for _, s in sorted(best)[:10]) or "No matched peers.")
        )
        add(
            '<h3>Neighborhood market</h3><table width="100%" style="text-align:left;font-size:14px"><tr><th>Area and furnishing</th><th>Median<br>P25 – P75<br>Median per m²</th></tr>'
            + "".join(markets)
            + "</table>"
        )
        add("<h3>Median asking rent trends</h3>")
        for f in ["furnished", "unfurnished", NA]:
            prices = [r["rent"] for r in items if (r["furnished"] or NA) == f]
            key = g + f
            add(f + " · " + sample(len(prices)) + " · ")
            if prices:
                today[key] = [median(prices), len(prices), sorted(ok)]
                add(money(today[key][0]) + "<br>")
                for n in [7, 30]:
                    old = daily.get(
                        str(date.fromisoformat(day) - timedelta(days=n)), {}
                    ).get(key)
                    add(
                        str(n)
                        + "d "
                        + (
                            pct(today[key][0], old[0]) + " (" + sample(old[1]) + ")"
                            if old and old[2] == sorted(ok)
                            else "pending"
                        )
                        + " "
                    )
            else:
                add("no data")
            add("<br>")
    if ok:
        daily[day] = today
    home = C["home"]
    if None not in home.values():
        add("<h2>Your apartment</h2>")
        peers = [
            r
            for r in clean
            if norm(r["neighborhood"]) == norm(home["neighborhood"])
            and r["furnished"] == home["furnished"]
            and abs(r["area"] / home["area"] - 1) <= 0.25
        ]

        def distance(r):
            return (
                5 * abs(r["area"] / home["area"] - 1)
                + sum(
                    abs(r[k] - home[k]) if r[k] != None else 1
                    for k in ("bedrooms", "bathrooms", "parking", "estrato")
                )
                + (
                    abs(r["admin"] - home["admin"]) / 500000
                    if r["admin"] != None
                    else 1
                )
            )

        peers = sorted(peers, key=distance)[:10]
        add(sample(len(peers)) + "<br>")
        if peers:
            add(
                "Low / middle / high · "
                + " / ".join(
                    map(money, quart([r["per_m2"] * home["area"] for r in peers]))
                )
                + "<br>"
                + "<br>".join(map(link, peers))
            )
        else:
            add("No comparable listings.")
    add("<h2>Source status</h2>" + "<br>".join(map(escape, status)) + "</body></html>")
    return "".join(out), data.getvalue()
