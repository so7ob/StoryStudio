"""Adversarial offline replies for validation, billing boundaries and recovery."""
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from producer.astra import Blocked, validate_answer
from producer.crew import contracts, model, roles
from producer.manager import Conflict, Manager
from producer.validation import AnswerError
from test_crew import Scripted, send, wait


class Contracts(unittest.TestCase):
    def setUp(self):
        self.row = dict(id='B001', image='النافذة', action='تسكن', gaze='', hide='',
                        host='غائب', gesture='', cue_ms=0)
        self.data = dict(scenes=[dict(id='B001', line='')], voice=[dict(duration_ms=600)], locked=[])

    def validate(self, **changes):
        return contracts.validate('A06', self.data, deepcopy(roles.SHOTS),
                                  dict(scenes=[dict(self.row, **changes)]))

    def test_absence_silence_and_conditional_eyes(self):
        self.validate()
        self.validate(host='وسط', gesture='يرفع حاجبه', gaze='نحو الباب')
        with self.assertRaisesRegex(AnswerError, 'host'):
            self.validate(host='صوت فقط')
        self.data['scenes'][0]['line']='يعود المسافر'
        self.data['locked']=[dict(position='', hide='', gaze='-')]
        for off in contracts.OFF:
            self.validate(host=off)
            with self.assertRaisesRegex(AnswerError, 'gesture'):
                self.validate(host=off, gesture='لا إيماءة')
        self.data['locked'][0].update(gaze='إلى اليمين')
        with self.assertRaisesRegex(AnswerError, 'gaze'):
            self.validate()
        self.data['locked'][0].update(position='يسار')
        with self.assertRaisesRegex(AnswerError, 'host'):
            self.validate(host='يمين', gesture='يلوّح', gaze='إلى اليمين')
        with self.assertRaisesRegex(AnswerError, 'gesture'):
            self.validate(host='يسار', gaze='إلى اليمين')
        self.data['locked'][0].update(hide='أخف المفتاح')
        with self.assertRaisesRegex(AnswerError, 'hide'):
            self.validate(host='يسار', gesture='يلوّح', gaze='إلى اليمين')

    def test_general_post_reveal_caution_is_not_an_object_to_hide(self):
        from producer.astra_render import GENERAL_CAUTION
        self.data['locked']=[dict(position='يمين', gaze='الباب', hide=GENERAL_CAUTION)]
        self.validate(host='يمين', gesture='يخفض يده', gaze='الباب', hide='')

    def test_json_diagnostics_and_safe_nested_fields(self):
        for field, value, error in [('image', '', 'empty'), ('action', ' ', 'empty'),
                                    ('gaze', ' — ', 'placeholder'), ('hide', '-', 'placeholder'),
                                    ('host', 'سري', 'enum'), ('cue_ms', True, 'type'),
                                    ('cue_ms', 600, 'range'), ('hide', 'س'*2201, 'length')]:
            with self.subTest(field=field), self.assertRaises(AnswerError) as caught:
                self.validate(**{field:value})
            d=caught.exception.detail
            self.assertEqual((d['scene'],d['path'],d['code']),('B001','scenes[0].'+field,error))
            self.assertNotIn('سري', str(d))
        del self.row['gesture']
        with self.assertRaisesRegex(AnswerError, 'gesture'):
            self.validate()
        del self.row['id']
        with self.assertRaises(AnswerError) as missing:
            self.validate()
        self.assertEqual(missing.exception.detail['actual'],'missing')
        with self.assertRaises(AnswerError) as e:
            validate_answer(roles.EDIT, dict(mix='جيد', scenes=[dict(
                id='B008', transition='cut', reason='القطع', effects=[dict(sound='رنّة',at_ms='secret')])]))
        self.assertEqual(e.exception.detail['path'],'scenes[0].effects[0].at_ms')
        self.assertNotIn('secret',str(e.exception))
        for v in ('M 10 10 Z','M 1 1 L 2,,3','M 1 3 L 2 3,','M 1 3 L 2 3<script>'):
            self.assertFalse(roles.valid_path(v))

    def test_layer_count_and_missing_continuous_paint_are_distinct(self):
        layer=dict(subject='سطح',path='M 10 50 L 20 20 L 30 50 Z',fill='#aabbcc',
                   stroke='none',width=0,start_ms=1,end_ms=0)
        data=dict(self.data,bible=dict(palette=['#aabbcc']))
        for count, code in [(7,'count'),(49,'count'),(12,'continuity')]:
            row=dict(id='B001',background='#aabbcc',description='السطح',layers=[layer]*count)
            with self.assertRaises(AnswerError) as error:
                contracts.validate('A08',data,roles.ART,dict(scenes=[row]))
            problem=error.exception.detail
            self.assertEqual(problem['code'],code)
            if code=='count':
                self.assertIn(str(count),problem['reason'])

    def test_critic_voice_and_edit_contracts(self):
        s=dict(id='B001', delivery='صمت', duration_ms=600, pause_ms=600, pronunciation='')
        contracts.validate('A05',self.data,roles.VOICE,dict(persona='صوت',scenes=[s]))
        self.data['scenes'][0]['line']='قول'
        with self.assertRaisesRegex(AnswerError,'pause_ms'):
            contracts.validate('A05',self.data,roles.VOICE,dict(persona='صوت',scenes=[s]))
        self.data['locked']=[dict(required_fx_offsets_ms=[])]
        fx=dict(id='B001',transition='cut',reason='دليل',effects=[dict(at_ms=5,sound='نقر')])
        with self.assertRaisesRegex(AnswerError,'effects'):
            contracts.validate('A10',self.data,roles.EDIT,dict(mix='هادئ',scenes=[fx]))
        note=dict(id='B001',observation='خطأ',decision='revise',fix='')
        with self.assertRaisesRegex(AnswerError,'fix'):
            contracts.validate('A11',self.data,roles.CRITIC,dict(verdict='revise',report='نقد',scenes=[note]))
        note.update(fix='عدّل اليد')
        with self.assertRaisesRegex(AnswerError,'verdict'):
            contracts.validate('A11',self.data,roles.CRITIC,dict(verdict='review',report='نقد',scenes=[note]))

    def test_drawing_extends_only_the_current_turn_deadline(self):
        from test_astra import Transcript
        timeouts = []
        class Slow(Transcript):
            def ask(self, *args):
                timeouts.append(self.turn_timeout)
                raise Blocked('انتهت المهلة')
        for agent in ('A08', 'A06'):
            with self.assertRaises(Blocked):
                model.invoke(agent, 'test', {}, roles.ART, self.fail, Slow)
        self.assertEqual(timeouts, [1800, 720])

    def test_rejected_reply_has_attestation_and_no_raw_value_in_diagnostic(self):
        from test_astra import Transcript
        class Invalid(Transcript):
            def respond(inner, props, data):
                return dict(scenes=[dict(self.row,host='PERSONAL')])
        receipts=[]
        with self.assertRaises(AnswerError) as e:
            model.invoke('A06','test',self.data,roles.SHOTS,receipts.append,Invalid)
        self.assertEqual(len(receipts),1)
        self.assertEqual(receipts[0]['auth'],'chatgpt')
        self.assertIs(receipts[0]['rerouted'],False)
        self.assertNotIn('PERSONAL',str((receipts,e.exception.detail)))


class Recovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.m=Manager(self.root)
        self.m.command(dict(action='create',brief=dict(topic='الشباك',categories=['fiction'])))
        self.fake=Scripted()
        self.attempts=[]
        self.failure=None
        self.m.crew.invoke=self.run_one

    def run_one(self, agent, prompt, data, schema, log):
        part = data.get('repair')
        if part:
            self.attempts.append(deepcopy(data))
            if self.failure=='transport':
                raise Blocked('تغير الجهد')
        reply=self.fake(agent,prompt,data,schema,log)
        if agent=='A06':
            if self.failure=='order':
                reply['scenes'].reverse()
            elif not part or self.failure=='always':
                reply['scenes'][-1].update(gesture='',image='DO_NOT_ARCHIVE')
            else:
                reply['scenes'][0]['image']='تم التصحيح'
        return reply

    def test_legacy_timeout_counts_without_fabricating_a_receipt(self):
        from producer.crew.service import attempts
        journal = dict(calls=[{}], events=[dict(text='إرسال مهمة الوكيل إلى جلسة Astra مستقلة.')]*2)
        self.assertEqual(attempts(journal), 2)
        self.assertEqual(len(journal['calls']), 1)

    def test_targeted_repair_and_receipts(self):
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'REVIEW')
        state=self.m.crew.view(True)
        self.assertEqual(len(self.attempts),1)
        self.assertEqual([r['id'] for r in self.attempts[0]['scenes']],['B004'])
        self.assertEqual(state['diagnostics'][0]['path'],'scenes[3].gesture')
        self.assertEqual(state['calls'][3]['repair_scene'],'B004')
        self.assertEqual([r['image'] for r in state['outputs']['A06']['scenes']],
                         ['تجربة']*3+['تم التصحيح'])
        self.assertNotIn('DO_NOT_ARCHIVE',json.dumps(state))

    def test_partial_recovery_after_failure_and_restart(self):
        self.failure='transport'
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'HELD')
        self.assertEqual(len(self.attempts),1)
        self.assertEqual(len(self.m.crew.view(True)['pending']['ready']),3)
        other=Manager(self.root)
        self.failure=None
        other.crew.invoke=self.run_one
        send(other,'continue')
        self.assertEqual(wait(other)['status'],'REVIEW')
        self.assertEqual(self.fake.visited.count('A06'),2)
        self.assertEqual(len(self.attempts),2)
        self.assertEqual(self.attempts[0],self.attempts[1])

    def test_no_automatic_repair_on_swapped_ids(self):
        self.failure='order'
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'HELD')
        self.assertFalse(self.attempts)
        self.assertEqual(self.m.crew.view()['diagnostics'][-1]['code'],'identity')

    @patch.dict(os.environ,STORYSTUDIO_CREW_REPAIRS='1')
    def test_retry_budget_survives_continue(self):
        self.failure='always'
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'HELD')
        send(self.m,'continue')
        self.assertEqual(wait(self.m)['status'],'HELD')
        self.assertEqual(len(self.attempts),1)
        self.assertEqual(self.fake.visited.count('A06'),2)
        self.assertEqual(len(self.m.crew.view(True)['pending']['ready']),3)

    def test_player_refuses_crossed_art_and_caption_gap(self):
        from producer.crew.screen import film
        from producer.manager import Conflict
        self.m.crew.invoke=self.fake
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'REVIEW')
        state=self.m.crew.view(True)
        rows=state['outputs']['A08']['scenes']
        rows.reverse()
        with self.assertRaises(Conflict):
            film(state)
        rows.reverse()
        state['outputs']['A09']['scenes'][0]['cues'][0]['start']=10
        with self.assertRaises(Conflict):
            film(state)

    @patch.dict(os.environ, STORYSTUDIO_CREW_CALLS='2')
    def test_attempt_limit_before_third_session(self):
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'HELD')
        self.assertEqual(self.fake.visited,['A04','A05'])
        self.assertEqual(self.m.crew.view()['attempts'],2)

    def test_retry_held_drawing_batch_keeps_completed_prefix(self):
        self.fake.fail_at=6
        self.m.crew.invoke=self.fake
        send(self.m)
        self.assertEqual(wait(self.m)['art'],3)
        saved=self.m.crew.view(True)['art']
        send(self.m,'redo',agent='A08')
        self.assertEqual(wait(self.m)['status'],'REVIEW')
        self.assertEqual(self.fake.visited.count('A08'),3)
        self.assertEqual(saved,self.m.crew.view(True)['outputs']['A08']['scenes'][:3])

    def test_path_correction_only_replaces_the_selected_geometry(self):
        self.m.crew.invoke=self.fake
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'REVIEW')
        before=self.m.crew.view(True)
        for scene,layer,note in [('B999',1,'اليد'),('B002',9,'اليد'),('B002',True,'اليد'),('B002',1,' ')]:
            with self.assertRaises(Conflict):
                send(self.m,'retouch',scene=scene,layer=layer,note=note)
        path='M 5 97 L 54 110 L 30 200 Z'
        def redraw(agent,prompt,data,schema,log):
            if schema is roles.PATH_CHANGE:
                self.assertEqual((agent,data['drawing']['id'],data['change']['layer']),('A08','B002',1))
                log(dict(agent=agent,thread='path-thread',turn='path-turn',test=True))
                return dict(id='B002',layer=1,path=path,reason='إظهار اليد')
            return self.fake(agent,prompt,data,schema,log)
        self.m.crew.invoke=redraw
        send(self.m,'retouch',scene='B002',layer=1,note='اليد')
        self.assertEqual(wait(self.m)['status'],'REVIEW')
        after=self.m.crew.view(True)
        self.assertEqual([c['agent'] for c in after['calls'][len(before['calls']):]],['A08','A09','A10','A11'])
        self.assertEqual(after['corrections'][0]['turn'],'path-turn')
        before['outputs']['A08']['scenes'][1]['layers'][0]['path']=path
        self.assertEqual(after['outputs'],before['outputs'])

    def test_retouch_refuses_other_layer_and_preserves_paused_art(self):
        self.fake.fail_at=6
        self.m.crew.invoke=self.fake
        send(self.m)
        self.assertEqual(wait(self.m)['art'],3)
        saved=self.m.crew.view(True)['art']
        def wrong(agent,prompt,data,schema,log):
            log(dict(agent=agent,thread='wrong-thread',turn='wrong-turn',test=True))
            return dict(id='B003',layer=3,path='M 10 10 L 50 90 Z',reason='الحدود')
        self.m.crew.invoke=wrong
        send(self.m,'retouch',scene='B003',layer=1,note='رسم اليد')
        self.assertEqual(wait(self.m)['status'],'HELD')
        self.assertEqual(self.m.crew.view(True)['art'],saved)

    def test_drawing_repairs_one_bad_palette_row(self):
        calls=[]
        def wrong_colour(agent, prompt, data, schema, log):
            reply=self.fake(agent,prompt,data,schema,log)
            if agent=='A08':
                calls.append([x['id'] for x in data['scenes']])
                if len(calls)==1:
                    reply['scenes'][1]['layers'][3]['fill']='#010203'
            return reply
        self.m.crew.invoke=wrong_colour
        send(self.m)
        self.assertEqual(wait(self.m)['status'],'REVIEW')
        self.assertEqual(calls,[['B001','B002','B003'],['B002'],['B004']])
        d=self.m.crew.view()['diagnostics'][0]
        self.assertEqual((d['path'],d['scene']),('scenes[1].layers[3].fill','B002'))

    def test_transport_incidents_are_not_repaired(self):
        from producer.astra import Astra
        from producer.validation import TransportError
        for method,params,code in [
                ('error',dict(error=dict(codexErrorInfo='usageLimitExceeded',message='PRIVATE')), 'quota'),
                ('model/rerouted',{},'rerouted'),
                ('account/updated',dict(authMode='apiKey'),'auth'),
                ('thread/settings/updated',dict(threadSettings=dict(model='other')),'identity')]:
            with self.assertRaises(TransportError) as error:
                Astra()._notify(method,params)
            self.assertEqual(error.exception.detail['code'],code)
            self.assertNotIn('PRIVATE',str(error.exception.detail))


