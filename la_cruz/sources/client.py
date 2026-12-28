import time, re, requests
from urllib.robotparser import RobotFileParser
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from parse import norm
from functools import lru_cache


class Client:
    def __init__(self, host):
        self.host = host
        self.delay = 4
        self.next = 0
        self.session = requests.Session()
        self.ua = "LaCruzRentResearch"
        self.session.headers.update({"User-Agent": self.ua})
        self.rules = RobotFileParser()
        self.ready = False
        txt = self.get("/robots.txt")
        if "user-agent:" not in txt.lower():
            raise ValueError("robots unavailable")
        self.rules.parse(txt.splitlines())
        self.delay = max(4, self.rules.crawl_delay(self.ua) or 0)
        self.next = time.monotonic() + self.delay
        self.ready = True

    @lru_cache(maxsize=64)
    def get(self, path):
        url = urljoin(self.host, path)
        if not url.startswith(self.host + "/") or (
            self.ready and not self.rules.can_fetch(self.ua, url)
        ):
            raise PermissionError()
        for i in range(3):
            time.sleep(max(0, self.next - time.monotonic()))
            self.next = time.monotonic() + self.delay * 2**i
            try:
                r = self.session.get(url, timeout=18, allow_redirects=False)
            except (requests.Timeout, requests.ConnectionError):
                if i == 2:
                    raise
                continue
            if r.status_code in (502, 503, 504) and i < 2:
                continue
            if r.status_code != 200 or re.search(
                "cf-chl-|verify you are human|<title>.*captcha|access denied",
                r.text,
                re.I,
            ):
                raise PermissionError()
            return r.content.decode("utf8", errors="replace")

    def check(self, *paths):
        for path in paths:
            soup = BeautifulSoup(self.get(path), "html.parser")
            t = norm(soup.get_text(" ", strip=True))
            if not t or re.search(
                "scrap|crawling|robots|extraccion automat|mineria de datos", t
            ):
                raise PermissionError()
            for a in soup.select("a[href]"):
                if re.search("terminos|condiciones de uso", norm(a.text)):
                    policy = norm(
                        BeautifulSoup(self.get(a["href"]), "html.parser").get_text(
                            " ", strip=True
                        )
                    )
                    if not policy or re.search(
                        "scrap|crawling|robots|extraccion|automatiz|mineria de datos",
                        policy,
                    ):
                        raise PermissionError()
