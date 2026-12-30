"""Offline structural exercises. The synthetic advisor is injected only by tests."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from producer.manager import Manager, Conflict
from producer.astra import Blocked, validate_answer
from producer.crew.roles import valid_path
from producer.crew.screen import film
from producer.crew import model
from producer.crew.service import ORDER


class Scripted:
    def __init__(self):
        self.visited = []
        self.fail_at = None
        self.wait = None

    def __call__(self, agent,prompt,base,schema,log):
        self.visited.append(agent)
        if self.wait:
            self.wait.wait(4)
        if self.fail_at == len(self.visited):
            raise Blocked('انقطاع تجريبي')
        num=len(self.visited)
        log(dict(agent=agent,thread='test-thread-'+str(num),turn='test-turn-'+str(num),test=True))
        rows=base.get('scenes',[])
        result={}
        out=[]
        if agent=='A04':
            result.update(title='الجرس المفقود',arc='بداية وعقدة وحل')
            rows=base['locked'] or [dict(id='B00'+str(i),text='مشهد قصير') for i in range(1,5)]
        if agent=='A05':
            result['persona']='راوٍ للتجربة'
        if agent=='A07':
            result.update(style='اختبار',palette=['#aabbcc','#112233','#eeeeee'],characters=['مريم'],props=['جرس'])
        if agent=='A10':
            result['mix']='دون موسيقى'
        if agent=='A11':
            result.update(verdict='review',report='مراجعة تجريبية')
        for i,row in enumerate(rows):
            s=dict(id=row['id'])
            if agent=='A04':
                s.update(line=row['text'],beat='تجربة',refs=[f['ref'] for f in base['facts']])
            if agent=='A05':
                s.update(delivery='تجربة',duration_ms=1000,pause_ms=0,pronunciation='تجربة')
                if base['locked']:
                    b=base['locked'][i]
                    s.update(duration_ms=b['clock'][1]-b['clock'][0],
                             pause_ms=sum(m['to']-m['from'] for m in b['moments'] if not m['text']))
            if agent=='A06':
                s.update(image='تجربة',action='تجربة',gaze='تجربة',hide='تجربة',
                         host='يمين',gesture='تجربة',cue_ms=50)
                if base['locked']:
                    b=base['locked'][i]
                    s.update(host=b['position'] or 'غائب',gesture=b['gesture'])
            if agent=='A07':
                s.update(continuity='تجربة')
            if agent=='A08':
                s.update(description='رسم اختباري',background='#aabbcc',
                         layers=[dict(subject='اختبار',fill='#112233',stroke='none',width=0,
                                 path=f'M {j*90} 90 L {j*90+50} 100 L {j*90+30} 200 Z',
                                 start_ms=0,end_ms=0) for j in range(8)])
            if agent=='A09':
                s.update(position='وسط',emphasis='',reason='تجربة')
            if agent=='A10':
                fxs=[]
                if base['locked']:
                    b=base['locked'][i]
                    fxs=[dict(sound=b['effect'],at_ms=m['from']-b['clock'][0]+m['fx_at'])
                         for m in b['moments'] if m['fx_at']>=0]
                s.update(transition='cut',reason='تجربة',effects=fxs)
            if agent=='A11':
                s.update(observation='تجربة',decision='keep',fix='')
            out.append(s)
        result['scenes']=out
        validate_answer(schema,result)
        return result


def wait(m):
    limit=time.monotonic()+8
    while m.crew.active and time.monotonic()<limit:
        time.sleep(.012)
    assert not m.crew.active
    return m.crew.view()


def send(m, action='start', **params):
    p=m.current
    return m.crew.command(dict(action=action,id=p['id'],sequence=p['sequence'],
             version=p['version'],digest=p.get('digest'),revision=m.crew.view()['revision'],**params))


class Chain(unittest.TestCase):
    def setUp(self):
        home=tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root=Path(home.name)
        self.m=Manager(self.root)
        self.mock=Scripted()
        self.m.crew.invoke=self.mock

    def create(self):
        self.m.command(dict(action='create',brief=dict(topic='الجرس المفقود',categories=['fiction'])))
        self.assertEqual(self.m.crew.view()['mode'],'title')

    def test_story_and_edit_resume(self):
        self.create()
        send(self.m)
        state=wait(self.m)
        self.assertEqual(state['status'],'REVIEW',state)
        self.assertEqual(state['done'],list(ORDER[2:]))
        self.assertEqual(self.mock.visited,['A04','A05','A06','A07','A08','A08','A09','A10','A11'])
        movie=film(self.m.crew.view(True))
        self.assertFalse(movie['approved'])
        self.assertEqual(movie['duration'],4000)
        self.assertFalse(self.m.current['approved'] or self.m.current['exported'])
        with self.assertRaises(Conflict):
            send(self.m,'continue')
        send(self.m,'redo',agent='A09')
        wait(self.m)
        self.assertEqual(self.mock.visited[9:],['A09','A10','A11'])
        self.assertEqual(len(list(self.root.rglob('*-r*.json'))),1)

    def test_drawing_checkpoint_and_process_restart(self):
        self.create()
        self.mock.fail_at=6
        send(self.m)
        state=wait(self.m)
        self.assertEqual((state['status'],state['next'],state['art']),('HELD','A08',3))
        other=Manager(self.root)
        other.crew.invoke=self.mock
        send(other,'continue')
        self.assertEqual(wait(other)['status'],'REVIEW')
        self.assertEqual(self.mock.visited.count('A08'),3)
        self.assertEqual(self.mock.visited.count('A04'),1)
        f=other.crew.path(other.current)
        raw=json.loads(f.read_text())
        raw['outputs']['A04']['title']='تغيير'
        f.write_text(json.dumps(raw))
        with self.assertRaises(Conflict):
            other.crew.view()

    def test_one_story_and_pause(self):
        from threading import Event
        self.create()
        self.mock.wait=Event()
        send(self.m)
        while not self.mock.visited:
            time.sleep(.01)
        with self.assertRaises(Conflict):
            self.m.command(dict(action='archive',id=self.m.current['id'],sequence=self.m.current['sequence']))
        with self.assertRaises(Conflict):
            send(self.m)
        send(self.m,'pause')
        self.assertTrue(self.m.crew.view()['pause'])
        self.mock.wait.set()
        self.assertEqual(wait(self.m)['status'],'PAUSED')
        send(self.m,'continue')
        self.assertEqual(wait(self.m)['status'],'REVIEW')

    def test_no_religion_shortcut(self):
        self.m.command(dict(action='create',brief=dict(topic='أصحاب الجنة في سورة القلم',categories=['quran'])))
        self.assertEqual(self.m.crew.view()['mode'],'research')
        with patch('producer.crew.research.discover',return_value={'proposed':{'verdict':'hold','facts':[]}}):
            send(self.m)
            self.assertEqual(wait(self.m)['status'],'UNSUPPORTED')
        with self.assertRaises(Conflict):
            send(self.m,'redo',agent='A04')
        with self.assertRaises(Conflict):
            send(self.m,'continue')
        self.assertFalse(self.mock.visited)

    def test_required_research_pause_before_writer(self):
        self.m.command(dict(action='create',brief=dict(topic='أصحاب الفيل',categories=['quran'])))
        facts=[dict(ref='F001',claim='مادة تجريبية')]
        with patch('producer.crew.research.discover',return_value={'proposed':{'verdict':'candidate','facts':facts}}), \
             patch('producer.crew.research.audit',return_value={'supported':facts}):
            send(self.m)
            s=wait(self.m)
            self.assertEqual((s['status'],s['next']),('PAUSED','A04'))
        self.assertFalse(self.mock.visited)
        send(self.m,'continue')
        self.assertEqual(wait(self.m)['status'],'REVIEW')

    def test_paths_and_model_policy(self):
        self.assertFalse(valid_path('M 0 0 <script>'))
        self.assertFalse(valid_path('M 0 0 L 9'))
        self.assertTrue(valid_path('M 0 0 Q 1 2 3 4 Z'))
        class Fake:
            def __enter__(self):
                return self
            def __exit__(self,*args):
                pass
            def ask(self,*args):
                self.receipt={'model':'other'}
                return {}
        with self.assertRaises(Blocked):
            model.invoke('A04','test',{}, {},lambda x:None,Fake)

    def test_profiles_and_offline_draft(self):
        from producer.crew.screen import offline
        self.assertEqual(len({model.instructions(k) for k in ORDER}),10)
        self.create()
        send(self.m)
        wait(self.m)
        s=self.m.crew.view(True)
        s['outputs']['A04']['title']='</script><script>alert(1)</script>'
        html=offline(s).decode()
        self.assertNotIn('test-thread-',html)
        self.assertNotIn('<script>alert(1)',html)
        self.assertIn('type="application/json" id="draft"',html)
        self.assertNotIn('<script defer src=',html)

    def test_malformed_or_stale_command_cannot_start(self):
        self.create()
        with self.assertRaises(Conflict):
            self.m.crew.command(dict(action='start',id=self.m.current['id'],version=1,revision=0,sequence=0))
        with self.assertRaises(ValueError):
            send(self.m,term='https://example.org/')
        self.assertFalse(self.mock.visited)

    def test_reject_added_religious_material_in_fiction(self):
        from producer.crew.roles import writer
        self.create()
        def invalid(*args):
            return dict(title='أصحاب الفيل',arc='تجربة',scenes=[dict(id='B001',line='عبارة',beat='فعل',refs=[])])
        with self.assertRaisesRegex(Blocked,'ديني'):
            writer({'route':'fiction'},self.m.current,{},invalid)

    def test_no_reuse_of_turn_id(self):
        self.create()
        def repeat(agent, prompt, data, schema, log):
            return self.mock(agent, prompt, data, schema, lambda r: log(dict(r,turn='repeat')))
        self.m.crew.invoke=repeat
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'HELD')
        self.assertEqual(self.m.crew.view()['done'],['A04'])

    def test_verified_trial_copy_without_resending(self):
        from test_astra import Transcript
        from producer.astra_verify import trilogy
        from producer.crew.service import open_trial
        with patch('producer.astra.Astra',Transcript):
            trilogy(self.root)
        root=next((self.root/'astra-trials').iterdir())
        path=next((root/'promise').glob('*/producer/plan.json'))
        before=path.read_bytes()
        open_trial(self.m,root.name,'promise')
        self.assertEqual(self.m.crew.view()['mode'],'direction')
        self.assertFalse(self.mock.visited)
        with self.assertRaises(Blocked):
            open_trial(self.m,root.name,'sound')
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(Manager(self.root).current['id'],self.m.current['id'])
        send(self.m)
        s=wait(self.m)
        self.assertEqual(s['status'],'REVIEW',s)
        self.assertEqual([x['line']for x in film(self.m.crew.view(True))['scenes']],
                         [x['text']for x in self.m.current['info']['director']['boards']])
