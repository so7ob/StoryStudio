"""Local web rehearsal. Signals for the audio controls are synthetic, never a voice."""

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
from producer.manager import ReferenceManager as Manager


def signal(ms):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(
            (bytes([0, 19, 0, 5, 0, 230, 0, 238]) + bytes(1592)) * (ms // 100)
        )
    return {"name": "markers.wav", "mimeType": "audio/wav", "buffer": buf.getvalue()}


def exercise(m, p, url):
    fixtures = Path(__file__).resolve().parents[1] / "producer" / "samples"
    brief = json.loads((fixtures / "eight.json").read_text(encoding="utf8"))[0]
    p.goto(url)
    p.set_default_timeout(13000)
    p.fill("[name=topic]", brief["topic"])
    p.fill("[name=idea]", brief["idea"])
    p.select_option("#category", "fiction")
    p.click("#workControls summary")
    expect(p.locator('[id^="auth-"]')).to_have_count(24)
    p.select_option("[name=hosting]", "reference")
    p.select_option("[name=model_policy]", "compare")
    p.click("#start")
    expect(p.locator("#plane5")).to_be_visible()
    expect(p.locator("[data-method]")).to_have_count(4)
    expect(p.locator("#pos5")).to_contain_text("B001")
    screen = os.getenv("STORY_TEST_SCREEN")
    if screen:
        p.locator(".preview5").screenshot(path=screen + "/timeline.png")
    p.click("#next5")
    expect(p.locator("#pos5")).to_contain_text("B002")
    for layer in ["camera", "letters", "sound", "all"]:
        p.select_option("#layer5", layer)
        expect(p.locator("#plane5")).to_have_attribute("data-fit", "true")
    p.click("#prev5")
    p.click("#play5")
    p.wait_for_timeout(550)
    assert int(p.input_value("#playhead5")) > 100
    p.click("#play5")
    with p.expect_download() as download:
        p.click("#vtt5")
    raw = download.value.path().read_text(encoding="utf8")
    assert raw.startswith("WEBVTT") and "الشراع" in raw
    print("PASS four previews, playback, RTL and WebVTT")
    t = m.current["info"]["director"]["timeline"]
    p.locator(".wMore summary").first.click()
    p.locator("#wav5").set_input_files(signal(t["total_ms"]))
    expect(p.locator("#measurement5")).to_contain_text("RMS")
    mark = p.locator(".mark5").first
    ms = int(mark.input_value()) + 30
    mark.fill(str(ms))
    p.click("#save5")
    expect(p.locator(".wTitle")).to_contain_text("٢")
    assert (
        m.current["version"] == 2
        and m.current["info"]["director"]["boards"][0]["duration"] == ms
    )
    p.locator(".wMore summary").nth(1).click()
    choice = p.locator("[data-method]").first
    code = int(choice.get_attribute("data-method"))
    choice.click()
    expect(p.locator(".wTitle")).to_contain_text("٣")
    assert m.current["info"]["director"]["concepts"]["selected"]["code"] == code
    print("PASS local WAV signal, timing marker, alternative, stale version isolation")
    p.set_viewport_size({"width": 390, "height": 870})
    p.locator(".wMore summary").nth(1).click()
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    if screen:
        p.locator(".preview5").screenshot(path=screen + "/narrow.png")
    p.click("[data-action=archive]")
    p.click("#confirm [value=close]")
    p.fill("[name=topic]", "رنّة الفجر")
    p.select_option("#category", "fiction")
    p.click("#workControls summary")
    p.locator("#fullStory").set_input_files(fixtures / "canal.txt")
    expect(p.locator("[name=verbatim]")).to_be_checked()
    p.select_option("[name=hosting]", "reference")
    p.click("#start")
    expect(p.locator("#plane5")).to_be_visible(timeout=25000)
    d = m.current["info"]["director"]
    assert d["status"] == "REVIEW", d["status"]
    assert len(d["boards"]) == 75, len(d["boards"])
    result = p.evaluate(
        """()=>{const head=document.querySelector('#playhead5'), out=[];for(const b of viewing.info.director.boards){head.value=b.clock[0];head.dispatchEvent(new Event('input'));if(document.querySelector('#plane5').dataset.fit!=='true'||!document.querySelector('#pos5').textContent.includes(b.id))out.push(b.id)}return out}"""
    )
    assert not result, result
    assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
    print("PASS small viewport, imported text and 75 panel boundaries")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as td, sync_playwright() as pw:
        m = Manager(td)
        with server(m) as httpd:
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{httpd.server_port}/"
            b = pw.chromium.launch(executable_path=os.getenv("STORY_TEST_CHROME"))
            p = b.new_page(viewport={"width": 1366, "height": 900})
            errors = []
            p.on("pageerror", lambda error: errors.append(str(error)))
            p.on(
                "request",
                lambda r: (
                    None
                    if r.url.startswith((url, "blob:" + url[:-1]))
                    else errors.append(r.url)
                ),
            )
            try:
                exercise(m, p, url)
                assert errors == [], errors
                print("PASS no external traffic, JavaScript exceptions or uploads")
            finally:
                if errors:
                    print(errors)
                b.close()
                httpd.shutdown()
