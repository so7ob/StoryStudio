"""Checks shared by full replies, individual repairs and resumed batches."""
import re
from ..astra import check, obj, validate_answer
from ..validation import AnswerError, MISSING, expect
from ..controls import classify
from ..astra_render import GENERAL_CAUTION

HEX = re.compile(r'#[0-9a-fA-F]{6}')
OFF = ('غائب', 'صوت فقط')
SIDES = ('يمين', 'يسار', 'وسط')


def valid_path(path):
    """Absolute SVG subset. Reject malformed separators and move-only paths."""
    if not re.fullmatch(r'M[MLCQZ0-9,. -]{1,1799}', path):
        return False
    if re.search(r'[^0-9 ] *,|, *[^0-9 -]|, *$|, *,', path):
        return False
    drawn = False
    for command, tail in re.findall(r'([MLCQZ])([^MLCQZ]*)', path):
        nums = tail.replace(',', ' ').split()
        if command == 'Z':
            if nums or ',' in tail:
                return False
            continue
        arity = dict(M=2, L=2, C=6, Q=4)[command]
        if not nums or len(nums) % arity or any(
                not re.fullmatch(r'-?[0-9]{1,4}(?:[.][0-9]{1,3})?', n) or abs(float(n)) > 3000
                for n in nums):
            return False
        drawn |= command != 'M' or len(nums) > 2
    return drawn


def envelope(agent, data, schema, reply):
    """Establish one unambiguous slot per id before attempting any repair."""
    if not isinstance(reply, dict) or not isinstance(reply.get('scenes'), list):
        validate_answer(schema, reply)
    head = {k: v for k, v in reply.items() if k != 'scenes'}
    validate_answer(obj({k: v for k, v in schema['properties'].items() if k != 'scenes'}), head)
    rows = reply['scenes']
    source = data['locked'] if agent == 'A04' else data['scenes']
    ids = [x['id'] for x in source] or [f'B{j+1:03}' for j in range(len(rows))]
    expect(0 < len(rows) == len(ids) <= 240, 'scenes', 'count', 'ordered array 1..240',
           rows, 'عدد اللوحات لا يطابق التكليف أو حدّ المشروع.')
    for i, (row, key) in enumerate(zip(rows, ids)):
        if not isinstance(row, dict) or row.get('id') != key:
            raise AnswerError(f'scenes[{i}].id', 'identity', f'string {key}',
                              row.get('id', MISSING) if isinstance(row, dict) else row,
                              'معرّف مفقود أو ترتيب مختلف. راجع سلامة الدفعة.').locate(dict(id=key))
    if agent == 'A07':
        palette = head['palette']
        expect(3 <= len(palette) <= 12 and all(HEX.fullmatch(c) for c in palette)
               and len(set(c.lower() for c in palette)) == len(palette),
               'palette', 'palette', '3..12 unique #RRGGBB', palette, 'ألوان مكررة أو غير صالحة.')
        expect(head['characters'] or not any(x['host'] in SIDES for x in data['shots']),
               'characters', 'identity', 'non-empty array', head['characters'],
               'الحكواتي المرئي يحتاج إلى مرجع للشخصية.')
    return head, ids


def scene(agent, data, item, row, i):
    root = f'scenes[{i}]'
    try:
        validate_answer(item, row, root)
        _scene(agent, data, row, i, root)
    except AnswerError as exc:
        raise exc.locate(row)


