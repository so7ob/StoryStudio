"""A02 discovers on the website. A03 always opens the selected hit afresh."""
from types import SimpleNamespace
from ziydia_live import __main__ as live
from ziydia_live.core import fingerprint, normalized, link, BOOK, AUTHOR, records
from ..validation import expect
from ..astra import TEXT, OPTIONAL_TEXT, obj, enum, check, Blocked
from .model import array

LOOKUP = obj(dict(terms=array(TEXT), scope=enum(['tafsir', 'all']), rationale=TEXT))
SOURCE = obj(dict(
    verdict=enum(['candidate', 'hold']), title=OPTIONAL_TEXT, author=OPTIONAL_TEXT, edition=OPTIONAL_TEXT,
    affiliation=OPTIONAL_TEXT, attribution=OPTIONAL_TEXT, exclusions=array(TEXT),
    facts=array(obj(dict(claim=TEXT, kind=enum(['quran','tafsir','hadith','history','comment']),
                         speaker=TEXT, locator=TEXT, assessment=OPTIONAL_TEXT, meaning=TEXT)))))
REVIEW = obj(dict(
    author=OPTIONAL_TEXT, edition=OPTIONAL_TEXT, basis=TEXT, source=enum(['zaydi_verified','uncertain','reject']),
    context=TEXT, decisions=array(obj(dict(ref=TEXT, decision=enum(['accept','reject','uncertain']),
                                         reason=TEXT))), verdict=enum(['sufficient','hold'])))

REASON = {
    'RATE_LIMITED': 'تقييد HTTP 429. احترم مهلة المكتبة قبل الاستئناف.',
    'COOLDOWN': 'مهلة الانتظار المشتركة ما زالت سارية.',
    'DRIVER_ERROR': 'تعذّر فتح متصفح البحث. افحص Firefox وgeckodriver وSelenium.',
    'EMPTY': 'أفادت المكتبة صراحةً بخلو النتائج. جرّب عبارة أخرى.',
    'NO_SUCH_RANK': 'رتبة النتيجة خارج النتائج الظاهرة.',
}


def opened(event, status):
    code = event['status']
    if code != status:
        raise Blocked(REASON.get(code, 'تعذّر استكمال البحث الحي.') + ' ' + code
                      + ' ' + str(event.get('not_before', '')))


def fetch(folder, case, hit, role, near, reader):
    captured = []
    row = reader(SimpleNamespace(case=case, search_id=hit['id'], role=role, near=near or None,
                                 retry=False), base=folder, capture=captured.append)
    opened(row, 'OPENED')
    check(len(captured) == 1 and captured[0] and row['role'] == role
          and row['search_id'] == hit['id'] and row['case'] == case
          and row.get('location', {}).get('url') == hit['selected'][0]
          and link(row['book_url'], BOOK) and link(row['author_url'], AUTHOR)
          and row.get('last_step') == 'author_open', 'قراءة الموقع غير مكتملة.')
    raw = captured[0]
    check(all(raw.get(x) for x in ('passage','card','author','bio'))
          and (not near or raw.get('neighbor')), 'تعذّر التحقق من السياق أو البطاقة.')
    check(sum(len(x) for x in raw.values()) <= 90000,
          'تتجاوز مادة الصفحة والبطاقة حد القراءة الكاملة. اختر موضعًا آخر.')
    proof = {k: row[k] for k in ('id','role','ended','location','book_url','author_url','search_id')}
    proof.update(name=raw['author'], neighbor=row.get('neighbor'),
                 passage_hash=fingerprint([raw['passage'], raw.get('neighbor')]))
    return proof, raw


