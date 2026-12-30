"""A10 can delay a group of existing subpaths without changing A08 geometry."""
from copy import deepcopy
from ..astra import TEXT, obj, validate_answer
from ..manager import Conflict
from ..validation import AnswerError, expect
from .contracts import valid_path
from .model import array

INT = dict(type='integer')
REVEAL = obj(dict(id=TEXT, reason=TEXT, cues=array(obj(dict(
    layer=INT, first=INT, count=INT, start_ms=INT, subject=TEXT)))))


def parts(layer):
    return ['M'+s.rstrip() for s in layer['path'].split('M')[1:]]


def select(outputs, key, numbers, note):
    art = next((x for x in outputs['A08']['scenes'] if x['id']==key), None)
    if (not art or not note.strip() or not isinstance(numbers, list) or not numbers
            or any(type(n)!=int or not 1<=n<=len(art['layers']) or
                   len(parts(art['layers'][n-1]))<2 for n in numbers)
            or sorted(set(numbers)) != numbers):
        raise Conflict('اختر مشهدًا وطبقات مركّبة مرتبة بلا تكرار وصِف ما يتأخر ظهوره.')
    return dict(id=key, layers=numbers, prior=outputs['A10'])


def apply(art, duration, change, numbers):
    """Project an earlier state using only whole, already validated M subpaths."""
    result = deepcopy(art)
    try:
        validate_answer(REVEAL, change)
        expect(change['id']==art['id'], 'id', 'identity', 'string '+art['id'], change['id'],
               'اختلف معرّف لوحة الكشف.')
        cues = change['cues']
        expect([x['layer'] for x in cues]==numbers, 'cues', 'identity', 'ordered selected layers',
               cues, 'اختلف عدد طبقات التصحيح أو ترتيبها.')
        for i, cue in enumerate(cues):
            layer = result['layers'][cue['layer']-1]
            paths = parts(layer)
            a, n, at = cue['first']-1, cue['count'], cue['start_ms']
            expect(0<=a<len(paths) and 0<n<len(paths) and a+n<=len(paths),
                   f'cues[{i}].first', 'range', 'strict subset of subpaths', cue['first'],
                   'حدّد مجموعة متصلة من الأجزاء وأبقِ الباقي ظاهرًا.')
            expect(layer['start_ms']<at<(layer['end_ms'] or duration),
                   f'cues[{i}].start_ms', 'range', 'within layer', at, 'الكشف خارج زمن الطبقة.')
            early = ' '.join(paths[:a]+paths[a+n:])
            expect(valid_path(early) and valid_path(' '.join(paths[a:a+n])),
                   f'cues[{i}].count', 'layer', 'two drawable paths', n, 'تجزئة المسار غير قابلة للرسم.')
            layer.update(initial_path=early, reveal_ms=at)
    except AnswerError as exc:
        raise exc.locate(art)
    return result


def adjust(done, pending, locked, request, ask):
    key, numbers = pending['id'], pending['layers']
    i = next(j for j,x in enumerate(done['A08']['scenes']) if x['id']==key)
    art = done['A08']['scenes'][i]
    edit = deepcopy(pending['prior'])
    scene = edit['scenes'][i]
    layers = []
    for n in numbers:
        layer = art['layers'][n-1]
        layers.append(dict(layer=n, subject=layer['subject'], start_ms=layer['start_ms'],
                           end_ms=layer['end_ms'], subpaths=parts(layer)))
    data = dict(id=key, layers=layers, revision_request=request, edit=scene,
                locked=locked[i] if locked else None, description=art['description'],
                script=done['A04']['scenes'][i], direction=done['A06']['scenes'][i],
                lettering=done['A09']['scenes'][i])
    change = ask('A10', """عدّل توقيت كشف تفصيل داخل طبقات مركّبة فقط، بقرار واحد لكل layer بالترتيب.
في كل طبقة اختر مجموعة متجاورة من subpaths تبدأ عند first بترقيم يبدأ من 1 وعددها count.
تظل الأجزاء الأخرى مرئية في موعدها. تظهر المجموعة المؤخرة في start_ms من بداية اللوحة،
بعد بدء الطبقة وقبل نهايتها. عيّن التفصيل المؤخر في subject. علّل المونتاج النهائي في reason
ودقّق زمن الفعل بالنسبة إلى المؤثر. حافظ على المنطوق والأزمنة والأدلة. لا تدّع مشاهدة أو سماعًا.""",
                 data, REVEAL)
    apply(art, scene['end']-scene['start'], change, numbers)
    scene['reveal'] = change
    return edit
