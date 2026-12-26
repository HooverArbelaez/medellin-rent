import time, requests
from protego import Protego
from functools import lru_cache


class UnavailableListing(Exception):
    """A public listing now points back to the catalog home."""


class Client:
    def __init__(self, host):
        self.host = host
        self.session = requests.Session()
        self.start = 0
        self.agent = "MedellinRentMonitor"
        self.rules = Protego.parse(self.get("/robots.txt"))

    @lru_cache(128)
    def get(self, path):
        url = self.host + path
        if path != "/robots.txt" and not self.rules.can_fetch(url, self.agent):
            raise RuntimeError("robots.txt restriction")
        for attempt in range(3):
            time.sleep(
                max(
                    0,
                    self.start
                    + max(
                        3,
                        getattr(self, "rules", None)
                        and self.rules.crawl_delay(self.agent)
                        or 0,
                    )
                    - time.monotonic(),
                )
            )
            self.start = time.monotonic()
            try:
                r = self.session.get(
                    url,
                    headers={"User-Agent": self.agent + "/1.0"},
                    allow_redirects=False,
                    timeout=25,
                )
                if (
                    attempt == 0
                    and r.status_code == 302
                    and r.headers.get("Location") == url
                    and "ASP.NET_SessionId" in r.cookies
                ):
                    continue
                if (
                    self.host == "https://www.tuvivienda.com.co"
                    and path.startswith("/inmueble/")
                    and r.status_code == 302
                    and r.headers.get("Location") == "/Paginas/"
                ):
                    # Do not follow the redirect. This is one missing observation.
                    raise UnavailableListing()
                if r.status_code == 200:
                    t = r.content.decode("utf-8-sig", errors="replace")
                    if "cf-chl-" in t or "Just a moment..." in t:
                        raise RuntimeError("Challenge, stopped")
                    return t
                if r.status_code not in (408, 500, 502, 503, 504):
                    raise RuntimeError("HTTP " + str(r.status_code))
            except (requests.Timeout, requests.ConnectionError):
                pass
            time.sleep(4 * 2**attempt)
        raise RuntimeError("Temporary failure after retries")
