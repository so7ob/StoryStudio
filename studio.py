#!/usr/bin/env python3
"""StoryStudio 1.1 • production queue, optional media adapter, offline timed cut."""
import argparse, base64, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile
import urllib.request, urllib.error, wave
from pathlib import Path
from references import check_sources, source_files

def check(v, why):
    if not v: raise ValueError(why)
def clean(s):
    return isinstance(s,str) and s.strip() and not any(c in s for c in '\r\n{}\\')
def slug(s):
    return isinstance(s,str) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_-]{0,50}',s)
def write_json(path,x):
    path.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def token(d):
    return hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:16]
def stamp(t,ass=False):
    base=100 if ass else 1000
    secs,part=divmod(round(t*base),base)
    h,secs=divmod(secs,3600)
    m,s=divmod(secs,60)
    return f'{h}:{m:02}:{s:02}.{part:02}' if ass else f'{h:02}:{m:02}:{s:02},{part:03}'

def wrap(text,cap):
    lines=[]
    for word in text.split():
        check(len(word)<=cap,'كلمة طويلة تحتاج مراجعة')
        if lines and len(lines[-1])+len(word)<cap: lines[-1]+=' '+word
        else: lines.append(word)
    return lines

POSES={'tell':'كف مفتوحة للشرح','ask':'حركة يد توحي بسؤال','pause':'وقفة تأمّل، يد على الصدر','point':'إشارة باتجاه الحدث','close':'إيماءة ختام هادئة'}
def validate(d):
    check(slug(d['id']),'invalid id')
    check(all(clean(d[k]) for k in ('title','style','host','voice')),'missing series identity')
    check(isinstance(d['sources'],dict) and d['sources'] and d['scenes'],'empty project')
    check_sources(d)
    seen=set(); bgs={}; duration=0
    for s in d['scenes']:
        n=s['id']
        check(slug(n) and n not in seen,'duplicate/invalid shot id')
        seen.add(n)
        check(all(clean(s[k]) for k in ('narration','bubble','art','cue')),n+' missing content')
        check(s['kind'] in ('paraphrase','hook','reflection','bridge'),n+' narrative type')
        check(isinstance(s['refs'],list) and s['refs'] and set(s['refs'])<=d['sources'].keys(),n+' broken source reference')
        check(2<=s['seconds']<=16 and len(s['narration'].split())<=32,n+' split narration')
        check(len(wrap(s['bubble'],21))<=3 and len(s['bubble'].split())<=12,n+' split bubble')
        check(s['side'] in ('L','R') and slug(s['bg']) and s['pose'] in POSES,n+' pose or background')
        art=(s['art'],s['side'])
        check(bgs.setdefault(s['bg'],art)==art,n+' reused background changes side or description')
        duration+=s['seconds']
    check(abs(duration-d['target_seconds'])<0.05,'scene durations do not match target_seconds')
    if 'r01_case' in d or 'r01_chapters' in d:
        from ziydia_live.review import check_project
        check_project(d)

def tasks(d):
    result={}; first=None
    def add(key,category,body,dep=None):
        job=dict(key=key,category=category,payload=body,depends_on=dep)
        if dep: job['reference_version']=result[dep]['version']
        job['version']=token(job)
        ext='.wav' if category=='voice' else '.png'
        job['file']=key+'-'+job['version']+ext
        result[key]=job
    def picture(what,host=False):
        return dict(model=os.getenv('STORY_IMAGE_MODEL','gpt-image-2.5-sunburst'),prompt=what,
                    size='1024x1024' if host else '1536x864',quality='medium',
                    background='transparent' if host else 'opaque',output_format='png',n=1)
    for s in d['scenes']:
        k='host_'+s['pose']
        if k not in result:
            hint=('حافظ بدقة على هيئة وملابس وألوان الشخصية في المرجع. ' if first else '')
            add(k,'host',picture(hint+d['host']+' '+POSES[s['pose']]+'. يتجه نحو يمين المشاهد. اجعل اليدين داخل الإطار. خلفية شفافة. لا نص ولا فقاعة ولا إطار ولا شعار.',True),first)
            if not first: first=k
        k='bg_'+s['bg']
        if k not in result:
            side='اليسار' if s['side']=='L' else 'اليمين'
            add(k,'bg',picture(d['style']+' '+s['art']+' اترك الثلث من جهة '+side+' هادئًا للمقدّم وفراغًا للفقاعة أعلاه. الحدث في الجهة المقابلة. لوحة أفقية واحدة. بلا مقدّم أو كتابة أو فقاعات أو شعارات أو تجسيد للأنبياء أو الغيب.'))
        add('vo_'+s['id'],'voice',dict(model=os.getenv('STORY_SPEECH_MODEL','gpt-4o-mini-tts'),
            voice=os.getenv('STORY_VOICE','cedar'),response_format='wav',input=s['narration'],instructions=d['voice']+' '+s['cue']))
    return result

