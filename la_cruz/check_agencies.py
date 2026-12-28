"""Validate a real inventory replay without exposing listings or sending mail."""
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo
from probe import agencies
from monitor import update, report, group

today = datetime.now(ZoneInfo("America/Bogota")).date()
state = {}
batches = []
for mod in agencies:
    try:
        rows = list(mod.collect())
        count, _ = update(state, mod, rows, today)
        batches.append((mod, rows))
        print(mod.name, "Agency matches", count)
    except Exception as exc:
        print(mod.name, "Agency unavailable", type(exc).__name__,
              [(f.name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)
               if "/sources/" in f.filename])

first, before = report(state, today, [], [])
for mod, rows in batches:
    update(state, mod, rows, today)
second, after = report(state, today, [], [])
if before != after or (batches and "No changes observed" not in second):
    raise RuntimeError("Unchanged snapshot created changes")
print("Agency replay passed. Unique active records", len(group(state.get("listings", {}), today)))
