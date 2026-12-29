"""Optional browser exercise. Use tests' artificial scenes, never an account."""
import json
import os
import sys
import tempfile
import threading
import wave
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from playwright.sync_api import sync_playwright
from producer.__main__ import server
from producer.manager import Manager
from test_crew import Scripted


def run(home, browser):
    manager = Manager(home)
    manager.crew.invoke = Scripted()
    manager.command(dict(action='create',brief=dict(topic='الجرس المفقود',categories=['fiction'])))
    with server(manager) as http:
        threading.Thread(target=http.serve_forever,daemon=True).start()
        tab = browser.new_page(viewport={'width':1320,'height':900})
        errors = []
        tab.on('pageerror',lambda error: errors.append(str(error)))
        try:
            tab.goto(f'http://127.0.0.1:{http.server_port}/')
            tab.click('[data-crew=start]')
            tab.wait_for_selector('#crew a[href="/watch"]')
            tab.click('[data-crew=inspect]')
            tab.wait_for_selector('#crew-log details')
            assert manager.crew.view()['status']=='REVIEW'
            assert not manager.current['approved']
            draft = home/'episode.html'
            with tab.expect_download() as downloaded:
                tab.click('#crew a[download]')
            downloaded.value.save_as(draft)
            tab.goto(draft.as_uri())
            tab.wait_for_selector('#outline button',state='attached')
            tab.click('#forward')
            assert 'B002' in tab.inner_text('#time')
            tab.click('#back')
            tab.set_viewport_size(dict(width=412,height=870))
            assert tab.evaluate('document.documentElement.scrollWidth')==412
            audio = home/'silent.wav'
            with wave.open(str(audio),'wb') as f:
                f.setparams((1,2,24000,0,'NONE','NONE'))
                f.writeframes(bytes(24000*4*2))
            tab.set_input_files('#voice', str(audio))
            tab.locator('#notice').filter(has_text='رُبط').wait_for()
            with tab.expect_download(timeout=15000) as video:
                tab.click('#record')
            assert video.value.path().stat().st_size>1024
            if os.environ.get('FFPROBE'):
                import subprocess
                raw = subprocess.check_output([os.environ['FFPROBE'],'-v','error','-show_streams',
                    '-of','json',str(video.value.path())])
                streams=json.loads(raw)['streams']
                assert {s['codec_type'] for s in streams}=={'audio','video'}
                assert any(s.get('width')==1920 and s.get('height')==1080 for s in streams)
            assert not errors, errors
        finally:
            tab.close()
            http.shutdown()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),headless=True)
        try:
            run(Path(tmp), browser)
            print('PASS · synthetic crew · offline player · video with silent audio track')
        finally:
            browser.close()
