"""Firefox session for the public library UI. Persist neither DOM nor cookies."""

import json
import os
import shutil
import threading
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit


def new_driver():
    from selenium.webdriver import Firefox
    from selenium.webdriver.firefox.options import Options
    from selenium.webdriver.firefox.service import Service

    binary = shutil.which("geckodriver")
    if not binary:
        raise RuntimeError("geckodriver is required on PATH")
    opts = Options()
    if not os.getenv("STORY_SHOW_BROWSER"):
        opts.add_argument("-headless")
    opts.set_capability("webSocketUrl", True)
    opts.page_load_strategy = "eager"
    for pref, value in {
        "browser.cache.disk.enable": False,
        "browser.cache.offline.enable": False,
        "browser.cache.memory.enable": False,
        "browser.sessionstore.resume_from_crash": False,
        "browser.privatebrowsing.autostart": True,
        "places.history.enabled": False,
        "browser.sessionstore.max_tabs_undo": 0,
        "network.prefetch-next": False,
        "network.dns.disablePrefetch": True,
        "network.http.speculative-parallel-limit": 0,
        "permissions.default.image": 2,
        "media.autoplay.default": 5,
        "network.captive-portal-service.enabled": False,
        "network.connectivity-service.enabled": False,
        "toolkit.telemetry.enabled": False,
        "datareporting.policy.dataSubmissionEnabled": False,
    }.items():
        opts.set_preference(pref, value)
    args = []
    if "/snap/" in binary:
        profile = Path.home() / "snap" / "firefox" / "common" / "story-live"
        profile.mkdir(exist_ok=True, parents=True)
        args = ["--profile-root", str(profile)]
    driver = Firefox(
        service=Service(executable_path=binary, service_args=args), options=opts
    )
    driver.set_page_load_timeout(35)
    driver.set_window_size(1420, 1000)
    return driver


class Responses:
    """Observe response codes via WebDriver BiDi. Discard bodies and sensitive headers."""

    def __init__(self, driver):
        from websocket import create_connection

        self.items = []
        self.closed = False
        self.failed = False
        self.ws = create_connection(
            driver.capabilities["webSocketUrl"], suppress_origin=True, timeout=8
        )
        self.ws.send(
            json.dumps(
                dict(
                    id=1,
                    method="session.subscribe",
                    params=dict(
                        events=["network.responseStarted", "network.fetchError"]
                    ),
                )
            )
        )
        if json.loads(self.ws.recv()).get("type") != "success":
            self.ws.close()
            raise RuntimeError("network observation unavailable")
        self.ws.settimeout(None)
        self.thread = threading.Thread(target=self.listen, daemon=True)
        self.thread.start()

    def listen(self):
        try:
            while not self.closed:
                raw = self.ws.recv()
                if not raw:
                    break
                ev = json.loads(raw)
                p = ev.get("params", {})
                req = p.get("request", {})
                u = urlsplit(req.get("url", ""))
                if u.scheme != "https" or u.netloc != "ziydia.com":
                    continue
                res = p.get("response", {})
                retry = next(
                    (
                        h["value"]["value"]
                        for h in res.get("headers", [])
                        if h["name"].lower() == "retry-after"
                    ),
                    None,
                )
                self.items.append(
                    (req.get("method"), u.path, res.get("status", 0), retry)
                )
        except Exception:
            if not self.closed:
                self.failed = True
        finally:
            if not self.closed:
                self.failed = True

    def close(self):
        self.closed = True
        self.ws.close()
        self.thread.join(timeout=2)


@contextmanager
def session():
    driver = new_driver()
    try:
        events = Responses(driver)
        try:
            yield driver, events
        finally:
            events.close()
    finally:
        driver.quit()
