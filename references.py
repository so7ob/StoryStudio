"""Offline reference checks. The reader must inspect meaning and provenance in the book."""
from pathlib import Path
import re, json
BOOKS=json.loads(Path(__file__).with_name('ziydia-books.json').read_text(encoding='utf-8'))
KINDS={'quran':'نص قرآني','tafsir':'تفسير','hadith':'حديث أو أثر','history':'سيرة أو تاريخ','comment':'تعليق للمؤلف'}
def require(ok,msg):
    if not ok: raise ValueError(msg)
def text(s):
    return isinstance(s,str) and bool(s.strip()) and not any(c in s for c in '\r\n')
def check_sources(d, *, books=None):
    registry=BOOKS if books is None else books
    category=d.get('category','religious')
    require(category in ('religious','general'),'Invalid category')
    for key,r in d['sources'].items():
        require(all(text(r.get(f)) for f in ['ref','claim']),f'{key} missing reference or claim')
        if category=='general':
            require('evidence' not in r and 'r01_case' not in d and 'r01_chapters' not in d,
                    f'{key} religious evidence cannot use general')
            require(text(r.get('url')) and r['url'].startswith('https://'),f'{key} missing general URL')
            continue
        entries=r.get('evidence')
        require('url' not in r and isinstance(entries,list) and entries,f'{key} use evidence from ziydia.com only')
        for a in entries:
            num=a.get('book_id');v=a.get('volume');p=a.get('page');url=a.get('url')
            require(isinstance(num,str) and re.fullmatch('[1-9][0-9]*',num) and num in registry,f'{key} book not registered')
            b=registry[num]
            require(b.get('school')=='zaydi' and all(text(b.get(x)) for x in ('title','author','edition')),f'{key} incomplete Zaydi book')
            require(b.get('book_url')=='https://ziydia.com/book/'+num,f'{key} incorrect book identity')
            require(type(v) is int and type(p) is int and v>0 and p>0,f'{key} invalid printed volume/page')
            require(isinstance(url,str) and re.fullmatch(rf'https://ziydia\.com/book/{num}/(?:page/[1-9][0-9]*|p/{p})/{v}',url)
                    and b['pages'].get(f'{v}.{p}')==url,f'{key} unregistered or incorrect page link')
            require(a.get('type') in KINDS and text(a.get('note')),f'{key} missing evidence type or scope')
            if a['type']=='hadith':
                require(text(a.get('locator')) and text(a.get('assessment')),f'{key} record hadith location and attributed assessment or its absence')

def source_files(d,root):
    if d.get('category','religious')=='general':
        (root/'sources.md').write_text('# المراجع العامة\n\n'+'\n'.join('- '+r['ref']+' — '+r['url'] for r in d['sources'].values())+'\n',encoding='utf-8')
        (root/'credits.txt').write_text('\n'.join(r['ref']+' — '+r['url'] for r in d['sources'].values())+'\n',encoding='utf-8')
        return
    used=list(dict.fromkeys(r for s in d['scenes'] for r in s['refs']))
    out=['# '+d['title'],'','## إحالات المشاهد','']
    for s in d['scenes']: out.append('- '+s['id']+' — '+s['bubble']+' ← '+', '.join(s['refs']))
    credits={}
    for k in used:
        r=d['sources'][k]; out.extend(['','## '+k+' · '+r['ref'],'',r['claim'],''])
        for e in r['evidence']:
            b=BOOKS[e['book_id']]
            name=b['title']+'، '+b['author']+'، ج '+str(e['volume'])+'، ص '+str(e['page'])
            label='['+name+']('+e['url']+')'
            extra=' — '+e['locator']+' — '+e['assessment'] if e['type']=='hadith' else ''
            out.append('- '+KINDS[e['type']]+' · '+label+'، '+b['edition']+' — '+e['note']+extra)
            credits[e['url']]=name
    out.extend(['','هذا السجل مبني على إحالات ملف القصة. لا يفحص البرنامج مضمون الصفحات أو صحة النسبة.'])
    (root/'sources.md').write_text('\n'.join(out)+'\n',encoding='utf-8')
    lines=['مصادر القصة من المكتبة الزيدية']+list(dict.fromkeys(d['sources'][i]['ref'] for i in used if any(e['type']=='quran' for e in d['sources'][i]['evidence'])))
    lines.extend(title+'\n'+url for url,title in credits.items())
    (root/'credits.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
