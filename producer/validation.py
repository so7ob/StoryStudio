"""Schema diagnostics. Only trusted field names, never values from a reply, enter logs."""
import re


class Blocked(RuntimeError):
    """A public message without account, prompt or raw service errors."""


class TransportError(Blocked):
    """Non-repairable transport failure, independent of the content contract."""

    def __init__(self, code, reason, expected='verified response', actual='unavailable'):
        self.detail = dict(path='$', code=code, expected=expected, actual=actual,
                           reason=reason, scene='', host='')
        super().__init__(reason)


class EmptyAllowed(dict):
    """A required string key that can carry "". Remains identical on the A01 wire."""


MISSING = object()
TYPES = {str: 'string', int: 'integer', bool: 'boolean', list: 'array',
         dict: 'object', float: 'number', type(None): 'null'}


class AnswerError(Blocked):
    def __init__(self, path, code, expected, value, reason, *, legacy=None):
        actual = 'missing' if value is MISSING else TYPES.get(type(value), 'unknown')
        self.detail = dict(path=path or '$', code=code, expected=expected, actual=actual,
                           reason=reason, scene='', host='')
        self.legacy = legacy
        self.reply = None
        super().__init__(f"{path or '$'} · {reason} · {actual} ← {expected}")

    def locate(self, row):
        if isinstance(row, dict):
            key = row.get('id')
            if isinstance(key, str) and re.fullmatch(r'B[0-9]{3}', key):
                self.detail['scene'] = key
            if row.get('host') in ('يمين', 'يسار', 'وسط', 'غائب', 'صوت فقط'):
                self.detail['host'] = row['host']
        return self


def expect(ok, path, code, expected, value, reason):
    if not ok:
        raise AnswerError(path, code, expected, value, reason)


def validate_answer(schema, value, path=''):
    kind = schema['type']
    legacy = {'integer': 'أعاد Astra رقمًا غير صالح.', 'array': 'قائمة غير صالحة من Astra.',
              'string': 'أرسل Astra قيمة غير متوقعة أو فارغة.',
              'object': 'لم يُرجع Astra الحقول المطلوبة كاملة.'}

    def reject(code, reason, expected=kind):
        raise AnswerError(path, code, expected, value, reason, legacy=legacy[kind])

    if TYPES.get(type(value)) != kind:
        reject('type', 'نوع القيمة غير مطابق.')
    if kind == 'integer':
        return
    if kind == 'string':
        if not value.strip() and not (isinstance(schema, EmptyAllowed) and value == ''):
            reject('empty', 'قيمة فارغة أو مسافات فقط.', 'non-empty string')
        if len(value) > 2200:
            reject('length', 'تجاوز النص ٢٢٠٠ حرف.', 'string ≤ 2200')
        if 'enum' in schema and value not in schema['enum']:
            reject('enum', 'القيمة خارج الخيارات المسموحة.', 'string enum')
        return
    if kind == 'array':
        lower, upper = schema.get('minItems', 0), min(480, schema.get('maxItems', 480))
        if not lower <= len(value) <= upper:
            reject('count', f'عدد العناصر {len(value)} خارج المجال {lower}–{upper}.',
                   f'array {lower}..{upper}')
        for i, item in enumerate(value):
            try:
                validate_answer(schema['items'], item, f'{path}[{i}]')
            except AnswerError as exc:
                if path == 'scenes':
                    exc.locate(item)
                raise
        return
    for key, child in schema['properties'].items():
        field = f'{path}.{key}' if path else key
        if key not in value:
            raise AnswerError(field, 'missing', child['type'], MISSING,
                              'حقل مطلوب مفقود.', legacy=legacy['object'])
        validate_answer(child, value[key], field)
    if value.keys() - schema['properties'].keys():
        reject('extra', 'حقول إضافية خارج العقد.')
