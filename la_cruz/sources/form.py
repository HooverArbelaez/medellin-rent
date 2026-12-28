import os, json, datetime as dt, time
from urllib.parse import quote

name = "Form"
labels = [
    "Texto",
    "Fuente",
    "Fecha",
    "Enlace",
    "Barrio",
    "Canon",
    "m2",
    "Alcobas",
    "Notas",
]


def day(x):
    if isinstance(x, (int, float)):
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(x))).isoformat()
    return dt.date.fromisoformat(x).isoformat()


def collect():
    from google.oauth2.service_account import Credentials
    from google.auth.transport.requests import AuthorizedSession

    info = json.loads(os.environ["SHEETS_KEY"])
    if info["token_uri"] != "https://oauth2.googleapis.com/token":
        raise ValueError()
    client = AuthorizedSession(
        Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]
        )
    )
    base = "https://sheets.googleapis.com/v4/spreadsheets/" + quote(
        os.environ["SHEET_ID"], safe=""
    )

    def read(path):
        for n in range(3):
            try:
                r = client.get(base + path, timeout=25)
                r.raise_for_status()
                return r.json()
            except Exception:
                if n == 2:
                    raise
                time.sleep(2**n)

    for tab in read("?fields=sheets(properties(title))")["sheets"]:
        title = tab["properties"]["title"].replace("'", "''")
        rows = read(
            "/values/"
            + quote("'" + title + "'!A:J", safe="")
            + "?valueRenderOption=UNFORMATTED_VALUE"
        ).get("values", [])
        if rows and rows[0][1:] == labels:
            return [
                dict(zip(labels, row[1:] + [""] * 9), row=i, added=row[0])
                for i, row in enumerate(rows[1:], 2)
                if row
            ]
    raise ValueError("Form headers changed")
