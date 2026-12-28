"""Legacy date decoding for existing records and offline tests only."""
import datetime as dt
name="Form"
def day(x):
    if isinstance(x, (int, float)):
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(x))).isoformat()
    return dt.date.fromisoformat(x).isoformat()


