"""Search a public web index. Never open Facebook URLs or store snippets."""
import os
import re
import time
from urllib.parse import urlsplit, quote_plus, parse_qs
import requests
from parse import cfg, norm, areas

API = "https://api.search.brave.com/res/v1/web/search"


def links():
    query = quote_plus("arriendo La Cruz Manrique Medellín")
    informal = quote_plus("se arrienda La Cruz Manrique")
    return [
        "Open Facebook yourself · La Cruz",
        "Posts https://www.facebook.com/search/posts/?q=" + query,
        "Posts mentioning “se arrienda” https://www.facebook.com/search/posts/?q=" + informal,
        "Marketplace https://www.facebook.com/marketplace/medellin/search/?query=" + query,
    ]


def candidate(item):
    u = urlsplit(item.get("url", ""))
    if u.scheme != "https" or u.netloc not in ("facebook.com", "www.facebook.com", "m.facebook.com"):
        return
    path = u.path.rstrip("/")
    if path in ("/story.php", "/permalink.php"):
        params = parse_qs(u.query)
        owner = params.get("id", [""])[0]
        post = params.get("story_fbid", [""])[0]
        if not re.fullmatch(r"\d+", owner) or not re.fullmatch(r"(?:\d+|pfbid[A-Za-z0-9]+)", post):
            return
        path = f"/{owner}/posts/{post}"
    if not re.fullmatch(r"/(?:marketplace/item/\d+|groups/[A-Za-z0-9_.-]+/(?:posts|permalink)/(?:\d+|pfbid[A-Za-z0-9]+)|[A-Za-z0-9_.-]+/posts/(?:\d+|pfbid[A-Za-z0-9]+))", path):
        return
    text = norm(str(item.get("title", "")) + " " + str(item.get("description", "")))
    matches = areas(text)
    if len(matches) != 1 or not re.search(r"\b(?:medellin|manrique)\b", text):
        return
    if not re.search(r"\b(?:arriendo|arrienda[n]?|alquilo|alquila[n]?|alquiler|renta|rento|arrendamiento)\b", text):
        return
    if re.search(r"\b(?:santa cruz|comuna 2|venta|vendo|pieza|habitacion individual|por dias?|diario|vacacional|local comercial|oficina|busco|estoy buscando|necesito arrendar|barrio oriente)\b", text):
        return
    return matches[0][0], "https://www.facebook.com" + path.replace("/permalink/", "/posts/")


def query(key, area, phrase):
    for attempt in range(2):
        try:
            response = requests.get(
                API, headers={"X-Subscription-Token": key, "Accept": "application/json"},
                params={"q": f'site:facebook.com "{area}" Medellín {phrase}',
                        "freshness": "pm", "search_lang": "es", "count": 20,
                        "text_decorations": "false"},
                timeout=12, allow_redirects=False)
            if response.status_code == 200:
                return response.json().get("web", {}).get("results", [])
            if response.status_code < 500:
                raise PermissionError()
        except (requests.Timeout, requests.ConnectionError):
            pass
        if not attempt:
            time.sleep(3)
    raise RuntimeError()


def summary():
    key = os.getenv("CRUZ_BRAVE_SEARCH_KEY", "").strip()
    lines = ["Facebook · direct collection off · Meta permission required"]
    if not key:
        return lines + ["Public index search inactive · API key missing."] + links()
    seen = {}
    failed = 0
    done = 0
    names = [a for group in cfg["areas"] for a in group]
    searches = [(name, phrase) for name in names
                for phrase in ("arriendo", '"se arrienda" OR "se alquila" OR alquilo OR renta')]
    for name, phrase in searches:
        if done or failed:
            time.sleep(1.2)
        try:
            for item in query(key, name, phrase):
                hit = candidate(item)
                if hit:
                    seen[hit[1]] = hit[0]
            done += 1
        except PermissionError:
            failed += 1
            break
        except Exception:
            failed += 1
    lines.append(f"Brave index · {done}/{len(searches)} searches completed · {len(seen)} unverified links")
    if failed:
        lines.append("ERROR · incomplete index search. Check API access and quota.")
    if seen:
        lines.append("Review manually · excluded from estimates and CSV")
        lines.extend(f"{hood} · {url}" for url, hood in seen.items())
    return lines + links()
