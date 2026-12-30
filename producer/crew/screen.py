"""Only scene data enters the player. No model-provided markup, URL or code."""
from ..manager import Conflict
from . import timing


def film(s):
    result = s.get('outputs', {})
    if 'A10' not in result:
        raise Conflict('لا تتوفر نسخة مشاهدة لهذا الإصدار.')
    ids = [x['id'] for x in result['A04']['scenes']]
    if not ids or len(set(ids)) != len(ids) or any(
        [x['id'] for x in result[k]['scenes']] != ids
        for k in ('A05', 'A08', 'A09', 'A10')
    ):
        raise Conflict('لم تتطابق معرّفات الرسم والأداء والنص والمونتاج.')
    rows = []
    clock = 0
    for j, edit in enumerate(result['A10']['scenes']):
        length = result['A05']['scenes'][j]['duration_ms']
        if (edit['start'], edit['end']) != (clock, clock+length):
            raise Conflict('فجوة في المونتاج أو اختلاف مدة الأداء.')
        clock += length
        boundary = 0
        for cue in result['A09']['scenes'][j]['cues']:
            if cue['start'] != boundary or not boundary < cue['end'] <= length:
                raise Conflict('تداخل أو فجوة في مواعيد الفقاعات.')
            boundary = cue['end']
        if boundary != length:
            raise Conflict('لم تكتمل تغطية توقيت الفقاعات.')
        art=result['A08']['scenes'][j]
        if 'reveal' in edit:
            change=edit['reveal']
            numbers=[cue['layer'] for cue in change['cues']]
            timing.select(result, edit['id'], numbers, change['reason'])
            art=timing.apply(art, length, change, numbers)
        rows.append(dict(
            id=edit['id'], start=edit['start'], end=edit['end'],
            transition=edit['transition'], effects=edit['effects'],
            line=result['A04']['scenes'][j]['line'],
            refs=result['A04']['scenes'][j]['refs'],
            direction=result['A05']['scenes'][j]['delivery'],
            art=art,
            lettering=result['A09']['scenes'][j]))
    if clock != result['A10']['duration_ms']:
        raise Conflict('مدة المشغّل تختلف عن نهاية آخر لوحة.')
    return dict(title=result['A04']['title'], scenes=rows,
                source=s['binding'], status=s['status'], approved=False,
                duration=result['A10']['duration_ms'])


def offline(s):
    """Embed only the viewing data. Never copy receipts, prompts or a user recording."""
    import base64
    import json
    from pathlib import Path
    web = Path(__file__).resolve().parents[1]/'web'
    html = (web/'watch.html').read_text(encoding='utf8')
    css = (web/'crew.css').read_text(encoding='utf8')
    font = base64.b64encode((web/'SansArabic-Bold.woff2').read_bytes()).decode()
    css = css.replace('/SansArabic-Bold.woff2', 'data:font/woff2;base64,'+font)
    js = (web/'player.js').read_text(encoding='utf8')
    html = html.replace('<link rel="stylesheet" href="/crew.css">', '<style>'+css+'</style>')
    html = html.replace('<script defer src="/player.js"></script>', '')
    data = json.dumps(film(s), ensure_ascii=False).replace('<',r'\u003c')
    return html.replace('</body>', '<script type="application/json" id="draft">'+data+
                        '</script><script>'+js+'</script></body>').encode('utf8')
