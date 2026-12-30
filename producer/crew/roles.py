"""Contracts for the writer, voice direction, boards, art, text, edit and review."""
from ..astra import TEXT, OPTIONAL_TEXT, obj, enum, check, validate_answer
from ..validation import AnswerError, expect
from .contracts import valid_path, validate
from .model import array
from .recovery import limit

INT = {'type':'integer'}
SCRIPT = obj(dict(title=TEXT, arc=TEXT, scenes=array(obj(dict(
    id=TEXT, line=OPTIONAL_TEXT, beat=TEXT, refs=array(TEXT))))))
VOICE = obj(dict(persona=TEXT, scenes=array(obj(dict(
    id=TEXT, delivery=TEXT, duration_ms=INT, pause_ms=INT, pronunciation=OPTIONAL_TEXT)))))
SHOTS = obj(dict(scenes=array(obj(dict(
    id=TEXT, image=TEXT, action=TEXT, gaze=OPTIONAL_TEXT, hide=OPTIONAL_TEXT,
    host=enum(['يمين','يسار','غائب','صوت فقط','وسط']), gesture=OPTIONAL_TEXT, cue_ms=INT)))))
BIBLE = obj(dict(style=TEXT, palette=array(TEXT), characters=array(TEXT),
                 props=array(TEXT), scenes=array(obj(dict(id=TEXT, continuity=TEXT)))))
LAYER = obj(dict(subject=TEXT, path=TEXT, fill=TEXT, stroke=TEXT, width=INT,
                 start_ms=INT, end_ms=INT))
ART = obj(dict(scenes=array(obj(dict(id=TEXT, description=TEXT, background=TEXT,
    layers=dict(array(LAYER), minItems=8, maxItems=48))))))
PATH_CHANGE = obj(dict(id=TEXT, layer=INT, path=TEXT, reason=TEXT))
TYPE = obj(dict(scenes=array(obj(dict(id=TEXT, position=enum(['يمين','وسط','يسار']),
                    emphasis=OPTIONAL_TEXT, reason=TEXT)))))
EDIT = obj(dict(mix=TEXT, scenes=array(obj(dict(
    id=TEXT, transition=enum(['cut','fade']), reason=TEXT,
    effects=array(obj(dict(sound=TEXT, at_ms=INT))))))))
CRITIC = obj(dict(verdict=enum(['review','revise']), report=TEXT, scenes=array(obj(dict(
    id=TEXT, observation=TEXT, decision=enum(['keep','revise']), fix=OPTIONAL_TEXT)))))
LOCK_FIELDS = ('id','text','clock','action','hide','effect','gesture','delivery','meaning',
               'host','position','gaze','cast','state','prop','cut','size','angle','focus',
               'location','face','body','light','composition','link')


def brief(state):
    b, info = state['brief'], state['info']
    return dict(topic=b['topic'], route=info['route'], language=info['language'],
                audience=info['audience'], goal=b['goal'], style=b['presentation'],
                requested_panels=b['panels'], seconds=b['seconds'])


def locked(state):
    d = state['info'].get('director', {})
    if state['info']['route'] != 'fiction':
        return []
    cast = {x['id']: x for x in d.get('cast', [])}
    result = []
    for board in d.get('boards', []):
        row = {k: board[k] for k in LOCK_FIELDS if k in board}
        actor = cast.get(row['id'], {})
        side = row.get('position', actor.get('side', ''))
        check(side == actor.get('side', side) and bool(side) == actor.get('shown', bool(side)),
              'تعارض موضع الحكواتي بين بطاقة الخطة وسجل الأداء.')
        # V7 cast.eye copies the scene's gaze, which can belong to another character.
        eye = actor.get('eye', '')
        row.update(position=side, shown=bool(side), host_eye=eye if side and eye!=row.get('gaze') else '',
                   moments=d['moments'][board['id']])
        result.append(row)
    return result


def deliver(ask, agent, prompt, data, schema):
    return validate(agent, data, schema, ask(agent, prompt, data, schema))


