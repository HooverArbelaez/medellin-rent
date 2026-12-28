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
    fields = "source id url title city pool green gym elevator balcony neighborhood comuna estrato area rent admin included total per_m2 bedrooms bathrooms parking furnished first_seen last_seen history group flag duplicate miss".split()
    writer = csv.DictWriter(data, fields, extrasaction="ignore")
    writer.writeheader()
    for r in active:
        writer.writerow(dict(r, city=r.get("city", "Medellín"), history=json.dumps(r["history"])))
    out = [
        '<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="font:15px/1.5 Arial;color:#163445;max-width:610px;margin:auto;padding:12px"><h2>Medellín &amp; South · '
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
    current = {g: sum(r["group"] == g for r in active) for g in [*C["groups"], "C"]}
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
        add(chart(items, {"A": "#22639c", "B": "#087b70"}[g]))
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
    south = sorted((r for r in clean if r["group"] == "C"), key=lambda r: r["rent"])
    add("<h2>Group C · Caldas &amp; nearby cities</h2>All apartment sizes · " + sample(len(south)))
    add(chart(south, "#97451b"))
    add(comparison(south))
    if ok:
        daily[day] = today
    home = C["home"]
    if None not in home.values():
        add("<h2>Your apartment</h2>")
        peers = [
            r
            for r in clean
            if r["group"] != "C" and norm(r["neighborhood"]) == norm(home["neighborhood"])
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


def chart(rows, color):
    prices = sorted(r["rent"] for r in rows)
    if not prices:
        return "<p>No verified rents available for this group.</p>"
    # Seven regular bins and an open upper tail for unusually expensive listings.
    from math import ceil
    top = prices[ceil(.95 * len(prices)) - 1]
    step = max(100000, ceil((top - prices[0]) / 600000) * 100000)
    start = prices[0] // step * step
    counts = [0] * min(8, int((prices[-1] - start) // step) + 1)
    for price in prices:
        counts[min(int((price - start) // step), len(counts) - 1)] += 1
    cells, labels = [], []
    for i, n in enumerate(counts):
        h = max(1, round(124 * n / max(counts))) if n else 0
        bar = (f'<table align="center" width="76%" cellpadding="0" cellspacing="0">'
               f'<tr><td height="{h}" bgcolor="{color}" style="font-size:1px;line-height:1px">&nbsp;</td></tr></table>') if n else ""
        cells.append(f'<td valign="bottom" align="center">{n}<br>{bar}</td>')
        label = f"{(start + i * step)/1e6:g}"
        labels.append(f'<td align="center">{label}{"+" if i == len(counts)-1 else ""}</td>')
    return (f'<p>Median <b>{money(median(prices))} COP</b> · {money(prices[0])} to {money(prices[-1])}</p>'
            '<small>Listings by monthly rent · millions of COP</small>'
            '<table width="100%" style="table-layout:fixed;font-size:13px"><tr>'
            + "".join(cells) + '</tr><tr bgcolor="#edf3f6">' + "".join(labels)
            + '</tr></table><small>Each band starts at the label and ends before the next. '
              'The last includes all higher rents.</small>')


def comparison(rows):
    if not rows:
        return ""
    out = ["<p>Fincaraíz · first results page per city. A dash means the ad did not confirm the detail. Tap a location to open the ad.</p>"]
    for city in SOUTH:
        group = [r for r in rows if r["city"] == city]
        out.append(f"<h3>{city} · {len(group)}</h3>")
        if not group:
            continue
        out.append('<table width="100%" cellpadding="3" cellspacing="0" style="font-size:12px;text-align:center">'
                   '<tr bgcolor="#dfe9ef"><th>Area<br>COP/mo</th><th>m²</th><th>Beds</th><th>Baths</th>'
                   '<th>Park</th><th>Pool</th><th>Green<br>areas</th><th>Gym</th><th>Lift</th><th>Balcony</th></tr>')
        for i, r in enumerate(group):
            bg = "f1f5f7" if i % 2 else "ffffff"
            place = escape(r["neighborhood"] or city)
            out.append(f'<tr bgcolor="#{bg}"><td align="left"><a href="{escape(r["url"])}">{place}</a><br>{money(r["rent"])}</td>')
            for k in "area bedrooms bathrooms parking pool green gym elevator balcony".split():
                out.append("<td>" + (str(r[k]) if r.get(k) is not None else "–") + "</td>")
            out.append("</tr>")
        out.append("</table>")
    return "".join(out)
