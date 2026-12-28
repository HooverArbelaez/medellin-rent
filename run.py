from report import render
from core import *
from sources import construcasas, santillana, fincaraiz, metrocuadrado, ciencuadras
from datetime import datetime
from zoneinfo import ZoneInfo
import sys, os
from concurrent.futures import ThreadPoolExecutor

from sources import (
    integridad,
    bienes_asociados,
    casa_baluarte,
    futurama,
    gi652,
    habitat,
    jimenez,
    la99,
    los_dukes,
    metropolis,
    nuevo_milenio,
    oportunidad,
    ramirez_h,
    rogelio_acosta,
    trianon,
    tu_vivienda,
)

sources = [
    construcasas,
    santillana,
    integridad,
    bienes_asociados,
    casa_baluarte,
    futurama,
    gi652,
    habitat,
    jimenez,
    la99,
    los_dukes,
    metropolis,
    nuevo_milenio,
    oportunidad,
    ramirez_h,
    rogelio_acosta,
    trianon,
    tu_vivienda,
    fincaraiz,
    ciencuadras,
    metrocuadrado,
]


all_sources = sources + fincaraiz.south


def fetch(m):
    rows = []
    try:
        rows.extend(m.collect())
        return rows, None
    except Exception as e:
        return rows, str(e)[:80] if type(e) == RuntimeError else type(e).__name__


def process(state, batches, day):
    events = []
    status = []
    ok = []
    for m, (rows, error) in zip(all_sources, batches):
        if error:
            note = "ALERT incomplete · " + error + " · history frozen"
        else:
            changes, note = update(
                state, m.name, rows, day, sampled=getattr(m, "sampled", False)
            )
            events.extend(changes)
            if note == "OK":
                ok.append(m.name)
        if getattr(m, "sampled", False):
            note += " · first public results page only"
        status.append(f"{m.name} · {len(rows)} collected · {note}")
    print(*status, sep="\n")
    html, csv = render(state, events, status, day, ok)
    return html, csv, ok


def main():
    day = datetime.now(ZoneInfo("America/Bogota")).date().isoformat()
    if os.getenv("HOME_PROFILE"):
        try:
            profile = json.loads(os.environ["HOME_PROFILE"])
            if not isinstance(profile, dict) or set(profile) != set(C["home"]):
                raise ValueError()
            for k, v in profile.items():
                if k in ("furnished", "neighborhood"):
                    if not isinstance(v, str):
                        raise ValueError()
                elif not isinstance(v, (int, float)) or v < 0 or k == "area" and not v:
                    raise ValueError()
            C["home"] = profile
        except (ValueError, TypeError):
            print("HOME_PROFILE invalid. Skipping estimate.")
            C["home"] = {k: None for k in C["home"]}
    file = Path("history.json")
    state = json.loads(file.read_text()) if file.exists() else {}
    mode = sys.argv[1] if len(sys.argv) > 1 else "preview"
    if mode == "schedule" and state.get("reserved", "") >= day:
        print("Already reserved for this date")
        return
    with ThreadPoolExecutor(6) as pool:
        batches = list(pool.map(fetch, sources))
        # Keep requests to the same portal sequential.
        batches.extend(fetch(m) for m in fincaraiz.south)
        html, csv, ok = process(state, batches, day)
    if mode == "probe":
        import copy

        baseline = copy.deepcopy(state)
        records = baseline.get("records", {})
        for m, (rows, error) in zip(all_sources, batches):
            if m.name in ok:
                events, _ = update(
                    baseline, m.name, rows, day, sampled=getattr(m, "sampled", False)
                )
                if any(e[0] != "gone" for e in events):
                    raise RuntimeError("Unexpected changes on replay")
        if set(records) != set(state.get("records", {})):
            raise RuntimeError("Replay created new IDs")
        active = [
            r
            for r in state.get("records", {}).values()
            if r["source"] in ok and not r["miss"] and not r.get("outside_sample")
        ]
        print(
            "Fresh matches",
            len(active),
            "duplicate flags",
            sum(bool(r.get("duplicate")) for r in active),
            "review flags",
            sum(bool(r["flag"]) for r in active),
        )
        print("Replay passed. No repeated IDs or price changes.")
    Path("report.html").write_text(html)
    Path("active.csv").write_text(csv, encoding="utf-8-sig")
    if mode in ("manual", "schedule"):
        if mode == "schedule":
            state["reserved"] = day
        Path("pending.json").write_text(json.dumps(state, ensure_ascii=False, indent=1))
        Path("day.txt").write_text(day)
    elif mode == "probe" and len(ok) != len(all_sources):
        sys.exit("Check source alerts")


if __name__ == "__main__":
    main()

