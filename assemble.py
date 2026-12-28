"""Merge independent story plans into one, reusing matching media. Offline."""
from pathlib import Path
import argparse, json, shutil
from studio import validate, queue, write_json, check, tasks

def assemble(stories,key,title):
    check(len(stories)>=2,'Supply at least two chapters')
    out={**stories[0],'id':key,'title':title,'target_seconds':0,'sources':{},'scenes':[]}
    out.pop('r01_case',None)
    out.pop('r01_chapters',None)
    if any('r01_case' in d or 'r01_chapters' in d for d in stories):
        from ziydia_live.review import chapter_bindings
        out['r01_chapters']=chapter_bindings(stories)
    maps=[]
    for i,d in enumerate(stories,1):
        validate(d)
        check(d.get('category','religious')==out.get('category','religious'),'Separate general and religious inputs before assembly.')
        check(d['id']!=key,'Use a new compilation id')
        check(all(d[k]==out[k] for k in ['host','voice','style']),'Use the same series host, voice and style.')
        prefix=f'F{i:02}_'
        out['target_seconds']+=d['target_seconds']
        out['sources'].update({prefix+c:v for c,v in d['sources'].items()})
        for s in d['scenes']:
            scene={**s,'id':prefix+s['id'],'bg':prefix+s['bg'],
                'chapter':d['title'],'chapter_index':i,'refs':[prefix+c for c in s['refs']]}
            if 'parts' in s:
                scene['parts']=[{**part,'refs':[prefix+c for c in part['refs']]}
                                if 'refs' in part else part for part in s['parts']]
            out['scenes'].append(scene)
        for old,job in tasks(d).items():
            typ,part=old.split('_',1)
            new=old if typ=='host' else typ+'_'+prefix+part
            maps.append((d['id'],job,new))
    validate(out)
    return out,maps

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('title')
    ap.add_argument('stories',nargs='+',type=Path)
    ap.add_argument('--out',type=Path,default=Path('out'))
    args=ap.parse_args()
    data=[json.loads(f.read_text(encoding='utf-8-sig')) for f in args.stories]
    d,maps=assemble(data,args.name,args.title)
    root=args.out/d['id']
    jobs,assets,_=queue(d,root)
    plan=root/'combined.json'
    write_json(plan,d)
    copied=0
    for source,old,key in maps:
        new=jobs[key]
        src=args.out/source/'assets'/old['file']; dst=assets/new['file']
        if old['payload']!=new['payload'] or (old['category']=='host' and old['version']!=new['version']): continue
        if src.is_file() and not dst.exists():
            shutil.copyfile(src,dst); copied+=1
    print('reused',copied,'out of',len(jobs),'plan',plan)
    print('missing after reuse',sum(not (assets[x['file']]).is_file() for x in jobs.values()))

if __name__=='__main__': main()
