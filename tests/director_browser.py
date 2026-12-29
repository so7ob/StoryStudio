"""Real local HTTP and Chromium. Uses a disposable project and no live research."""

import os
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from producer.__main__ import server
from producer.manager import Manager


def exercise(page, manager, url, screen):
    page.goto(url)
    page.set_viewport_size({"width": 1366, "height": 920})
    page.click("#mandate")
    expect(page.locator(".decision")).to_have_count(32)
    page.fill("#searchDecisions", "a01-r16")
    expect(page.locator(".decision")).to_have_count(1)
    page.click(".decision summary")
    expect(page.locator("#hits")).to_contain_text("الإتقان")
    if screen:
        page.screenshot(path=str(screen / "register.png"))
    print("PASS searchable 32-decision register")
    page.click("#desk")
    page.click("#caseList summary")
    page.select_option("#caseChoice", "sound")
    page.click("#useCase")
    page.click("#start")
    expect(page.locator(".dboard")).to_have_count(7, timeout=120000)
    expect(page.locator(".dintro")).to_contain_text("الخوف ثم فضول")
    if manager.advisor:
        expect(page.locator(".dintro")).to_contain_text(manager.advisor.name)
        assert manager.current["info"]["director"]["model_pass"]["accepted"]
    page.click(".daxes summary")
    expect(page.locator(".daxes dt")).to_have_count(18)
    page.click(".daxes summary")
    page.click(".dangles summary")
    expect(page.locator(".dangles .doption")).to_have_count(5)
    page.click(".dangles summary")
    page.click('[data-goto="B004"]')
    if screen:
        page.screenshot(path=str(screen / "timeline.png"))
    page.click("#rowB004 .dticket summary")
    expect(page.locator("#rowB004 .dticket dt")).to_have_count(40)
    assert manager.current["info"]["director"]["boards"][3]["state"] == "فضول"
    page.click("#rowB004 .dticket summary")
    print("PASS 7 boards, 18 dimensions, 5 alternatives, full ticket, explicit goal")
    page.set_viewport_size({"width": 390, "height": 844})
    page.click('[data-goto="B006"]')
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if screen:
        page.screenshot(path=str(screen / "phone.png"))
    page.click("#reviewForm > summary")
    page.fill("#recordReview [name=note]", "حركة اليد تستبق الرنين. <img src=x>")
    page.check("#recordReview [name=seen][value=B004]")
    page.click("#rubric summary")
    for widget in page.locator("[name=grade]").all():
        widget.fill("92")
    expect(page.locator("#totalGrade")).to_contain_text("٩٢")
    page.select_option("#recordReview [name=decision]", "amend")
    page.click("#recordReview button[type=submit]")
    expect(page.locator("#feedback .doption")).to_contain_text("الرنين")
    expect(page.locator("#feedback img")).to_have_count(0)
    expect(page.locator("[data-action=approve]")).to_have_count(0)
    assert (
        not manager.current["approved"]
        and manager.current["reviews"][0]["weighted"] == 92
    )
    print("PASS 15 weighted axes; owner feedback persisted without approving A01")
    page.click("#rowB004 .dmodify summary")
    page.fill(
        "#rowB004 [name=description]", "تتقدّم نظرة مريم إلى النافذة ثم تميل بجسدها."
    )
    page.fill("#rowB004 [name=reason]", "نريد أن نرى انتقالها إلى الفضول.")
    page.click("#rowB004 button[type=submit]")
    expect(page.locator("#rowB004 .dvisual")).to_contain_text("تتقدّم")
    assert manager.current["version"] == 2 and manager.current["reviews"] == []
    assert manager.read(manager.current["id"], 1)["reviews"][0]["weighted"] == 92
    page.reload()
    expect(page.locator("#rowB004 .dvisual")).to_contain_text("تتقدّم")
    page.click(".dangles summary")
    page.click('[data-approach="witness"]')
    expect(page.locator(".dintro")).to_contain_text("عين الشخصية", timeout=120000)
    assert manager.current["version"] == 3
    assert not any(x["dispatched"] for x in manager.current["steps"])
    page.click("[data-action=v2]")
    expect(page.locator("#rowB004 .dvisual")).to_contain_text("تتقدّم")
    expect(page.locator(".dsave")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    print(
        "PASS edit, previous revision, reload, alternative, archived read-only, mobile fit"
    )


def run():
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        model = os.getenv("STORY_TEST_MODEL")
        if model:
            from producer.local import LocalAdvisor

            model = LocalAdvisor(model)
        m = Manager(td, model)
        with server(m) as httpd:
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{httpd.server_port}/"
            browser = pw.chromium.launch(executable_path=os.getenv("STORY_TEST_CHROME"))
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.on(
                "request",
                lambda req: None if req.url.startswith(url) else errors.append(req.url),
            )
            screen = (
                Path(os.environ["STORY_TEST_SCREEN"])
                if os.getenv("STORY_TEST_SCREEN")
                else None
            )
            try:
                exercise(page, m, url, screen)
                assert not errors, errors
                print("PASS no JS errors or remote browser traffic")
            finally:
                if screen and not page.is_closed():
                    page.screenshot(path=str(screen / "last.png"))
                browser.close()
                httpd.shutdown()


if __name__ == "__main__":
    run()