def queue(d,root):
    validate(d); jobs=tasks(d); root.mkdir(parents=True,exist_ok=True)
    assets=root/'assets'; assets.mkdir(exist_ok=True)
    write_json(root/'jobs.json',list(jobs.values()))
    write_json(root/'input.json',d)
    source_files(d,root)
    words=sum(len(s['narration'].split()) for s in d['scenes'])
    pending=[j for j in jobs.values() if not (assets/j['file']).is_file()]
    print('shots',len(d['scenes']),'words',words,'seconds',d['target_seconds'],'assets',len(jobs),'missing',len(pending))
    return jobs,assets,pending

def call_api(job,ref=None):
    key=os.getenv('OPENAI_API_KEY')
    check(key,'Set OPENAI_API_KEY in the environment.')
    is_voice=job['category']=='voice'
    payload=job['payload'].copy()
    route='audio/speech' if is_voice else 'images/generations'
    if ref:
        route='images/edits'
        payload['images']=[{'image_url':'data:image/png;base64,'+base64.b64encode(ref.read_bytes()).decode('ascii')}]
    req=urllib.request.Request('https://api.openai.com/v1/'+route,
          data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+key})
    try:
        with urllib.request.urlopen(req,timeout=360) as r: raw=r.read()
    except urllib.error.HTTPError as e:
        raise ValueError(f'HTTP {e.code} for {job["key"]}. Verify provider/model access. No automatic retry.') from None
    if not is_voice: raw=base64.b64decode(json.loads(raw)['data'][0]['b64_json'],validate=True)
    check(raw.startswith(b'RIFF' if is_voice else b'\x89PNG\r\n\x1a\n'),'unexpected output format')
    return raw

def generate(jobs,assets,pending,limit,allow,only):
    todo=[j for j in pending if only=='all' or j['category']==only]
    check(allow and limit>0,'Paid requests disabled. Use --allow-paid with an explicit --limit.')
    check(len(todo)<=limit,f'{len(todo)} missing assets exceed request cap {limit}. Nothing sent.')
    for j in todo:
        ref=assets/jobs[j['depends_on']]['file'] if j['depends_on'] else None
        if ref: check(ref.is_file(),'missing host reference')
        f=assets/j['file']
        lock=f.with_suffix('.pending')
        check(not lock.exists(),f'Uncertain previous result. Check provider history before clearing {lock}.')
        with lock.open('x') as h: h.write(j['version'])
        print('request',j['key'],flush=True)
        data=call_api(j,ref)
        tmp=f.with_suffix('.part')
        tmp.write_bytes(data); tmp.replace(f); lock.unlink()

def run(*a,**kw):
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y',*map(str,a)],check=True,**kw)

def times(d,jobs,assets,draft):
    t=0; rows=[]
    for s in d['scenes']:
        length=s['seconds']
        if not draft:
            with wave.open(str(assets/jobs['vo_'+s['id']]['file']),'rb') as f:
                length=f.getnframes()/f.getframerate()
                check(0.4<length<35,'check narration '+s['id'])
            length=math.ceil((length+.16)*25)/25
        rows.append({**s,'start':round(t,3),'end':round(t+length,3)})
        t+=length
    return rows

def captions(rows,folder):
    write_json(folder/'timeline.json',rows)
    chapters=[]
    prev=None
    for row in rows:
        chapter=row.get('chapter_index',row.get('chapter'))
        if chapter is not None and chapter!=prev:
            m,s=divmod(int(row['start']),60)
            chapters.append(f"{m:02}:{s:02} {row.get('chapter','')}")
            prev=chapter
    (folder/'chapters.txt').write_text('\n'.join(chapters),encoding='utf-8')
    lines=[]
    for r in rows:
        words=r['narration'].split()
        n=math.ceil(len(words)/10)
        for k in range(n):
            i,j=round(k*len(words)/n),round((k+1)*len(words)/n)
            at=lambda a:r['start']+a*(r['end']-r['start'])/len(words)
            lines.append(str(len(lines)+1)+'\n'+stamp(at(i))+' --> '+stamp(at(j))+'\n'+'\n'.join(wrap(' '.join(words[i:j]),40))+'\n')
    (folder/'captions.srt').write_text('\n'.join(lines),encoding='utf-8')

