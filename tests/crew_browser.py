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
from producer.crew.roles import PATH_CHANGE
from producer.crew.timing import REVEAL
from producer.manager import Manager
from test_crew import Scripted


def run(home, browser):
    manager = Manager(home)
    scripted = Scripted()
    scripted.wait = threading.Event()

    def invalid_scene(agent, prompt, data, schema, log):
        reply = scripted(agent, prompt, data, schema, log)
        if agent == "A06":
            reply["scenes"][-1]["gesture"] = ""
        return reply

    manager.crew.invoke = invalid_scene
    manager.command(dict(action='create',brief=dict(topic='الجرس المفقود',categories=['fiction'])))
    with server(manager) as http:
        threading.Thread(target=http.serve_forever,daemon=True).start()
        tab = browser.new_page(viewport={'width':1320,'height':900})
        errors = []
        tab.on('pageerror',lambda error: errors.append(str(error)))
        try:
            tab.goto(f'http://127.0.0.1:{http.server_port}/')
            tab.click('[data-crew=start]')
            tab.locator('.crew-events').filter(has_text='إرسال مهمة').wait_for()
            with tab.expect_response(lambda r: r.url.endswith('/api/crew') and r.request.method=='POST') as paused:
                tab.click('[data-crew=pause]')
            assert paused.value.ok
            scripted.wait.set()
            tab.wait_for_selector('[data-crew=continue]')
            assert manager.crew.view()['next']=='A05'
            tab.click('[data-crew=continue]')
            tab.wait_for_selector('.crew-diagnostic[open]')
            diagnostic=tab.inner_text('.crew-diagnostic')
            assert all(x in diagnostic for x in ['A06','B004','scenes[3].gesture','repair_limit'])
            assert manager.crew.view()['ready']==['B001','B002','B003']
            manager.crew.invoke=scripted
            tab.locator('#crew details').filter(has_text='إعادة مرحلة ومراجعة').locator('summary').click()
            tab.select_option('#redoCrew','A06')
            tab.click('[data-crew=redo]')
            tab.wait_for_selector('#crew a[href="/watch"]')
            tab.click('[data-crew=inspect]')
            tab.wait_for_selector('#crew-log details')
            assert manager.crew.view()['status']=='REVIEW'
            assert not manager.current['approved']

            def retouch(agent, prompt, data, schema, log):
                if schema is PATH_CHANGE:
                    log(dict(agent=agent,thread='redraw',turn='replacement',test=True))
                    return dict(id='B002',layer=3,path='M 190 90 L 220 100 L 215 180 Z M 120 240 L 260 240 L 200 310 Z',reason='الحافة')
                if schema is REVEAL:
                    log(dict(agent=agent,thread='timing',turn='reveal',test=True))
                    return dict(id='B002',reason='موعد الكشف',cues=[
                        dict(layer=3,first=2,count=1,start_ms=500,subject='المثلث')])
                return scripted(agent,prompt,data,schema,log)

            manager.crew.invoke=retouch
            tab.locator('#crew details').filter(has_text='تصحيح مسار في رسم محفوظ').locator('summary').click()
            tab.select_option('#pathScene','B002')
            tab.fill('#pathLayer','3')
            tab.fill('#pathNote','أصلح الحافة')
            with tab.expect_response(lambda r:r.url.endswith('/api/crew') and r.request.method=='POST') as fixed:
                tab.click('[data-crew=retouch]')
            assert fixed.value.ok
            tab.locator('#crew .ct strong').filter(has_text='بانتظار مراجعتك').wait_for()
            assert manager.crew.view(True)['corrections'][-1]['turn']=='replacement'
            assert not manager.current['approved']
            tab.locator('#crew details').filter(has_text='ضبط توقيت تفصيل مرسوم').locator('summary').click()
            tab.select_option('#timeScene','B002')
            tab.fill('#timeLayers','٣')
            tab.fill('#timeNote','تأخير المثلث')
            with tab.expect_response(lambda r:r.url.endswith('/api/crew') and r.request.method=='POST') as timed:
                tab.click('[data-crew=timing]')
            assert timed.value.ok
            tab.locator('#crew .ct strong').filter(has_text='بانتظار مراجعتك').wait_for()
            draft = home/'episode.html'
            with tab.expect_download() as downloaded:
                tab.click('#crew a[download]')
            downloaded.value.save_as(draft)
            tab.goto(draft.as_uri())
            tab.wait_for_selector('#outline button',state='attached')
            tab.click('#forward')
            assert 'B002' in tab.inner_text('#time')
            def sample(ms):
                return tab.locator('#scrub').evaluate("""(e,ms)=>{
                  e.value=ms;e.dispatchEvent(new Event('input'));
                  return document.querySelector('#screen').getContext('2d').getImageData(400,530,1,1).data[0]
                }""",ms)
            assert (sample(1499),sample(1500))==(0xaa,0x11)
            tab.click('#back')
            tab.set_viewport_size(dict(width=412,height=870))
            assert tab.evaluate('document.documentElement.scrollWidth')==412
            if os.environ.get('FFPROBE') and tab.evaluate('!!window.VideoEncoder'):
                import subprocess
                with tab.expect_download(timeout=90000) as silent:
                    tab.click('#record')
                raw=subprocess.check_output([os.environ['FFPROBE'],'-v','error','-count_frames',
                    '-show_entries','format=duration:stream=codec_name,width,height,nb_read_frames',
                    '-of','json',str(silent.value.path())])
                result=json.loads(raw)
                track,=result['streams']
                assert (track['width'],track['height'],track['codec_name'])==(1920,1080,'vp8')
                assert int(track['nb_read_frames'])==100 and float(result['format']['duration'])==4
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
            print('PASS · synthetic crew · pause · diagnostic · redo · retouch · reveal · offline player · silent video · local audio track')
        finally:
            browser.close()
