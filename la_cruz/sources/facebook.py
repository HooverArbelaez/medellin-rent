"""Assisted entries only. Never contact Facebook or resolve submitted URLs."""
from datetime import date

def summary(state, today, available):
    lines = ["Facebook · direct scraping skipped. Meta permission required."]
    for code, label in (("Facebook","Facebook groups"),("Marketplace","Marketplace")):
        if not available:
            lines.append(label + " · form unavailable")
            continue
        count = sum(1 for row in state.get("listings", {}).values()
                    if row["channel"] == "Form" and row["source"] == code
                    and row["neighborhood"] not in ("Oriente","Santa Cruz")
                    and 0 <= (today-date.fromisoformat(row["last"])).days < 30)
        lines.append(f"{label} · {count} active submissions before grouping")
    return lines