HEADER="""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Base,Noto Sans Arabic,74,&H001C2331,&H00000000,&H00242832,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def overlays(row,draft):
    lines=[HEADER]
    def put(x,y,body,size=68,color='243043',opt='',z=1):
        lines.append(r'Dialogue: %d,0:00:00.00,0:01:00.00,Base,,0,0,0,,{\pos(%d,%d)\fs%d\c&H%s&%s}%s'%
                    (z,x,y,size,color[4:]+color[2:4]+color[:2],opt,body)+'\n')
    left=row['side']=='L'
    x=522 if left else 1398
    edge='l 335 286 235 366 250 286' if left else 'l 550 286 650 366 635 286'
    path='m 80 0 l 806 0 b 855 0 886 33 886 80 l 886 206 b 886 255 855 286 806 286 '+edge+' l 80 286 b 32 286 0 255 0 206 l 0 80 b 0 33 32 0 80 0'
    put(x-443,65,path,60,'FFFBF0',r'\an7\p1\bord6',0)
    def block(x,y,txt,cap,gap,size,c):
        a=wrap(txt,cap)
        for i,b in enumerate(a):
            put(x,int(y+gap*(i-(len(a)-1)/2)),b,size,c)
    block(x,204,row['bubble'],21,83,88,'172637')
    if draft:
        xx=1404 if left else 516
        put(xx,122,'معاينة التوقيت   /   '+row['id'],52,'E8B877')
        block(xx,482,row['art'],34,70,65,'FFF3DC')
        put(x,609,'وضعيّة الراوي',48,'7FC4B7')
        put(x,734,POSES[row['pose']],66,'FFFBF0')
        block(960,928,row['narration'],64,65,62,'CDE1F1')
    return ''.join(lines)

def render(d,root,jobs,assets,draft):
    check(shutil.which('ffmpeg') and shutil.which('ffprobe'),'Install ffmpeg and ffprobe.')
    folder=root/('draft' if draft else 'render')
    folder.mkdir(exist_ok=True)
    rows=times(d,jobs,assets,draft)
    video=folder/'review.mp4'
    with tempfile.TemporaryDirectory(dir=folder) as td:
        tmp=Path(td).resolve()
        parts=[]
        with wave.open(str(tmp/'all.wav'),'wb') as master:
            master.setparams((1,2,48000,0,'NONE','not compressed'))
            for i,s in enumerate(rows):
                frames=round(s['end']*25)-round(s['start']*25)
                part=f'p{i:05d}.mp4'
                (tmp/'layer.ass').write_text(overlays(s,draft),encoding='utf-8')
                if draft:
                    ins=['-f','lavfi','-i','color=c=0x102736:s=1920x1080:r=25']
                    graph='[0:v]ass=layer.ass,scale=960:540[out]'
                    pcm=b''
                else:
                    files=[(assets/jobs[p+s[k]]['file']).resolve() for p,k in [('bg_','bg'),('host_','pose'),('vo_','id')]]
                    ins=['-loop',1,'-framerate',25,'-i',files[0],'-i',files[1]]
                    x='25' if s['side']=='L' else 'W-w-25'
                    flip='' if s['side']=='L' else ',hflip'
                    graph=('[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1[bg];'
                       '[1:v]scale=690:690:force_original_aspect_ratio=decrease,format=rgba'+flip+'[fg];'
                       '[bg][fg]overlay='+x+':H-h,ass=layer.ass[out]')
                    run('-i',files[2],'-ac',1,'-ar',48000,'-f','s16le',tmp/'one.pcm')
                    pcm=(tmp/'one.pcm').read_bytes()
                length=frames*1920*2
                check(len(pcm)<=length,'voice truncation')
                master.writeframes(pcm.ljust(length,b'\0'))
                run(*ins,'-filter_complex_threads',2,'-filter_complex',graph,'-map','[out]','-frames:v',frames,
                    '-pix_fmt','yuv420p','-c:v','libx264','-threads',3,'-tune','stillimage','-preset','veryfast',
                    '-crf',20,'-an',part,cwd=tmp)
                parts.append("file '"+part+"'")
        (tmp/'parts.txt').write_text('\n'.join(parts)+'\n',encoding='ascii')
        run('-f','concat','-safe',1,'-i','parts.txt','-i','all.wav','-c:v','copy','-c:a','aac',
            '-b:a','160k','-movflags','+faststart','joined.mp4',cwd=tmp)
        stats=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(tmp/'joined.mp4')]))
        durations={r['codec_type']:float(r['duration']) for r in stats['streams']}
        check(all(abs(durations[k]-rows[-1]['end'])<.1 for k in ('video','audio')),'A/V duration mismatch')
        (tmp/'joined.mp4').replace(video)
    captions(rows,folder)
    write_json(folder/'report.json',dict(stream_seconds=durations,target_seconds=d['target_seconds'],
        delta=round(rows[-1]['end']-d['target_seconds'],3),draft=draft,approved=False,
        subtitle_timing='Estimated within each shot. Correct using audio before release.'))
    print(video,durations)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['plan','draft','generate','render'])
    parser.add_argument('input',type=Path)
    parser.add_argument('--allow-paid',action='store_true')
    parser.add_argument('--limit',type=int,default=0)
    parser.add_argument('--only',choices=['host','bg','voice','all'],default='all')
    parser.add_argument('--out',type=Path,default=Path('out'))
    args=parser.parse_args()
    d=json.loads(args.input.read_text(encoding='utf-8-sig'))
    validate(d)
    root=args.out/d['id']
    jobs,assets,pending=queue(d,root)
    if args.action=='generate':
        generate(jobs,assets,pending,args.limit,args.allow_paid,args.only)
    if args.action=='render':
        check(not pending,'missing assets, see jobs.json. For silent layout use draft.')
    if args.action in ('draft','render'):
        render(d,root,jobs,assets,args.action=='draft')

if __name__=='__main__':
    try: main()
    except (KeyError,ValueError,TypeError,OSError,subprocess.CalledProcessError,wave.Error) as ex:
        sys.exit('STOP • '+str(ex))
