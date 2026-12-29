"""Contracts for the writer, voice direction, boards, art, text, edit and review."""
import re
from ..astra import TEXT, OPTIONAL_TEXT, obj, enum, check
from ..controls import classify
from .model import array

INT = {'type':'integer'}
SCRIPT = obj(dict(title=TEXT, arc=TEXT, scenes=array(obj(dict(
    id=TEXT, line=OPTIONAL_TEXT, beat=TEXT, refs=array(TEXT))))))
VOICE = obj(dict(persona=TEXT, scenes=array(obj(dict(
    id=TEXT, delivery=TEXT, duration_ms=INT, pause_ms=INT, pronunciation=TEXT)))))
SHOTS = obj(dict(scenes=array(obj(dict(
    id=TEXT, image=TEXT, action=TEXT, gaze=TEXT, hide=TEXT,
    host=enum(['يمين','يسار','غائب','وسط']), gesture=TEXT, cue_ms=INT)))))
BIBLE = obj(dict(style=TEXT, palette=array(TEXT), characters=array(TEXT),
                 props=array(TEXT), scenes=array(obj(dict(id=TEXT, continuity=TEXT)))))
ART = obj(dict(scenes=array(obj(dict(id=TEXT, description=TEXT, background=TEXT,
    layers=array(obj(dict(subject=TEXT, path=TEXT, fill=TEXT, stroke=TEXT, width=INT,
                          start_ms=INT, end_ms=INT))))))))
TYPE = obj(dict(scenes=array(obj(dict(id=TEXT, position=enum(['يمين','وسط','يسار']),
                    emphasis=OPTIONAL_TEXT, reason=TEXT)))))
EDIT = obj(dict(mix=TEXT, scenes=array(obj(dict(
    id=TEXT, transition=enum(['cut','fade']), reason=TEXT,
    effects=array(obj(dict(sound=TEXT, at_ms=INT))))))))
CRITIC = obj(dict(verdict=enum(['review','revise']), report=TEXT, scenes=array(obj(dict(
    id=TEXT, observation=TEXT, decision=enum(['keep','revise']), fix=OPTIONAL_TEXT)))))
HEX = re.compile(r'#[0-9a-fA-F]{6}')
PATH = re.compile(r'M(?:[MLCQZ0-9,. -])*')
LOCK_FIELDS = ('id','text','clock','action','hide','effect','gesture','delivery','meaning')


def brief(state):
    b, info = state['brief'], state['info']
    return dict(topic=b['topic'], route=info['route'], language=info['language'],
                audience=info['audience'], goal=b['goal'], style=b['presentation'],
                requested_panels=b['panels'], seconds=b['seconds'])


def locked(state):
    d = state['info'].get('director', {})
    return [{**{k:b[k] for k in LOCK_FIELDS}, 'moments':d['moments'][b['id']]}
            for b in d.get('boards', [])] if state['info']['route']=='fiction' else []


def ordered(reply, ids):
    rows = reply['scenes']
    check([x['id'] for x in rows] == ids, 'اختلف عدد اللوحات أو معرّفاتها أو ترتيبها.')
    return rows


