"""One resumable crew run for each immutable episode version."""
from copy import deepcopy
import re
from threading import Thread
from ziydia_live.core import write, fingerprint
from ..accountability import gate
from ..astra import Blocked, check
from ..astra_verify import verify
from ..manager import Conflict, load, stamp, plan_digest
from ..planning import inspect_plan
from ..spec import AGENTS, scope
from . import model, research, roles

ORDER = tuple(f'A{i:02}' for i in range(2,12))


def binding(p):
    return fingerprint([plan_digest(p), p.get('reviews'), p.get('review_seal')])


def entry(p):
    i, b = p['info'], p['brief']
    route = i['route']
    if p.get('demo') or scope(b)[0]!=route or p['status'] in ('PAUSED','RUNNING','ARCHIVED'):
        return ''
    if p['steps'][0]['status']=='WAITING_USER' or gate(p):
        return ''
    if route=='ziydia' and p['status']=='HELD' and not i['issues']:
        return 'research'
    if route=='fiction':
        if (p['status']=='WAITING_USER' and i.get('planning_revision')==7
                and i.get('director',{}).get('status')=='REVIEW'):
            return 'direction'
        # Only an explicitly fictional seed without a protected draft can be developed from a title.
        if (p['status']=='WAITING_INPUT' and not b['idea'] and not b['verbatim']
                and 'fiction' in b['categories'] and len(i['issues'])==1
                and 'لا يحدّد الحدث' in i['issues'][0]):
            return 'title'
    return ''


def settings(data):
    term, rank = data.get('term',''), data.get('rank',1)
    category, near = data.get('scope','tafsir'), data.get('near','')
    if (not isinstance(term,str) or len(term)>120 or re.search(r'[:/\r\n]',term)
            or type(rank)!=int or not 1<=rank<=20 or category not in ('tafsir','all')
            or near not in ('','previous','next')):
        raise ValueError('تحقق من عبارة البحث والمرتبة والسياق.')
    return dict(term=term.strip(), rank=rank, scope=category, near=near)


