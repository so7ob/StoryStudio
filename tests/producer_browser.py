"""Optional browser acceptance test with a disposable manager, no live library access."""

import io
import json
import os
import sys
import tempfile
import threading
import wave
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from producer.__main__ import server
from producer.manager import Manager


def rehearsal(page, url):
    page.goto(url)
    page.set_viewport_size({"width": 390, "height": 844})
    for key in (
        "sound",
        "promise",
        "clue",
        "absence",
        "road",
        "comedy",
        "memory",
        "records",
        "elephant",
        "garden",
        "juraij",
        "mixed",
        "ambiguous",
        "return",
        "shore",
        "echo",
        "ink",
        "clock",
    ):
        page.locator("#caseList summary").click()
        page.select_option("#caseChoice", key)
        page.click("#useCase")
        page.click("#start")
        expect(page.locator("#plan")).to_be_visible()
        if key == "ambiguous":
            expect(page.locator("[data-action=approve]")).to_have_count(0)
            page.click("[data-action=edit]")
            page.fill(
                "textarea[name=idea]",
                "تنتظر منى رسالة من والدها. تأخر ساعي البريد. ثم رأت مظلّته في آخر الطريق.",
            )
            page.click("#start")
            expect(page.locator("#plan")).to_be_visible()
        expect(page.locator(".sceneHead")).to_be_visible()
        expect(page.locator(".checks div")).to_have_count(16)
        if key == "promise":
            page.click(".rehearsal[open] .sheet summary")
            expect(page.locator(".rehearsal[open] .sheet dt")).to_have_count(18)
            page.click("#angles summary")
            page.click("[data-action=reframe]")
            expect(page.locator(".sceneHead")).to_contain_text("الزاوية البديلة")
            page.click("[data-action=correct]")
            page.fill("[name=lead]", "مريم الخبازة")
            page.click("#start")
            expect(
                page.locator("#plan:not([hidden]) .readingGrid").first
            ).to_contain_text("مريم الخبازة")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click("[data-action=archive]")
        page.locator('button[value="close"]').click()
        expect(page.locator("#editor")).to_be_visible()
    page.set_viewport_size({"width": 1366, "height": 900})
    print(
        "PASS mobile rehearsal on 18 inputs with reframe, correction, 18-field shot and clarification"
    )


def controls(page, url, advisor):
    page.goto(url)
    page.locator("#editor").wait_for()
    incoming = {
        "brief": {
            "topic": "أصحاب الفيل",
            "categories": ["quran"],
            "religious": True,
            "mode": "joint",
        },
        "plan_approved": True,
        "approved": True,
    }
    page.locator("#import").set_input_files(
        {
            "name": "old.json",
            "mimeType": "application/json",
            "buffer": json.dumps(incoming).encode(),
        }
    )
    expect(page.locator("#topic")).to_have_value("أصحاب الفيل")
    page.locator("#start").click()
    expect(page.locator(".checks div")).to_have_count(16)
    expect(page.locator(".rehearsal")).to_have_count(5)
    expect(page.locator('[data-action="approve"]')).to_be_visible()
    expect(page.locator(".stats")).to_contain_text("٣٣٠")
    page.locator('[data-action="pause"]').click()
    expect(page.locator('[data-action="resume"]')).to_be_visible()
    page.reload()
    page.locator('[data-action="resume"]').click()
    page.get_by_text("إدارة ذاكرة التوجيهات", exact=True).click()
    page.locator("#scope").select_option("scene")
    page.locator("#board").fill("3")
    page.locator('[data-action="add_card"]').click()
    expect(page.get_by_text("تعطيل", exact=True)).to_have_count(1)
    page.locator('[data-action="replan"]').click()
    expect(page.locator("#plan")).to_contain_text("اللوحة 3")
    page.locator('[data-action="edit"]').click()
    page.locator("#limits summary").click()
    page.locator("#duration_mode").select_option("audio")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8000)
        wav.writeframes(bytes(16000 * 9))
    page.locator("#audioFile").set_input_files(
        {"name": "duration.wav", "mimeType": "audio/wav", "buffer": buf.getvalue()}
    )
    expect(page.locator("#audio_seconds")).to_have_value("9")
    page.locator("#audioFile").set_input_files([])
    expect(page.locator("#audio_seconds")).to_have_value("")
    page.locator("#duration_mode").select_option("text")
    page.locator("#draftFile").set_input_files(
        {
            "name": "private.txt",
            "mimeType": "text/plain",
            "buffer": ("عِبارة " * 132).encode(),
        }
    )
    expect(page.locator("#measured")).to_contain_text("١٣٢")
    page.locator("#panel_mode").select_option("range")
    page.locator("#panel_min").fill("16")
    page.locator("#panel_max").fill("18")
    if advisor:
        page.locator("#look summary").click()
        page.locator("#framing").select_option("local")
    page.locator("#start").click()
    expect(page.locator("#plan:not([hidden]) .checks div")).to_have_count(
        16, timeout=120000
    )
    expect(page.locator(".stats")).to_contain_text("٦٠ ثانية")
    expect(page.locator(".stats")).to_contain_text("١٦")
    if advisor:
        expect(page.locator("#plan")).to_contain_text("اختارها النموذج المحلي")
        print("PASS local model on enumerated framing controls only")
    page.locator('[data-action="archive"]').click()
    page.locator('button[value="close"]').click()
    expect(page.locator("#topic")).to_have_value("")
    print(
        "PASS import, pause, owner memory, replan, text measurement and panel interval"
    )