class Montage(unittest.TestCase):
    def test_shared_cast_eye_is_not_a_host_gaze(self):
        for side in ('','يمين'):
            state=dict(info=dict(route='fiction',director=dict(
                boards=[dict(id='B001',position=side,gaze='ينظر المسافر إلى الباب')],
                cast=[dict(id='B001',side=side,shown=bool(side),eye='ينظر المسافر إلى الباب')],
                moments={'B001':[]})))
            row=roles.locked(state)[0]
            self.assertEqual(row['host_eye'],'')
            self.assertEqual(row['gaze'],'ينظر المسافر إلى الباب')

    def test_timing_reuses_artwork_and_only_reruns_edit_and_critic(self):
        from producer.crew import timing, screen
        with tempfile.TemporaryDirectory() as tmp:
            m=Manager(Path(tmp))
            m.command(dict(action='create',brief=dict(topic='الشباك',categories=['fiction'])))
            scripted=Scripted()
            new='M 4 7 L 5 6 L 1 7 Z'
            def run(agent,prompt,data,schema,log):
                if schema is timing.REVEAL:
                    self.assertEqual(data['id'],'B002')
                    self.assertEqual(data['layers'][0]['subpaths'][1],new)
                    log(dict(agent=agent,thread='split',turn='split-turn',test=True))
                    return dict(id='B002',reason='للتوقيت',cues=[
                        dict(layer=1,first=1,count=1,start_ms=500,subject='الطائر')])
                reply=scripted(agent,prompt,data,schema,log)
                if agent=='A08':
                    for scene in reply['scenes']:
                        scene['layers'][0]['path']+=' '+new
                return reply
            m.crew.invoke=run
            send(m)
            self.assertEqual(wait(m)['status'],'REVIEW')
            before=m.crew.view(True)
            for invalid in ([],[1,1],[0],[2],[True],None):
                with self.assertRaises(Conflict):
                    send(m,'timing',scene='B002',layers=invalid,note='الكشف')
            send(m,'timing',scene='B002',layers=[1],note='الكشف')
            self.assertEqual(wait(m)['status'],'REVIEW')
            state=m.crew.view(True)
            self.assertEqual([x['agent'] for x in state['calls'][len(before['calls']):]],['A10','A11'])
            art=screen.film(state)['scenes'][1]['art']
            self.assertEqual(art['layers'][0]['initial_path'],new)
            self.assertEqual(art['layers'][0]['reveal_ms'],500)
            self.assertEqual(state['outputs']['A08'],before['outputs']['A08'])
            for field,value in [('count',2),('first',0),('start_ms',1000),('start_ms',0)]:
                bad=deepcopy(state)
                bad['outputs']['A10']['scenes'][1]['reveal']['cues'][0][field]=value
                with self.assertRaises(AnswerError):
                    screen.film(bad)