def writer(ctx, state, previous, ask):
    boards = locked(state)
    facts = previous.get('A03', {}).get('supported', [])
    religious = ctx['route']=='ziydia'
    check(not religious or facts, 'لا كتابة بلا وقائع دقّقها A03.')
    payload = dict(ctx, locked=boards, facts=facts)
    if not religious:
        payload['idea'] = state['brief']['idea']
    result = ask('A04', """اكتب معالجة وسيناريو حكواتي واحد من افتتاح إلى خاتمة بلا موسيقى.
إذا وجدت locked، انسخ id وtext إلى line حرفيًا، بما فيه الصمت، واكتب beat لدور كل لوحة في الحبكة.
إذا كانت فارغة فأنشئ لوحات قصيرة بمعرّفات B001 ثم B002 وهكذا وعبارات سهلة الأداء.
في الخيال refs فارغة. في مسار المكتبة اعتمد facts وحدها، وكل لوحة مرتبطة بمعرفات ref التي تسندها،
دون نقل آية أو حديث حرفيًا أو اختراع حوار أو تفصيل أو تزيين غير موثق.""", payload, SCRIPT)
    scenes = result['scenes']
    check(0 < len(scenes) <= 240 and any(x['line'] for x in scenes), 'سيناريو فارغ أو طويل جدًا.')
    ordered(result, [x['id'] for x in boards] or [f'B{i+1:03}' for i in range(len(scenes))])
    refs = {f['ref'] for f in facts}
    for i, scene in enumerate(scenes):
        check(not boards or scene['line']==boards[i]['text'], 'غيّر الكاتب النص المقفل أو الصمت.')
        check(set(scene['refs']) <= refs and (not religious or scene['refs']),
              'تتضمن اللوحة إحالة ناقصة أو غير موثقة.')
        check(not scene['line'] or re.search('[ء-ي]', scene['line']), 'يجب أن يكون السرد عربيًا.')
    if not religious:
        text = ' '.join(x['line']+' '+x['beat'] for x in scenes)
        check(not classify(result['title']+' '+text), 'ظهر مضمون ديني. أعد الطلب على مسار المكتبة.')
    return result


def voice(base, plan, ask):
    result = ask('A05', """أخرج أداء حكواتي يمني واحد بنبرة دافئة دون موسيقى ودون تقليد شخص حقيقي.
لكل id اختر توجيه الأداء وضبط الكلمات ومدة اللوحة والوقفات بالملّي ثانية.
اتبع الأزمنة المقفلة إن وجدت. في اللوحة الصامتة الوقفة تساوي كامل المدة.
بدون توقيت مقفل استخدم سرعة طبيعية، واترك فرصة لقراءة الدليل.""", base, VOICE)
    rows = ordered(result, [x['id'] for x in base['scenes']])
    for i, x in enumerate(rows):
        line = base['scenes'][i]['line']
        if plan:
            a, b = plan[i]['clock']
            x['duration_ms'] = b-a
            x['pause_ms'] = sum(m['to']-m['from'] for m in plan[i]['moments'] if not m['text'])
        n, pause = x['duration_ms'], x['pause_ms']
        check(100 <= n <= 120000 and 0 <= pause <= n and
              (n==pause if not line else (n-pause)*210 >= len(line.split())*60000),
              'زمن النطق أو الصمت غير قابل للتنفيذ في '+x['id'])
    return result


def shots(base, ids, durations, ask):
    result = ask('A06', """أخرج كل مشهد كفعل قابل للرسم. حدّد موضع الحكواتي وإيماءته ونظرة الشخصية
وما يظل مخفيًا حتى الكشف وتوقيت الحركة cue_ms نسبة إلى بداية اللوحة. طابق كل id مرة وبالترتيب.
لا تغيّر الوقائع أو دلالتها. التزم قيود التصوير واستعمل الرمز والمكان عند الحساسية.""", base, SHOTS)
    for x, ms in zip(ordered(result, ids), durations):
        check(0 <= x['cue_ms'] < ms, 'توقيت الحركة خارج اللوحة.')
    return result


def continuity(base, ids, ask):
    result = ask('A07', """ثبّت هوية الحكواتي والشخصيات والخلفية والأشياء. صف ما يتصل عبر القطع
لكل id بالترتيب، وخصوصًا اليد والكم واتجاه الشيء وخط النظر. palette من 3 إلى 12 لونًا بصيغة #RRGGBB.
لا تضف واقعة من خارج السيناريو.""", base, BIBLE)
    ordered(result, ids)
    check(3 <= len(result['palette']) <= 12 and all(HEX.fullmatch(c) for c in result['palette']),
          'لوحة ألوان غير صالحة.')
    return result