def writer(ctx, state, previous, ask):
    boards = locked(state)
    facts = previous.get('A03', {}).get('supported', [])
    religious = ctx['route']=='ziydia'
    check(not religious or facts, 'لا كتابة بلا وقائع دقّقها A03.')
    payload = dict(ctx, locked=boards, facts=facts)
    if not religious:
        payload['idea'] = state['brief']['idea']
    result = deliver(ask, 'A04', """اكتب معالجة وسيناريو حكواتي واحد من افتتاح إلى خاتمة بلا موسيقى.
إذا وجدت locked، انسخ id وtext إلى line حرفيًا، بما فيه الصمت، واكتب beat لدور كل لوحة في الحبكة.
إذا كانت فارغة فأنشئ لوحات قصيرة بمعرّفات B001 ثم B002 وهكذا وعبارات سهلة الأداء.
في الخيال refs فارغة. في مسار المكتبة اعتمد facts وحدها، وكل لوحة مرتبطة بمعرفات ref التي تسندها،
دون نقل آية أو حديث حرفيًا أو اختراع حوار أو تفصيل أو تزيين غير موثق.""", payload, SCRIPT)
    return result


def voice(base, plan, ask):
    result = deliver(ask, 'A05', """أخرج أداء حكواتي يمني واحد بنبرة دافئة دون موسيقى ودون تقليد شخص حقيقي.
لكل id اختر توجيه الأداء وضبط الكلمات ومدة اللوحة والوقفات بالملّي ثانية.
اتبع الأزمنة المقفلة إن وجدت. في اللوحة الصامتة الوقفة تساوي كامل المدة ويجوز ترك pronunciation فارغًا. احسب pause_ms بجمع لحظات الصمت.
بدون توقيت مقفل استخدم سرعة طبيعية، واترك فرصة لقراءة الدليل.""", base, VOICE)
    return result


def shots(base, ids, durations, ask):
    result = deliver(ask, 'A06', """أخرج كل مشهد كفعل قابل للرسم. حدّد موضع الحكواتي وإيماءته ونظرة الشخصية
وما يظل مخفيًا حتى الكشف وتوقيت الحركة cue_ms نسبة إلى بداية اللوحة. طابق كل id مرة وبالترتيب.
في locked اتبع position حرفيًا عند shown=true مع gesture فعلية. إن غاب بصريًا فاكتب host غائب
أو صوت فقط عند النطق، وgesture سلسلة فارغة حصرًا. لا تحوّل صمت اللوحة إلى غياب إن كان ظاهرًا.
اترك gaze فارغة إن لم تظهر عين ولم يُقفل خط نظر، وhide فارغة إن لم يوجد قيد. لا تضع شرطة أو نصًا بديلًا.
انسب كل نظرة لصاحبها. gaze للمشهد، وhost_eye لنظرة خاصة بالحكواتي إن وُجدت.
صف في action ما يُرى حتى في السكون، واضبط cue_ms داخل المدة، وصفر عند السكون.
لا تغيّر الوقائع أو دلالتها. التزم قيود التصوير واستعمل الرمز والمكان عند الحساسية.""", base, SHOTS)
    return result


def continuity(base, ids, ask):
    result = deliver(ask, 'A07', """ثبّت هوية الحكواتي والشخصيات والخلفية والأشياء. صف ما يتصل عبر القطع
لكل id بالترتيب، وخصوصًا اليد والكم واتجاه الشيء وخط النظر. palette من 3 إلى 12 لونًا مختلفًا تشمل كل الخلفيات والحدود والتفاصيل بصيغة #RRGGBB.
لا تضف واقعة من خارج السيناريو.""", base, BIBLE)
    return result


