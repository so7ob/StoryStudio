"""Repair only independently addressable scene rows after identity attestation."""
import json
import os
from ziydia_live.core import fingerprint
from ..astra import check, obj
from ..validation import AnswerError, expect
from ..manager import stamp
from ..spec import AGENTS
from . import contracts


def limit(name, default, low, high):
    raw = os.getenv(name, str(default))
    check(raw.isascii() and raw.isdigit() and len(raw) < 6 and low <= int(raw) <= high,
          f'اضبط {name} بين {low} و{high}.')
    return int(raw)


def diagnostic(state, exc, stage='validation', repair=False):
    detail = getattr(exc, 'detail', None)
    if detail is None:
        from ..astra import Blocked
        detail = dict(path='$', code='blocked' if isinstance(exc, Blocked) else 'internal',
                      expected='verified result', actual='unavailable', scene='', host='',
                      reason=str(exc)[:300] if isinstance(exc, Blocked) else 'تعذر تنفيذ المهمة المحلية.')
    agent = state['next']
    record = dict(detail, time=stamp(), agent=agent, name=AGENTS[agent], stage=stage,
                  repairable=repair, call=len(state['calls']),
                  action='تصحيح اللوحة وحدها عبر Astra.' if repair else
                  'راجع السبب والإيصال قبل استئناف المرحلة أو إعادتها.')
    state.setdefault('diagnostics', []).append(record)
    return record


def focused(data, pending, index):
    """Leave other rows out of the output contract and select only related inputs."""
    key = pending['ids'][index]
    context = {}
    for name, value in data.items():
        if name in ('locked', 'scenes', 'voice', 'shots', 'continuity', 'drawings', 'captions'):
            context[name] = value[index:index+1]
        elif name in ('bible', 'edit') and 'scenes' in value:
            context[name] = dict(value, scenes=value['scenes'][index:index+1])
        else:
            context[name] = value
    context['repair'] = dict(id=key, issue=pending['errors'][key], fixed_header=pending['header'])
    return context


def request(state, agent, prompt, data, schema, send, save, retries):
    """No implicit replay on transport, authentication, ordering or evidence errors."""
    if agent in ('A02', 'A03'):
        # Live passages never enter a saved checkpoint.
        return send(prompt, data, schema)
    signature = fingerprint([agent, prompt, data, schema])
    pending = state.get('pending')
    item = schema['properties']['scenes']['items']
    if pending:
        check(pending['signature'] == signature and pending['agent'] == agent,
              'تغيّر عقد الدفعة أو سياقها. راجع نقطة الاستئناف قبل الإعادة.')
    else:
        reply = send(prompt, data, schema)
        header, ids = contracts.envelope(agent, data, schema, reply)
        pending = dict(signature=signature, agent=agent, ids=ids, header=header,
                       ready={}, errors={}, attempts=0, limit=retries)
        for i, row in enumerate(reply['scenes']):
            key = ids[i]
            try:
                contracts.scene(agent, data, item, row, i)
                pending['ready'][key] = row
            except AnswerError as exc:
                pending['errors'][key] = exc.detail
                diagnostic(state, exc, repair=retries > 0)
        if pending['errors']:
            state['pending'] = pending
            save('حُفظت اللوحات السليمة. يلزم تصحيح ' + '، '.join(pending['errors']))

    while pending['errors']:
        key = next(iter(pending['errors']))
        i = pending['ids'].index(key)
        if pending['attempts'] >= min(retries, pending['limit']):
            problem = pending['errors'][key]
            exc = AnswerError(problem['path'], 'repair_limit', problem['expected'], None,
                              'بلغت حد التصحيح. ' + problem['reason'])
            exc.detail.update(scene=key, host=problem['host'], actual=problem['actual'])
            raise exc
        part = focused(data, pending, i)
        fix = prompt + ('\nأعد في scenes لوحة واحدة فقط بالمعرّف repair.id. عالج السبب في repair.issue '
                        'مع مراعاة قيود اللوحة والهوية. لا تعد أي لوحة أخرى أو حقول عامة.')
        patch = send(fix, part, obj({'scenes': schema['properties']['scenes']}), key)
        expect(isinstance(patch, dict) and set(patch) == {'scenes'} and
               isinstance(patch['scenes'], list) and len(patch['scenes']) == 1 and
               isinstance(patch['scenes'][0], dict) and patch['scenes'][0].get('id') == key,
               'scenes', 'identity', 'one scene '+key, patch, 'معرّف التصحيح أو عدد اللوحات غير مطابق.')
        row = patch['scenes'][0]
        try:
            contracts.scene(agent, data, item, row, i)
        except AnswerError as exc:
            pending['errors'][key] = exc.detail
            diagnostic(state, exc, 'repair', pending['attempts'] < min(retries, pending['limit']))
            save('لم يجتز تصحيح '+key+' الفحص.')
        else:
            pending['ready'][key] = row
            del pending['errors'][key]
            save('حُفظ تصحيح '+key+' دون تغيير اللوحات الأخرى.')
    result = dict(pending['header'], scenes=[pending['ready'][k] for k in pending['ids']])
    contracts.complete(agent, data, result)
    state.pop('pending', None)
    return result


def context_guard(data):
    size = len(json.dumps(data, ensure_ascii=False).encode())
    expect(size <= 360000, '$', 'context', '≤ 360000 UTF-8 bytes', data,
           'تجاوز السياق حد الإرسال. قسّم الطلب دون اقتطاع الوقائع أو التوقيت.')