def valid_path(path):
    if not PATH.fullmatch(path) or len(path)>1800:
        return False
    # A deliberately small absolute SVG path language. Markup/URLs never reach the renderer.
    for command, tail in re.findall(r'([MLCQZ])([^MLCQZ]*)', path):
        nums = tail.replace(',', ' ').split()
        if command=='Z':
            if nums:
                return False
            continue
        arity = dict(M=2,L=2,C=6,Q=4)[command]
        if not nums or len(nums)%arity or any(not re.fullmatch(r'-?[0-9]{1,4}(?:[.][0-9]{1,3})?', n)
                                             or abs(float(n))>3000 for n in nums):
            return False
    return True


def art(base, ids, durations, ask, saved, checkpoint):
    rows = list(saved)
    check([x['id'] for x in rows]==ids[:len(rows)], 'اختل ترتيب الرسم المحفوظ.')
    while len(rows) < len(ids):
        i = len(rows)
        batch = ids[i:i+3]
        data = {k:v for k,v in base.items() if k not in ('scenes','locked','shots','voice','bible')}
        data['bible'] = {k:v for k,v in base['bible'].items() if k!='scenes'}
        for field in ('scenes','locked','shots','voice'):
            data[field] = base[field][i:i+3]
        data['continuity'] = base['bible']['scenes'][i:i+3]
        data['previous'] = rows[-1:]
        result = ask('A08', """ارسم كل لوحة من scenes رسما متجهيًا أصليًا طبقيًا بوحدات 960×540.
ارسم العناصر الأساسية والوجوه المبسطة والبيئة واليد والحكواتي حسب التوجيه. استخدم سطوحًا منحنية وتباينًا
وألوان دليل الهوية. احجز أسفل الصورة بعد y=430 للفقاعة. دون حروف أو علامات نصية أو روابط.
لكل لوحة وصف، خلفية #RRGGBB و8 إلى 48 طبقة مرتبة من الخلف للأمام. path مسار SVG فقط بأوامر
M L C Q Z كبيرة مطلقة وأرقام صحيحة مفصولة بمسافات. fill وstroke بصيغة #RRGGBB أو none وعرض 0 إلى 16.
start_ms موضع الظهور داخل اللوحة، end_ms=0 لنهايتها. ثبّت الخلفية من الصفر، وأخّر الدليل إلى لفظه.
راعِ سياسة التصوير الديني. أعد معرفات الدفعة فقط بالترتيب.""", data, ART)
        for x, ms in zip(ordered(result, batch), durations[i:]):
            layers = x['layers']
            check(HEX.fullmatch(x['background']) and 8 <= len(layers) <= 48
                  and any(l['start_ms']==0 and l['end_ms']==0 for l in layers),
                  'الرسم يحتاج خلفية وطبقات كافية متصلة.')
            for layer in layers:
                check(valid_path(layer['path']) and 0 <= layer['width'] <= 16
                      and all(v=='none' or HEX.fullmatch(v) for v in (layer['fill'],layer['stroke']))
                      and (layer['fill']!='none' or layer['stroke']!='none' and layer['width'])
                      and 0 <= layer['start_ms'] < (layer['end_ms'] or ms) <= ms,
                      'مسار رسم أو توقيت طبقة غير صالح في '+x['id'])
        rows.extend(result['scenes'])
        checkpoint(rows)
    return dict(scenes=rows)


def lettering(base, plan, ids, durations, ask):
    result = ask('A09', """أخرج الفقاعات العربية كطبقة مستقلة لكل id بالترتيب. اختر موضعها الأفقي
وحدد emphasis كعبارة من المنطوق حرفيًا أو سلسلة فارغة، ولا تحجب اليد أو الدليل. علل قرارك.""", base, TYPE)
    for i, row in enumerate(ordered(result, ids)):
        line = base['scenes'][i]['line']
        check(row['emphasis'] in line, 'التوكيد لا يطابق المنطوق.')
        held, cues = '', []
        if plan:
            start = plan[i]['clock'][0]
            for m in plan[i]['moments']:
                if m['caption']=='replace':
                    held=m['text']
                elif m['caption']=='append':
                    held+=' '+m['text']
                elif m['caption']=='clear':
                    held=''
                cues.append(dict(start=m['from']-start,end=m['to']-start,text=held,
                                 highlight=m['bold'] or row['emphasis']))
            check(' '.join(m['text'] for m in plan[i]['moments'] if m['text'])==line,
                  'فقد تطابق الكلمات في المخطط الزمني.')
        else:
            cues=[dict(start=0,end=durations[i],text=line,highlight=row['emphasis'])]
        row['cues']=cues
    return result


