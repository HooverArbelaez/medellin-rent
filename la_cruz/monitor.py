import csv, io, json
from datetime import date, timedelta
from statistics import median, quantiles
from parse import cfg, extract, digest
from sources import form
from probe import agencies, disabled


def age(today, s):
    return (today - date.fromisoformat(s)).days


def update(state, module, rows, today):
    name = module.name
    manual = name == "Form"
    keyday = today.isoformat()
    data = state.setdefault("listings", {})
    review = []
    hits = set()
    stamps = state.setdefault("stamps", {})
    parsed = []
    for d in rows:
        if manual:
            try:
                stamp = form.day(d["Fecha"])
                added = form.day(d["added"])
                if stamp > keyday:
                    raise ValueError()
                state["lastpost"] = max(state.get("lastpost", ""), added)
            except Exception:
                review.append("Form row %s — check date" % d["row"])
                continue
        else:
            stamp = keyday
        r = extract(d)
        if r is None:
            continue
        k = name + "-" + r["listing_id"]
        if manual:
            r["row"] = d["row"]
            if not r["link"] and len(str(d["Texto"]).split()) >= 6:
                from parse import norm

                r["repeat"] = digest(norm(d["Texto"]))
            if r["review"] and age(today, stamp) < 30:
                review.append(f"Form row {d['row']} — {r['review']}")
        hits.add(k)
        parsed.append((stamp, d.get("row", 0), k, r))
    for stamp, row, k, r in sorted(parsed, key=lambda x: x[:2]):
        if manual:
            token = digest((stamp, r))
            if stamps.get(str(row)) == token:
                continue
            stamps[str(row)] = token
        prev = data.get(k, {})
        if stamp < prev.get("last", ""):
            continue
        hist = prev.get("prices", [])
        if r["rent"] is not None and (not hist or hist[-1][1] != r["rent"]):
            hist.append([stamp, r["rent"]])
        data[k] = dict(
            r,
            channel=name,
            first=prev.get("first", stamp),
            last=stamp,
            prices=hist,
            misses=0,
        )
    if not manual:
        for k, r in data.items():
            if r["channel"] == name and k not in hits:
                r["misses"] = min(3, r["misses"] + 1)
    return len(hits), review


def group(data, today):
    output = {}
    for k, r in sorted(data.items(), key=lambda item: item[1]["last"], reverse=True):
        if r["neighborhood"] in cfg.get("excluded", []):
            continue
        if r["misses"] >= 3 or (r["channel"] == "Form" and age(today, r["last"]) >= 30):
            continue
        features = tuple(
            r[f]
            for f in ("neighborhood", "type", "m2", "bedrooms", "bathrooms", "rent")
        )
        key = (
            digest(features)
            if all(v is not None for v in features)
            else r.get("repeat", k)
        )
        if key in output:
            old = output[key]
            if any(
                old[f] != r[f] and None not in (old[f], r[f])
                for f in ("floor", "balcony", "layout", "included", "furnished")
            ):
                key = k
            else:
                old["also"] = (
                    old.get("also", "") + " " + r["source"] + " " + r["listing_id"]
                ).strip()
                old["review"] = old["review"] or r["review"]
                for f in ("furnished", "included", "layout", "finish", "link"):
                    if old[f] is None:
                        old[f] = r[f]
                continue
        output[key] = r.copy()
    return list(output.values())


def peers(rows, p, inc, today):
    profile = cfg["properties"][p]
    out = []
    for r in rows:
        if (
            r["review"]
            or r["priority"] not in (1, 2)
            or age(today, r["last"]) >= 90
            or r["included"] != inc
            or r["furnished"] is not False
        ):
            continue
        if p == "P1":
            if r["type"] != "house" and r["layout"] != "separate":
                continue
        elif (
            r["type"] not in ("studio", "apartment")
            or r["layout"] != "combined"
            or r["finish"] == "integral"
        ):
            continue
        out.append(r)

    def rank(r):
        return (
            r["priority"],
            sum(
                r.get(f) != profile[f]
                for f in (
                    "floor",
                    "balcony",
                    "bedrooms",
                    "utilities",
                    "bedroom_doors",
                    "bathroom_door",
                    "patio",
                    "finish",
                )
                if profile.get(f) != None
            ),
            abs((r["m2"] or 0) - profile["m2"]) if profile["m2"] else 0,
        )

    local = [r for r in out if r["priority"] == 1]
    return sorted(local if len(local) >= 3 else out, key=rank)[:30]


def cop(n):
    return f"COP {n:,.0f}" if n is not None else "not stated"


def label(r):
    return (
        r["source"] + " " + ("row " + str(r["row"]) if "row" in r else r["listing_id"])
    )


