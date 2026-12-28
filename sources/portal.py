"""Utilities for public result snapshots. No contact or account data."""

import re
from bs4 import BeautifulSoup
from httpclient import Client
from core import listing, norm


def page(host, path):
    s = BeautifulSoup(Client(host).get(path), "html.parser")
    if not s.title or "medell" not in norm(s.title.text):
        raise RuntimeError("Unexpected results page")
    return s


def safe_label(x):
    return (
        x.strip().title()
        if isinstance(x, str)
        and re.fullmatch(r"[\w áéíóúñÁÉÍÓÚÑ.'-]{1,60}", x)
        and not re.search(r"\d{5}", x)
        else None
    )


def make(name, host, key, path, hood, area, rent, body, **kw):
    if (
        not re.fullmatch(r"[a-zA-Z0-9-]{1,36}", str(key))
        or not re.fullmatch(r"/[\w/-]+", path)
        or not path.rstrip("/").endswith(str(key))
    ):
        return
    if not kw.get("city") and re.search(r"\b(envigado|itagui|bello|sabaneta|la estrella)\b", norm(hood)):
        return
    if isinstance(area, str) and re.fullmatch(r"\d+\.\d{1,2}", area):
        area = float(area)
    return listing(
        name, str(key), host + path, safe_label(hood), area, rent, body, **kw
    )