def retouch(briefing, plan, done, drawing, change, ask):
    """A visual review can point to an occluded compound path. Only Astra redraws it."""
    key, number = change['id'], change['layer']
    i = next(i for i, x in enumerate(done['A04']['scenes']) if x['id'] == key)
    data = dict(briefing, change=change, drawing=drawing,
                shot=done['A06']['scenes'][i], script=done['A04']['scenes'][i],
                reference=done['A07']['scenes'][i], palette=done['A07']['palette'],
                duration_ms=done['A05']['scenes'][i]['duration_ms'],
                locked=plan[i] if plan else None, facts=done.get('A03',{}).get('supported',[]))
    result = ask('A08', """صحّح عيب الرسم الموصوف في change.note داخل مسار واحد فقط من الرسم المرفق.
ترقيم الطبقات يبدأ من 1. أعد id وlayer نفسيهما وpath كاملًا لهذه الطبقة وسبب التصحيح.
حافظ على باقي التفاصيل والهوية والألوان والتوقيت والحدود. نظام التعبئة nonzero. لا تُسقط أي جزء آخر.
مسار SVG مطلق بأوامر M L C Q Z فقط، أرقام مفصولة بمسافات وبحد أقصى 1800 حرف.""", data, PATH_CHANGE)
    try:
        validate_answer(PATH_CHANGE, result)
        expect(result['id'] == key, 'id', 'identity', 'string '+key, result['id'],
               'تغيّر معرّف الرسم المطلوب.')
        expect(result['layer'] == number, 'layer', 'identity', f'integer {number}', result['layer'],
               'تغيّر رقم الطبقة المطلوبة.')
        old = drawing['layers'][number-1]
        expect(valid_path(result['path']) and result['path'] != old['path'], 'path', 'layer',
               'new SVG path', result['path'], 'لم يُعد الرسام مسارًا جديدًا صالحًا.')
    except AnswerError as exc:
        raise exc.locate(drawing)
    return result


def art(base, ids, durations, ask, saved, checkpoint):
    rows = list(saved)
    check([x['id'] for x in rows]==ids[:len(rows)], 'اختل ترتيب الرسم المحفوظ.')
    size = limit('STORYSTUDIO_ART_BATCH', 3, 1, 3)
    while len(rows) < len(ids):
        i = len(rows)
        data = {k:v for k,v in base.items() if k not in ('scenes','locked','shots','voice','bible')}
        data['bible'] = {k:v for k,v in base['bible'].items() if k!='scenes'}
        for field in ('scenes','locked','shots','voice'):
            data[field] = base[field][i:i+size]
        data['continuity'] = base['bible']['scenes'][i:i+size]
        data['previous'] = rows[-1:]
        data['opening'] = rows[:1] if i > 1 else []
        result = deliver(ask, 'A08', """ارسم كل لوحة من scenes رسما متجهيًا أصليًا طبقيًا بوحدات 960×540.
ارسم العناصر الأساسية والوجوه المبسطة والبيئة واليد والحكواتي حسب التوجيه. استخدم سطوحًا منحنية وتباينًا
واستخدم حصراً أكواد palette بما فيها الخلفية والحدود. طابق هندسة العناصر المتكررة في opening وprevious
والكم والملامح والجهة والحجم. أظهر الأفعال بتتابع طبقات بديلة بتوقيت اللحظات ولا تكتفِ بالوصف.
نفّذ النظرات والإيماءات بفصل الحدقة والحاجب والأصابع المتغيرة عند الحاجة. استفد من المسارات المركبة للتفاصيل. احجز أسفل الصورة بعد y=430 للفقاعة. دون حروف أو علامات نصية أو روابط.
لكل لوحة وصف، خلفية #RRGGBB و8 إلى 48 طبقة مرتبة من الخلف للأمام.
استهدف نحو ٣٦ طبقة لتترك مجالًا للحركة، واجمع المسارات ذات اللون والحد والتوقيت الواحد في طبقة مركبة.
لا بد من طبقة مستمرة واحدة على الأقل start_ms=0 وend_ms=0. حدّد وصف subject موجزًا. path مسار SVG فقط بأوامر
M L C Q Z كبيرة مطلقة وأرقام صحيحة مفصولة بمسافات. لا يتجاوز المسار 1800 حرفًا. fill وstroke بصيغة #RRGGBB أو none وعرض 0 إلى 16.
start_ms موضع الظهور داخل اللوحة، end_ms=0 لنهايتها. ثبّت الخلفية من الصفر، وأخّر الدليل إلى لفظه.
راعِ سياسة التصوير الديني. أعد معرفات الدفعة فقط بالترتيب.""", data, ART)
        rows.extend(result['scenes'])
        checkpoint(rows)
    return dict(scenes=rows)