def discover(ctx, ask, note, folder, case, opts, search=live.search, reader=live.read):
    term = opts['term']
    if term:
        terms, scope = [term], opts['scope']
    else:
        q = ask('A02', 'حدّد من الموضوع وحده 1 إلى 3 عبارات قصيرة للبحث في نصوص الكتب. '
                'اختر tafsir للقصص القرآنية وall لبقية الموضوعات. لا تقترح روابط أو وقائع.',
                ctx, LOOKUP)
        terms, scope = q['terms'], q['scope']
    check(1 <= len(terms) <= 3 and all(0 < len(x.strip()) <= 120 for x in terms),
          'يلزم من عبارة إلى ثلاث عبارات قصيرة.')
    for term in dict.fromkeys(terms):
        note('بحث في نصوص الكتب عن «'+term+'»')
        hit = search(SimpleNamespace(topic=ctx['topic'], case=case, term=term, rank=opts['rank'],
                     category='التفسير وعلوم القرآن' if scope == 'tafsir' else '',
                     book=None, retry=False), base=folder)
        if hit['status'] != 'EMPTY':
            break
    opened(hit, 'RESULTS')
    check(hit['case'] == case and hit.get('results_visible') and hit.get('submitted')
          and hit.get('site_open') and hit.get('scope') == 'نصوص الكتب'
          and hit['selected'] and link(hit['selected'][0]) == hit['selected'][0],
          'لم تثبت نتيجة من البحث المباشر في المكتبة.')
    note('فتح المتن والبطاقة وترجمة المؤلف من نتيجة البحث.')
    proof, raw = fetch(folder, case, hit, 'source_reader', opts['near'], reader)
    result = ask('A02', 'اقرأ المادة الحية. تحقّق من المؤلف ونسبة الكتاب وزيديته والطبعة. '
                 'استخرج فقط ما تثبته الصفحة من وقائع مستقلة. حدد المتكلم وموضع كل واقعة. '
                 'للقرآن اذكر السورة والآيات وافصل التفسير، وللحديث بيّن الدرجة وصاحب الحكم '
                 'أو عدم العثور عليه. عند غياب الأصل أو غموض النسبة اختر hold وبيّن الاستبعادات.',
                 dict(ctx, evidence=raw, location=proof['location']), SOURCE)
    if result['verdict'] == 'candidate':
        for field in ('title', 'author', 'edition', 'affiliation', 'attribution'):
            expect(result[field], field, 'evidence', 'non-empty string', result[field],
                   'يلزم توثيق بيانات المرشح ونسبته.')
    else:
        expect(result['exclusions'], 'exclusions', 'evidence', 'non-empty array',
               result['exclusions'], 'بيّن سبب تعليق المصدر.')
    check(normalized(result['author']) == normalized(proof['name']) or result['verdict']=='hold',
          'اسم المؤلف غير مطابق لبطاقة المكتبة.')
    check(len(result['facts']) <= 40, 'قسّم الوقائع إلى موضوع أدق.')
    for n, fact in enumerate(result['facts'], 1):
        if fact['kind'] == 'hadith':
            expect(fact['assessment'], f'facts[{n-1}].assessment', 'evidence', 'non-empty string',
                   fact['assessment'], 'عيّن صاحب الحكم على الحديث أو بيّن عدم العثور عليه.')
        fact['ref'] = f'F{n:03}'
    return dict(case=case, search=hit, reading=proof, proposed=result, near=opts['near'])


def audit(ctx, source, ask, note, folder, reader=live.read):
    hit, old, case = source['search'], source['reading'], source['case']
    check(hit in records(folder/case/'search.jsonl'), 'لم أجد سجل البحث المطابق.')
    note('إعادة فتح النتيجة نفسها في جلسة متصفح مستقلة.')
    proof, raw = fetch(folder, case, hit, 'evidence_reviewer', source['near'], reader)
    check(old['id'] != proof['id'] and old['role'] == 'source_reader'
          and all(proof[x] == old[x] for x in
                  ('name','location','book_url','author_url','passage_hash','neighbor')),
          'اختلف متن الصفحة أو هويتها بين القراءتين. أعِد البحث.')
    facts = source['proposed']['facts']
    assessment = ask('A03', 'دقّق مستقلا بالمتن والبطاقة والترجمة أمامك. حدد المؤلف والطبعة '
                     'وزيديته وصحة النسبة والسياق بنفسك. لا تفترض صحة المقترحات. أصدر قرارًا مسببًا '
                     'لكل ref وحده. ارفض ما لا يسنده النص أو تعارض أو اختلط بقول منقول. '
                     'لا تختر sufficient إن غاب أصل الحكاية أو احتجت سياقًا آخر.',
                     dict(ctx, evidence=raw, location=proof['location'], candidates=facts), REVIEW)
    if assessment['source']=='zaydi_verified' or assessment['verdict']=='sufficient':
        for field in ('author','edition'):
            expect(assessment[field], field, 'evidence', 'non-empty string', assessment[field],
                   'يلزم اسم المؤلف والطبعة لقبول الدليل.')
    decisions = assessment['decisions']
    check(sorted(x['ref'] for x in decisions) == sorted(x['ref'] for x in facts),
          'يجب تدقيق كل واقعة مرة واحدة.')
    valid = (assessment['source']=='zaydi_verified' and assessment['verdict']=='sufficient'
             and normalized(assessment['author']) == normalized(proof['name'])
             and normalized(assessment['edition']) == normalized(source['proposed']['edition']))
    approved = {x['ref'] for x in decisions if valid and x['decision']=='accept'}
    return dict(reading=proof, review=assessment,
                supported=[f for f in facts if f['ref'] in approved])