def edit(base, ids, durations, ask):
    for b in base['locked']:
        b['required_fx_offsets_ms'] = [m['from'] - b['clock'][0] + m['fx_at']
                                        for m in b['moments'] if m['fx_at'] >= 0]
    result = ask('A10', """أخرج جدول المونتاج بترتيب اللوحات مع مواضع المؤثرات الطبيعية الخفيفة
بالملّي ثانية من بدء اللوحة. أدرج كل توقيت في required_fx_offsets_ms حرفيًا. لا موسيقى. اختر cut للمطابقة السريعة وfade للانتقال الهادئ فقط.
أعد تعليل القطع وتوجيه المزج. لا تدّع تسجيل صوت أو إنتاج ملف.""", base, EDIT)
    clock=0
    for i, row in enumerate(ordered(result, ids)):
        ms=durations[i]
        check(all(0<=fx['at_ms']<ms for fx in row['effects']), 'مؤثر خارج اللوحة.')
        row.update(start=clock, end=clock+ms)
        if base['locked']:
            lock=base['locked'][i]
            for m in lock['moments']:
                if m['fx_at']>=0:
                    at=m['from']-lock['clock'][0]+m['fx_at']
                    check(any(f['at_ms']==at for f in row['effects']), 'أغفل المونتاج مؤثرًا مقفل التوقيت.')
        clock+=ms
    result.update(duration_ms=clock, audio='awaiting_recording', release=False)
    return result


def production(agent, ctx, state, outputs, ask, saved, checkpoint):
    if agent=='A04':
        return writer(ctx, state, outputs, ask)
    plan=[dict(b) for b in locked(state)]
    base=dict(ctx, scenes=outputs['A04']['scenes'], locked=plan)
    ids=[s['id'] for s in base['scenes']]
    if agent=='A05':
        return voice(base, plan, ask)
    base['voice']=outputs['A05']['scenes']
    durations=[row['duration_ms'] for row in base['voice']]
    if agent=='A06':
        return shots(base, ids, durations, ask)
    base['shots']=outputs['A06']['scenes']
    if agent=='A07':
        return continuity(base, ids, ask)
    base['bible']=outputs['A07']
    if agent=='A08':
        return art(base, ids, durations, ask, saved, checkpoint)
    base['drawings']=[dict(id=x['id'], description=x['description'],
                            layers=[(l['subject'],l['start_ms'],l['end_ms']) for l in x['layers']])
                      for x in outputs['A08']['scenes']]
    if agent=='A09':
        return lettering(base, plan, ids, durations, ask)
    base['captions']=outputs['A09']['scenes']
    if agent=='A10':
        return edit(base, ids, durations, ask)
    check(agent=='A11')
    base.update(edit=outputs['A10'], facts=outputs.get('A03',{}).get('supported',[]))
    result=ask('A11', """راجع استقلالًا المسودة النصية ومخطط العرض والتوقيت ووصف الطبقات بلا افتراض
أنك شاهدت الرسوم أو سمعت تسجيلًا. لكل id بالترتيب اختبر الدلالة والاستمرارية والهوية وتوقيت الكشف
ومطابقة الفقاعة وعدم اختلاق الرواية. سجّل ملاحظة محددة وقرار keep أو revise وإصلاحًا عند الحاجة.
اختر review للإحالة إلى المالك فقط إذا لم تبق مشكلة. لا تمنح اعتمادًا أو إذنًا بالنشر.""", base, CRITIC)
    edits=[r for r in ordered(result, ids) if r['decision']=='revise']
    check(all(r['fix'] for r in edits) and bool(edits)==(result['verdict']=='revise'),
          'حكم الناقد لا يتطابق مع إصلاحاته.')
    result.update(render_seen=False, audio_heard=False, approved=False)
    return result