class Crew:
    def __init__(self, manager, invoke=model.invoke):
        self.m = manager
        self.invoke = invoke
        self.active = False
        if manager.current:
            s = self.get(manager.current)
            if s and s['status']=='RUNNING':
                s['status']='HELD'
                self.save(s,'انقطع التنفيذ. افحص آخر طلب قبل استئناف المرحلة غير المكتملة.')

    def path(self, p):
        folder = self.m.path(p['id']).parent.parent/'crew'
        path = folder/('v%d.json' % p['version'])
        if folder.is_symlink() or path.is_symlink():
            raise Conflict('مسار تسليم غير صالح.')
        return path

    def get(self, p):
        path = self.path(p)
        if not path.is_file():
            return None
        s = load(path)
        if s.pop('seal',None)!=fingerprint(s) or (s['id'],s['version'])!=(p['id'],p['version']):
            raise Conflict('تغيّر سجل الفريق على القرص. استعد النسخة السليمة.')
        return s

    def save(self, s, text):
        with self.m.lock:
            current = self.get(s)
            if (current or {}).get('revision',0)!=s['revision']:
                raise Conflict('تغيّرت نسخة التنفيذ.')
            s['revision']+=1
            s['events'].append(dict(time=stamp(), text=text, agent=s['next']))
            write(self.path(s), dict(s,seal=fingerprint(s)))

    def view(self, full=False):
        with self.m.lock:
            p=self.m.current
            if not p:
                return {}
            s=self.get(p)
            mode=entry(p)
            out=dict(id=p['id'],version=p['version'], mode=mode,
                     roles={k:AGENTS[k] for k in ORDER}, status='IDLE', revision=0,
                     next='A02' if mode=='research' else 'A04')
            if s:
                if s['binding']!=binding(p):
                    return dict(out,status='STALE',revision=s['revision'])
                if full:
                    return deepcopy(s)
                for key in ('revision','next','status','pause','opts'):
                    out[key]=s[key]
                out.update(events=s['events'][-12:], calls=len(s['calls']),
                           done=list(s['outputs']), art=len(s['art']),
                           blocked=s.get('blocked',''), playable='A10' in s['outputs'],
                           scenes=len(s['outputs'].get('A04',{}).get('scenes',[])))
            return out

    def command(self,data):
        with self.m.lock:
            p=self.m.current
            if not isinstance(data,dict) or not p or data.get('id')!=p['id'] or (
                any(type(data.get(x)) is not int for x in ('sequence','version','revision')) or
                data.get('sequence')!=p['sequence'] or data.get('version')!=p['version']
                or load(self.m.path(p['id']))!=p):
                raise Conflict('تغيّرت القصة. حدّث العرض.')
            mode=entry(p)
            s=self.get(p)
            action=data.get('action')
            if not mode or data.get('revision')!=(s or {}).get('revision',0):
                raise Conflict('تغيّرت المرحلة أو لم تستوف القصة شروط التسليم.')
            if action=='pause' and self.active and s and s['status']=='RUNNING':
                self.pausing=True
                return dict(self.view(),pause=True)
            if self.active or (s and s['status']=='RUNNING'):
                raise Conflict('هناك وكيل يعمل بالفعل.')
            if mode=='direction':
                if p['digest']!=data.get('digest') or any(c['status']!='PASS' for c in inspect_plan(p)):
                    raise Conflict('لم تجتز الخطة فحص التسليم.')
                try:
                    verify(p)
                except (Blocked, KeyError, TypeError, ValueError, IndexError) as exc:
                    raise Conflict('لم تُثبت مراجعة الخطة وسجل Astra.') from exc
            if action=='start' and not s:
                s=dict(id=p['id'],version=p['version'],binding=binding(p),mode=mode,
                       revision=0,outputs={},calls=[],art=[],events=[],pause=False,opts=settings(data),
                       next='A02' if mode=='research' else 'A04', approved=False, exported=False)
            elif not s or s['binding']!=binding(p):
                raise Conflict('النسخة غير مطابقة. أعد التخطيط لفتح مسار جديد.')
            elif action=='redo':
                target=data.get('agent')
                if target not in s['outputs'] and target!=s['next']:
                    raise Conflict('لا يمكن تخطي مرحلة.')
                if target not in ORDER or (mode!='research' and target in ('A02','A03')):
                    raise Conflict('مرحلة غير صالحة.')
                note = data.get('note','')
                if not isinstance(note,str) or len(note)>1500:
                    raise ValueError('أقصى طول لملاحظة إعادة العمل 1500 حرف.')
                path=self.path(p)
                write(path.with_name(f"v{p['version']}-r{s['revision']}.json"),dict(s,seal=fingerprint(s)))
                s['revision_request'] = dict(
                    target=target, note=note.strip(),
                    fixes=[dict(id=x['id'],fix=x['fix']) for x in
                           s['outputs'].get('A11',{}).get('scenes',[]) if x['decision']=='revise'])
                for agent in ORDER[ORDER.index(target):]:
                    s['outputs'].pop(agent,None)
                if target<='A08':
                    s['art']=[]
                if target=='A02':
                    s['opts']=settings(data)
                s['next']=target
            elif action!='continue' or s['status'] not in ('HELD','PAUSED'):
                raise Conflict('تعذّر الاستئناف. راجع سبب التعليق أو أعد المرحلة.')
            if s['next']=='A04' and mode=='research' and not s['outputs']['A03']['supported']:
                raise Conflict('لا يمكن تمرير وقائع غير موثقة إلى الكاتب.')
            if action == 'continue' and s['next']=='A02' and s['opts'] != settings(data):
                raise Conflict('لتغيير عبارة البحث اختر بحثًا جديدًا.')
            s.update(status='RUNNING',pause=False,blocked='')
            self.pausing=False
            self.save(s,'طلب المالك تشغيل '+s['next']+' لإعداد مسودة مراجعة.')
            self.active=True
            Thread(target=self.run,args=(deepcopy(p),s),daemon=True).start()
            return self.view()

    def run(self,p,s):
        def save(text):
            s['pause']=self.pausing
            self.save(s,text)

        def log(record):
            check(not any(r['thread']==record['thread'] or r['turn']==record['turn']
                          for r in s['calls']), 'يجب فصل جلسات الوكلاء.')
            s['calls'].append(record)
            save('اكتمل طلب Astra 6.3 Max. جارٍ فحص المخرجات.')

        def ask(agent,prompt,data,schema):
            check(agent==s['next'])
            if self.pausing:
                raise InterruptedError
            save('إرسال مهمة '+AGENTS[agent]+' إلى جلسة Astra مستقلة.')
            req=s.get('revision_request')
            if req and agent==req['target'] and agent not in ('A02','A03','A11'):
                prompt += ' راجع طلب التعديل في revision_request ضمن صلاحياتك. لا تغيّر النص أو الأدلة المقفلة.'
                data=dict(data,revision_request=req)
            return self.invoke(agent,prompt,data,schema,log)

        def checkpoint(rows):
            s['art']=list(rows)
            save('حُفظ رسم '+str(len(rows))+' لوحة.')

        try:
            ctx=roles.brief(p)
            folder=self.m.root/'r01'
            for agent in ORDER[ORDER.index(s['next']):]:
                if self.pausing:
                    raise InterruptedError
                save('بدء '+AGENTS[agent])
                done=s['outputs']
                if agent=='A02':
                    result=research.discover(ctx,ask,save,folder,
                                             f"{p['id']}-v{p['version']}",s['opts'])
                elif agent=='A03':
                    result=research.audit(ctx,done['A02'],ask,save,folder)
                else:
                    result=roles.production(agent,ctx,p,done,ask,s['art'],checkpoint)
                done[agent]=result
                if agent=='A08':
                    s['art']=[]
                if (agent=='A02' and (result['proposed']['verdict']!='candidate'
                                      or not result['proposed']['facts'])
                    or agent=='A03' and not result['supported']):
                    s.update(status='UNSUPPORTED',blocked='تعذّر إثبات أصل القصة. راجع الدليل وأعد البحث.')
                    save(s['blocked'])
                    return
                if agent=='A11':
                    s['status']=result['verdict'].upper()
                    save('اكتمل فحص المخطط. النسخة للمراجعة وحدها.' if s['status']=='REVIEW'
                         else 'طلب الناقد تعديلات. راجع المشاهد ثم أعد الوكيل المعني.')
                    return
                s['next']=ORDER[ORDER.index(agent)+1]
                if self.pausing or p['brief']['mode']=='supervised' or agent=='A03':
                    s['status']='PAUSED'
                save('اكتمل '+agent+' وحُفظ تسليمه. التالي '+s['next'])
                if s['status']=='PAUSED':
                    return
        except InterruptedError:
            s['status']='PAUSED'
            save('توقف قبل الطلب التالي بأمر المالك.')
        except Exception as exc:
            s['status']='HELD'
            s['blocked']=str(exc)[:300] if isinstance(exc,Blocked) else (
                'تعذر إتمام المرحلة. افحص متطلبات التشغيل. '+type(exc).__name__)
            save(s['blocked'])
        finally:
            with self.m.lock:
                self.active=False