def lettering(base, plan, ids, durations, ask):
    result = deliver(ask, 'A09', """أخرج الفقاعات العربية كطبقة مستقلة لكل id بالترتيب. اختر موضعها الأفقي
وحدد emphasis كعبارة من المنطوق حرفيًا أو سلسلة فارغة، ولا تحجب اليد أو الدليل. علل قرارك.""", base, TYPE)
    for i, row in enumerate(result['scenes']):
        line = base['scenes'][i]['line']
        check(row['emphasis'] in line, 'التوكيد لا يطابق المنطوق.')
        held, split, cues = '', '', []
        if plan:
            start = plan[i]['clock'][0]
            for m in plan[i]['moments']:
                if m['caption']=='replace':
                    held, split = m['text'], ''
                elif m['caption']=='append':
                    held+=' '+m['text']
                elif m['caption']=='clear':
                    held, split = '', ''
                split = m.get('break_before') or split
                mark = m['bold'] or row['emphasis']
                cues.append(dict(start=m['from']-start,end=m['to']-start,text=held,
                                 highlight=mark if mark in held else '', break_before=split))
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
    result = deliver(ask, 'A10', """أخرج جدول المونتاج بترتيب اللوحات مع مواضع المؤثرات الطبيعية الخفيفة
بالملّي ثانية من بدء اللوحة. التزم بقائمة required_fx_offsets_ms حرفيًا دون زيادة أو نقص. عند خلوها effects فارغة. لا موسيقى. اختر cut للمطابقة السريعة وfade للانتقال الهادئ فقط.
أعد تعليل القطع وتوجيه المزج. لا تدّع تسجيل صوت أو إنتاج ملف.""", base, EDIT)
    clock=0
    for i, row in enumerate(result['scenes']):
        ms=durations[i]
        row.update(start=clock, end=clock+ms)
        clock+=ms
    result.update(duration_ms=clock, audio='awaiting_recording', release=False)
    return result


def production(agent, ctx, state, outputs, ask, saved, checkpoint):
    if agent=='A04':
        return writer(ctx, state, outputs, ask)
    plan=[dict(b) for b in locked(state)]
    base=dict(ctx, scenes=outputs['A04']['scenes'], locked=plan)
    if plan:
        base['identity'] = state['info']['director'].get('bible', {}).get('identity', {})
    base['facts'] = outputs.get('A03', {}).get('supported', [])
    ids=[s['id'] for s in base['scenes']]
    if agent=='A05':
        return voice(base, plan, ask)
    base['voice']=outputs['A05']['scenes']
    base['persona'] = outputs['A05']['persona']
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
                            background=x['background'], layers=[(l['subject'],l['start_ms'],l['end_ms'],l['fill']) for l in x['layers']])
                      for x in outputs['A08']['scenes']]
    if agent=='A09':
        return lettering(base, plan, ids, durations, ask)
    base['captions']=outputs['A09']['scenes']
    if agent=='A10':
        return edit(base, ids, durations, ask)
    check(agent=='A11')
    base.update(edit=outputs['A10'], facts=outputs.get('A03',{}).get('supported',[]))
    result=deliver(ask, 'A11', """راجع استقلالًا المسودة النصية ومخطط العرض والتوقيت ووصف الطبقات بلا افتراض
أنك شاهدت الرسوم أو سمعت تسجيلًا. لكل id بالترتيب اختبر الدلالة والاستمرارية والهوية وتوقيت الكشف
ومطابقة الفقاعة وعدم اختلاق الرواية. سجّل ملاحظة محددة وقرار keep أو revise وإصلاحًا عند طلب revise فقط، وfix فارغة مع keep.
gaze نظرة شخصيات المشهد، وhost_eye توجيه خاص بالحكواتي إن وجد. قد تشمل الطبقة المركبة أكثر من عنصر.
يخصّص reveal في المونتاج توقيت ظهور أجزاء من طبقة، وتبقى سائر أجزائها في توقيتها الأصلي.
اختر review للإحالة إلى المالك فقط إذا لم تبق مشكلة. لا تمنح اعتمادًا أو إذنًا بالنشر.""", base, CRITIC)
    result.update(render_seen=False, audio_heard=False, approved=False)
    return result