def _scene(agent, data, row, i, root):
    def require(field, ok, expected, reason, code='condition'):
        expect(ok, root+'.'+field, code, expected, row[field], reason)

    lock = data['locked'][i] if data.get('locked') else None
    if agent == 'A04':
        line = row['line']
        require('line', not lock or line == lock['text'], 'locked string', 'غيّر الكاتب المنطوق أو الصمت المقفل.')
        require('line', not line or re.search('[ء-ي]', line), 'Arabic string', 'يجب أن يكون السرد عربيًا.')
        refs = {f['ref'] for f in data['facts']}
        require('refs', set(row['refs']) <= refs and (data['route'] != 'ziydia' or row['refs']),
                'verified refs', 'إحالة ناقصة أو غير موثقة.')
        return
    line = data['scenes'][i]['line']
    if agent == 'A05':
        n, pause = row['duration_ms'], row['pause_ms']
        if lock:
            a, b = lock['clock']
            silent = sum(m['to']-m['from'] for m in lock['moments'] if not m['text'])
            require('duration_ms', n == b-a, f'integer {b-a}', 'مدة اللوحة تخالف التوقيت المقفل.')
            require('pause_ms', pause == silent, f'integer {silent}', 'مدة الوقفات تخالف التوقيت المقفل.')
        require('duration_ms', 100 <= n <= 120000, 'integer 100..120000', 'مدة غير صالحة.')
        require('pause_ms', 0 <= pause <= n and
                (n == pause if not line else (n-pause)*210 >= len(line.split())*60000),
                'integer ms', 'زمن النطق أو الصمت غير قابل للتنفيذ.')
        require('pronunciation', not line or row['pronunciation'], 'non-empty string', 'المنطوق يحتاج ضبط النطق.')
        return
    ms = data['voice'][i]['duration_ms']
    if agent == 'A06':
        host = row['host']
        visible = host in SIDES
        for field in ('image', 'action', 'hide', 'gesture', 'gaze'):
            require(field, row[field].strip() not in ('-', '–', '—', '...', '…'),
                    'descriptive string or permitted absence',
                    'علامة الترقيم وحدها لا تصف اللقطة. اترك الحقل فارغًا إن جاز غيابه.', 'placeholder')
        if lock:
            side = lock['position']
            require('host', host == side if side else not visible,
                    side or 'غائب | صوت فقط', 'موضع الحكواتي يخالف البطاقة المقفلة.')
            require('hide', lock['hide'] in ('', '-', GENERAL_CAUTION) or row['hide'], 'non-empty string',
                    'لا تسقط قيد الإخفاء الوارد في الخطة.')
        require('host', host != 'صوت فقط' or line, 'غائب', 'الصمت لا يتضمن صوتًا للحكواتي.')
        require('gesture', bool(row['gesture']) == visible,
                'non-empty string' if visible else 'empty string',
                'تلزم إيماءة ظاهرة للحكواتي.' if visible else 'الإيماءة البصرية فارغة عند غياب الحكواتي.')
        require('gaze', row['gaze'] or not visible and (not lock or lock['gaze'] in ('', '-')),
                'non-empty string', 'يلزم بيان خط النظر الظاهر أو المقفل.')
        require('cue_ms', 0 <= row['cue_ms'] < ms, f'integer 0..{ms-1}', 'توقيت الحركة خارج اللوحة.', 'range')
    elif agent == 'A08':
        palette = {c.lower() for c in data['bible']['palette']}
        layers = row['layers']
        require('background', row['background'].lower() in palette, 'palette #RRGGBB', 'الخلفية خارج دليل الألوان.')
        require('layers', any(l['start_ms'] == l['end_ms'] == 0 for l in layers),
                'layer with start_ms=end_ms=0',
                'لا توجد طبقة مستمرة من البداية حتى النهاية.', 'continuity')
        for j, layer in enumerate(layers):
            def test(field, condition, expected, reason):
                expect(condition, f'{root}.layers[{j}].{field}', 'layer', expected, layer[field], reason)
            test('path', valid_path(layer['path']), 'SVG M L C Q Z ≤ 1800', 'مسار غير صالح أو بلا رسم.')
            test('width', 0 <= layer['width'] <= 16, 'integer 0..16', 'عرض الحد خارج المجال.')
            for k in ('fill', 'stroke'):
                test(k, layer[k] == 'none' or layer[k].lower() in palette, 'palette #RRGGBB | none',
                     'لون خارج دليل الهوية.')
            test('fill', layer['fill'] != 'none' or layer['stroke'] != 'none' and layer['width'],
                 'visible paint', 'الطبقة غير مرئية.')
            test('start_ms', 0 <= layer['start_ms'] < ms, f'integer 0..{ms-1}', 'بداية الطبقة خارج اللوحة.')
            test('end_ms', layer['start_ms'] < (layer['end_ms'] or ms) <= ms,
                 f'0 or integer ≤ {ms}', 'نهاية الطبقة تسبق بدايتها أو تتجاوز اللوحة.')
    elif agent == 'A09':
        require('emphasis', row['emphasis'] in line, 'literal substring', 'التوكيد لا يطابق المنطوق.')
    elif agent == 'A10':
        times = [fx['at_ms'] for fx in row['effects']]
        for j, at in enumerate(times):
            expect(0 <= at < ms, f'{root}.effects[{j}].at_ms', 'range',
                   f'integer 0..{ms-1}', at, 'مؤثر خارج اللوحة.')
        if lock:
            require('effects', sorted(times) == sorted(lock['required_fx_offsets_ms']),
                    'locked offsets', 'تختلف مواعيد المؤثرات عن المطلوب أو أضيف مؤثر أثناء الصمت.')
    elif agent == 'A11':
        require('fix', bool(row['fix']) == (row['decision'] == 'revise'), 'fix iff revise',
                'يلزم إصلاح محدد عند طلب التعديل فقط.')


def complete(agent, data, reply):
    rows = reply['scenes']
    if agent == 'A04':
        check(any(x['line'] for x in rows), 'سيناريو بلا منطوق.')
        if data['route'] != 'ziydia':
            text = ' '.join(x['line']+' '+x['beat'] for x in rows)
            check(not classify(reply['title']+' '+reply['arc']+' '+text),
                  'ظهر مضمون ديني. أعد الطلب على مسار المكتبة.')
    if agent == 'A11':
        edits = any(r['decision'] == 'revise' for r in rows)
        expect(edits == (reply['verdict'] == 'revise'), 'verdict', 'conflict',
               'revise' if edits else 'review', reply['verdict'], 'حكم الناقد يناقض قرارات المشاهد.')


def validate(agent, data, schema, reply):
    envelope(agent, data, schema, reply)
    for i, row in enumerate(reply['scenes']):
        scene(agent, data, schema['properties']['scenes']['items'], row, i)
    complete(agent, data, reply)
    return reply