def report(state, today, status, review):
    day = today.isoformat()
    rows = group(state.get("listings", {}), today)
    prior = state.get("previous", {})
    base = "previous" not in state
    changes = []
    counts = [0, 0]
    now = {}
    for r in rows:
        k = r["channel"] + "-" + r["listing_id"]
        now[k] = r["rent"]
        if r["review"] and "row" not in r:
            review.append(label(r) + " — " + r["review"])
        if "also" in r:
            review.append(
                label(r) + " grouped with " + r["also"] + " — verify duplicate"
            )
        if r["priority"] not in (1, 2):
            continue
        if k not in prior:
            tag = "Baseline" if base else "New"
            counts[0] += 1
        elif prior[k] != r["rent"]:
            tag = cop(prior[k]) + " →"
            counts[1] += 1
        else:
            continue
        changes.append(
            f"{tag} {cop(r['rent'])} · {r['neighborhood']} · {label(r)}"
            + (" · furnished" if r["furnished"] else "")
            + (" · review" if r["review"] else "")
            + " "
            + (r["link"] or "")
        )
    retired = [
        label(r) + " no longer active"
        for k, r in state.get("listings", {}).items()
        if k in prior and r["misses"] == 3 and r["priority"] in (1, 2)
    ]
    if state.get("counts") or rows:
        state["previous"] = now
    weekly_old = state.get("weekly", {})
    for k in list(weekly_old):
        if age(today, k) > 14:
            del weekly_old[k]
    weekly = state.setdefault("weekly", {})
    old = weekly.get((today - timedelta(days=7)).isoformat(), {})
    weekly[day] = {}
    details = []
    estimates = 0
    for p, profile in cfg["properties"].items():
        missing = [
            {"current": "current rent", "m2": "area"}.get(k, k)
            for k, v in profile.items()
            if v is None
        ]
        details.append(
            "\n"
            + p
            + " · "
            + profile["type"]
            + (" · Missing " + ", ".join(missing) if missing else "")
        )
        for inc, desc in [
            (False, "Utilities extra"),
            (True, "Utilities included"),
            (None, "Inclusion not stated"),
        ]:
            sample = peers(rows, p, inc, today)
            n = len(sample)
            line = f"{desc} (n={n}) "
            if n < 3:
                line += "not enough data"
            else:
                estimates += 1
                lo, mid, hi = quantiles(
                    [r["rent"] for r in sample], n=4, method="inclusive"
                )
                key = p + desc
                weekly[day][key] = [mid, n]
                line += (
                    " / ".join(map(cop, [lo, mid, hi]))
                    + " · "
                    + ("Low" if n < 5 else "Medium" if n < 15 else "High")
                    + " confidence"
                )
                if key in old:
                    prev, num = old[key]
                    line += f" · weekly {mid-prev:+,.0f} COP (prior n={num})"
                else:
                    line += " · weekly comparison unavailable"
                if profile["current"] is not None:
                    line += (
                        f" · current minus middle {profile['current']-mid:+,.0f} COP"
                    )
            details.append(line)
            if n:
                details.append(
                    "Peers · "
                    + ", ".join(label(r) + " " + cop(r["rent"]) for r in sample)
                )
        if profile["current"] is not None:
            details.append("Current · " + cop(profile["current"]))
    lines = [
        "La Cruz · " + day + " · " + ("Baseline" if base else "Daily update"),
        "ASKING rents only. Signed lease prices are unknown.",
        (
            f"{len(rows)} active after grouping. Areas 1–2 · {counts[0]} "
            + ("baseline" if base else "new")
            + f", {counts[1]} rent changes, {len(retired)} retired."
            if base or changes or retired
            else f"No changes observed in areas 1–2. {len(rows)} active overall."
        ),
        (
            "Review coverage gaps below."
            if any("ERROR" in s or "ALERT" in s for s in status)
            else "Coverage limited to reporting sources."
        ),
        (
            "Compare like utility arrangements before changing rents."
            if estimates
            else "Too few comparable homes to support a rent change."
        ),
        "\nEstimates · lower quartile / median / upper quartile",
        *details,
        "No weekly comparison where a median is missing. Doors may improve privacy. A balcony or patio may increase appeal. No price adjustment applied.",
        "\nAreas 1–2 · " + ("Baseline" if base else "Changes"),
        *(changes + retired or ["None observed."]),
        "\nMarket · active asking rents by neighborhood",
        "Median / low / high · then median per m². Includes furnished units, excludes flagged rows.",
    ]
    for i, group_names in enumerate(cfg["areas"], 1):
        for hood in group_names:
            sample = [r for r in rows if r["neighborhood"] == hood and not r["review"]]
            prices = [r["rent"] for r in sample]
            rates = [r["rent"] / r["m2"] for r in sample if r["m2"]]
            lines.append(
                f"{i} · {hood} (n={len(prices)}) "
                + (
                    " / ".join(map(cop, [median(prices), min(prices), max(prices)]))
                    + " · "
                    + (cop(median(rates)) if rates else "not stated")
                    + f"/m² (n={len(rates)})"
                    if prices
                    else "—"
                )
            )
    lines += ["\nNeeds review", *(review or ["None"]), "\nSources", *status]
    if not state.get("lastpost") or age(today, state["lastpost"]) >= 7:
        lines.append("Reminder · No form submission recorded in the past 7 days.")
    buf = io.StringIO()
    fields = list(
        dict.fromkeys(
            ["source", "listing_id", "neighborhood", "rent"]
            + [k for r in rows for k in r if k != "repeat"]
        )
    )
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for r in rows:
        writer.writerow(
            {k: r.get(k) if r.get(k) != None else "not stated" for k in fields}
        )
    return "\n".join(lines), buf.getvalue()