def open_trial(manager, run_id, key):
    """Copy only a verified, complete A01 trial to the desk. Never rerun the model."""
    from ..astra_verify import _inspect_trial, _trial_root
    from ..trilogy import briefs
    from ..manager import event
    with manager.lock:
        check(key in ('sound','promise','clue'), 'اختر sound أو promise أو clue.')
        root = _trial_root(manager.root, run_id)
        reports, _ = _inspect_trial(root, list(briefs()))
        check(key in reports, 'لا يمكن فتح هذه القصة. لم تكتمل خطتها أو لم يُثبت تشغيلها.')
        source = next((root/key).glob('a01_*/producer/plan.json'))
        plan = load(source)
        check(plan['digest']==reports[key]['digest'] and entry(plan)=='direction',
              'خطة التجربة غير مؤهلة لتسليم المسودة.')
        verify(plan)
        if manager.current:
            check(manager.current.get('digest')==plan['digest'] and manager.current['id']==plan['id'],
                  'هناك قصة أخرى مفتوحة. احفظها وأغلقها من الصفحة أولًا.')
            return
        path = manager.path(plan['id'])
        check(not path.parent.parent.exists(), 'توجد نسخة محفوظة بهذا المعرّف. لم أستبدلها.')
        for j in range(1, plan['version']):
            old = source.with_name(f'v{j}.json')
            if old.is_file():
                prior = load(old)
                check(prior['id']==plan['id'] and prior['version']==j)
                write(path.with_name(old.name), prior)
        event(plan, 'فُتحت نسخة من تجربة موثقة للمراجعة دون إعادة توليدها.')
        manager.save(plan)