def exercise(page, url):
    page.goto(url)
    page.locator("#garden").click()
    page.locator("#duration").select_option("60")
    page.locator("#start").click()
    expect(page.locator("#plan")).to_contain_text("مفاتيح مقترحة لم تُرسل")
    expect(page.locator(".stage")).to_have_count(18)
    page.locator('[data-action="approve"]').click()
    expect(page.locator("#plan")).to_contain_text("التكليف محفوظ ولم يُرسل")
    page.reload()
    with page.expect_download() as download:
        page.locator('[data-action="download"]').click()
    plan = json.loads(Path(download.value.path()).read_text(encoding="utf-8"))
    assert (
        plan["plan_approved"]
        and not plan["approved"]
        and not plan["handoff"]["dispatched"]
    )
    assert plan["handoff"]["to"] == "A02" and plan["info"]["estimates"]["words"] == 132
    print("PASS religious plan, approval, reload and download")

    page.locator('[data-action="edit"]').click()
    page.locator("#duration").select_option("custom")
    page.locator('[name="seconds"]').fill("180")
    page.locator('[name="panels"]').fill("25")
    page.locator('[name="notes"]').fill("<img src=x> وصف شخصي")
    page.locator("#start").click()
    expect(page.locator('[data-action="approve"]')).to_be_visible()
    expect(page.locator(".stats")).to_contain_text("٢٥")
    expect(page.locator("#plan img")).to_have_count(0)
    page.locator('[data-action="v1"]').click()
    expect(page.locator("#plan")).to_contain_text("للقراءة فقط")
    expect(page.locator('[data-action="approve"]')).to_have_count(0)
    page.locator('[data-action="back"]').click()
    page.locator('[data-action="remember"]').click()
    expect(page.locator('[data-action="forget"]')).to_be_visible()
    page.locator('[data-action="archive"]').click()
    page.locator('button[value="close"]').click()
    expect(page.locator("#topic")).to_have_value("")
    page.locator("#history").click()
    expect(page.locator("#archive")).to_contain_text("أصحاب الجنة")
    page.locator("#desk").click()
    print("PASS new revision, previous plan, preferences and archive")

    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#well").click()
    page.locator("#mode").select_option("supervised")
    page.locator("#start").click()
    page.get_by_role("button", name="اعتماد الطلب").click()
    page.get_by_role("button", name="اعتماد الخطة").click(timeout=90000)
    expect(page.locator("#plan")).to_contain_text("التكليف جاهز · محرر القصة")
    expect(page.locator("#plan")).to_contain_text("معالجة افتتاحية مقترحة")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    print("PASS phone layout, supervised approvals and fictional handoff")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root, sync_playwright() as pw:
        advisor = None
        if os.getenv("STORY_TEST_MODEL"):
            from producer.local import LocalAdvisor

            advisor = LocalAdvisor(os.environ["STORY_TEST_MODEL"])
        with server(Manager(root, advisor)) as httpd:
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            browser = pw.chromium.launch(executable_path=os.getenv("STORY_TEST_CHROME"))
            page = browser.new_page()
            errors = []
            url = f"http://127.0.0.1:{httpd.server_port}/"
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on(
                "request",
                lambda req: (
                    None
                    if req.url.startswith((url, "blob:" + url))
                    else errors.append(req.url)
                ),
            )
            try:
                if not advisor:
                    rehearsal(page, url)
                controls(page, url, advisor)
                exercise(page, url)
                if advisor:
                    current = httpd.manager.snapshot()["current"]
                    assert current["engine"] == advisor.name
                    print(
                        "PASS local model", advisor.name, current["suggestion"]["name"]
                    )
                assert not errors, errors
                print("PASS no page errors or third-party requests")
            finally:
                browser.close()
                httpd.shutdown()
