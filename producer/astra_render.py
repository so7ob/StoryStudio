"""Project the chosen Astra treatment once. All views use the same approved-for-review moment data."""
from collections import Counter

from .astra import NAME, MODEL, EFFORT, check
from .astra_contract import AXES
from .astra_review import line, duration
from .astra_story import digest
from .boards import FIELDS, SHOTS
from .concepts import PHASES, CRITERIA, arcs
from .direction import VISUAL_TESTS
from .performance import bible, MOTIONS
from .permissions import authority_report
from .planning import allocate
from .timeline import tracks

GENERAL_CAUTION = "أي تفصيل غير موثّق في القصة"


def alternatives(ctx, read, choice):
    ideas={v["code"]:v for v in read["ideas"]}
    developed={v["code"]:dict(**ideas[v["code"]],start=v["opening"],hold=v["middle"],close=v["ending"])
               for v in read["developed"]}
    finalists=[]
    for evaluation in choice["finalists"]:
        row=developed[evaluation["code"]]
        finalists.append(dict(**row,ratings=evaluation["ratings"],advantage=evaluation["advantage"],
                              risk=evaluation["risk"],support=[f"{k} ({v}/5)" for k,v in
                              zip(CRITERIA,evaluation["ratings"],strict=True)]))
    winner=next(x for x in finalists if x["code"]==choice["selected"])
    return dict(mode=ctx["brief"]["exploration_mode"],phases=PHASES,criteria=list(CRITERIA),
                candidates=list(ideas.values()),developed=list(developed.values()),finalists=finalists,
                selected=winner,originality_check=bool(ctx["patterns"]),originality=choice["originality"],
                scope=choice["reason"])


def card(k,begin,x,beat,design,b,n):
    p=b["presentation"]
    end=begin+duration(x)
    speech=line(x)
    side=x["host"] if x["host"]!="غائب" else ""
    host=p["host"] if side else "صوت فقط" if speech else "خارج اللوحة"
    result=dict(id=f"B{k:03}",scene=f"S{beat['stage']:02}",order=k,role=x["role"],
        why=beat["purpose"],text=speech,keywords=x["sync"].split(),meaning=x["meaning"],
        purpose=beat["purpose"],relation=x["relation"],cast=x["cast"],location=x["location"],
        prop=x["prop"],action=x["visual"],hide=design["caution"] if k<design["reveal"] else GENERAL_CAUTION,
        size=SHOTS[x["shot"]][0],angle=x["angle"],composition=p["composition"] if side else "المشهد وحده",
        focus=x["focus"],light=x["light"],state=x["state"],face=x["face"],body=x["body"],
        gaze=x["gaze"],viewer=x["state"],host=host,position=side,gesture=x["gesture"],
        bubble=speech if p["bubble"]=="النص المنطوق كاملًا" else "",entry="بحسب لحظات النطق" if speech else "صمت",
        clock=[begin,end],duration=end-begin,delivery=x["cue"],effect=x["effect"],sync=x["sync"],
        link=[f"B{j:03}" for j in (k-1,k+1) if 1<=j<=n],cut=x["cut"],refs=beat["refs"],
        drawing=design["art"]+" • "+x["visual"],test=x["test"])
    check(set(result)==set(FIELDS))
    return result


def performance(c,x,b):
    voice=b["presentation"]["voice"]
    spoken=bool(c["text"])
    spoken_ms=sum(m["ms"] for m in x["moments"] if m["words"])
    tempo=round(len(c["text"].split())*60000/max(1,spoken_ms))
    p=dict(pitch=None,rate=tempo,level=x["intensity"] if spoken else 0,pace=b["rhythm_mode"],
           pause=not spoken,attack=None,end=x["cadence"],word=x["sync"],articulation=None,
           tone=voice,dialect=b["language"],yemeni=b["yemeni"],breathe=None,warmth=None,
           emphasis=x["intensity"],silence_ms=sum(m["ms"] for m in x["moments"] if not m["words"]),
           distance=None,direction=x["cue"],music=False)
    return dict(id=c["id"],role=x["role"],family="astra",gesture=c["gesture"],pose=c["gesture"],
                side=c["position"],shown=bool(c["position"]),eye=x["gaze"],feeling=x["state"],
                strength=x["intensity"],cue=c["sync"],hold=not spoken,face=c["face"],stance=c["body"],
                onset_ms=c["clock"][0],release_ms=c["clock"][1],spoken=spoken,delivery=x["cue"],performance=p)


def materialize(s,result):
    read,choice,shots=result["read"],result["choice"],result["shots"]
    b=s["brief"]
    design=dict(read,reveal=choice["reveal"])
    cards,marks,moments=[],[],{}
    now=0
    for k,(x,beat) in enumerate(zip(shots,choice["beats"],strict=True),1):
        c=card(k,now,x,beat,design,b,len(shots))
        cards.append(c)
        marks.append(performance(c,x,b))
        times=moments[c["id"]]=[]
        for m in x["moments"]:
            times.append({"from":now,"to":now+m["ms"],"text":m["words"],"visual":m["visual"]})
            if "caption" in m:
                times[-1].update({key:value for key,value in m.items() if key not in ("ms","words","visual")})
            now+=m["ms"]
    return cards,marks,moments


def samples(i,d):
    rows=d["boards"]
    count=min(len(rows),3 if len(rows)<25 else 5)
    pivot=d["reveal"] or (len(rows)+1)//2
    picks=sorted(list(dict.fromkeys(k for k in (1,pivot-1,pivot,pivot+1,len(rows),*range(1,len(rows)+1))
                                     if 1<=k<=len(rows)))[:count])
    if d["revision"] == 7:
        risks = [j for r in i["creative"]["result"]["rounds"] for j in r["required"]]
        picks = sorted({1, len(rows), *range(1, len(rows)+1)} if len(rows)<=8 else
                       {j for j in (1, pivot-1, pivot, pivot+1, len(rows), *risks) if 1<=j<=len(rows)})
    result=[]
    for k in picks:
        c=rows[k-1]
        direction=c["gesture"] or c["host"]
        sheet=[c["text"],c["meaning"],c["state"],c["action"],c["cast"],c["location"],
               c["composition"],c["angle"],c["size"],direction,c["bubble"],c["light"],
               d["timeline"]["cuts"][k-1]["motion"],c["cut"],c["hide"],[],c["drawing"],c["test"]]
        result.append(dict(board=k,at=c["clock"][0]/1000,until=c["clock"][1]/1000,
                           line=c["text"],bubble=c["bubble"],cut=c["cut"],delivery=c["delivery"],
                           meaning=c["meaning"],direction=c["action"],gesture=direction,
                           withhold=c["hide"],test=c["test"],focus=c["focus"],feeling=c["state"],
                           purpose=c["purpose"],beat=c["role"],role=c["role"],refs=[],phrase=None,
                           status="BRIEF_ONLY",sheet=dict(zip(i["scene_contract"],sheet,strict=True))))
    return result


def sync_views(s,d):
    i=s["info"]
    t=d["timeline"]
    n=len(d["boards"])
    e=i["estimates"]
    length=t["total_ms"]/1000
    words=t["pace"]["words"]
    e.update(seconds=length,words=words,panels=n,seconds_per_panel=round(length/n,3),
             words_per_panel=round(words/n,2),basis=["مجموع لحظات Astra المقترحة، قبل قياس أداء الراوي."])
    if s["brief"]["duration_mode"]=="auto":
        e["seconds_range"]=[length,length]
    times=[]
    now=0
    for k,section in enumerate(i["arc"],1):
        group=[c for c in d["boards"] if c["scene"]==f"S{k:02}"]
        ms=sum(c["duration"] for c in group)
        times.append(ms)
        section.update(first=group[0]["order"] if group else None,last=group[-1]["order"] if group else None,
                       words=sum(len(c["text"].split()) for c in group),panels=len(group),
                       start=now/1000,end=(now+ms)/1000,
                       purpose=" • ".join(c["purpose"] for c in group) or "مدمجة ضمن التتابع")
        now+=ms
    for section,percent in zip(i["arc"],allocate(100,times)):
        section["percent"]=percent
    i["sample"]=samples(i,d)
    i["workload"].update(boards=n,sample=len(i["sample"]),word_capacity=words,external_calls=len(i["inference"]))
    s["steps"][10]["output"]=s["steps"][11]["input"]=f"عينة متزامنة من {len(i['sample'])} لوحات"


def project(s,ctx,result,started,finished):
    b,i=s["brief"],s["info"]
    read,choice,shots=result["read"],result["choice"],result["shots"]
    h=alternatives(ctx,read,choice)
    alt=next((x for x in h["finalists"] if x!=h["selected"]),None)
    idx=choice["reveal"]
    rev=ctx.get("revision", 6)
    creative=i["creative"]=dict(version=rev,context=ctx,result=result)
    cards,cast,moments=materialize(s,result)
    r=i["reading"]
    r.update(engine="astra",name=read["title"],why=read["understanding"],reason=choice["reason"],
             opening=cards[0]["action"],preview=cards[0]["text"],lead=read["lead"],prop=read["motif"],
             pressure=read["obstacle"],question=read["question"],feeling=[read["start"],read["end"]],
             feeling_origin="قراءة Astra لهدف المالك",delivery=cards[0]["delivery"],lens=read["motif"],
             lens_key=str(choice["selected"]),method="astra",withhold=read["caution"],
             turn=cards[idx-1]["meaning"] if idx else "",pivot=next(iter(cards[idx-1]["refs"]),1)-1 if idx else None,
             policy="المقاطع من الطلب. الدلالة والإخراج اقتراحا Astra بانتظار المراجعة.",
             alternative=dict(opening=alt["start"],tradeoff=alt["risk"]) if alt else None,
             arc=[c["meaning"] for c in cards],decision=choice["closing"],premise=ctx["parts"][0],
             advice=dict(selected=choice["selected"],reason=choice["reason"]))
    for key in ("trigger","lenses","moods","rhythm","frame_note","alternatives"):
        r.pop(key,None)
    i.update(astra={k:read[k] for k in ("title","understanding","motif","caution")},
             planning_revision=rev,question=read["question"],angle=dict(name=h["selected"]["name"],rule=choice["reason"],origin="astra"),
             host_spec=dict(appearance=b["presentation"]["host"],identity=read["identity"],
                            gesture_count=sum(map(len,MOTIONS.values())),safe_area="افصل النص عن اليد والفعل."))
    i["astra"]["scope"]="قراءة وبدائل ومفاضلة ولوحات ولحظات أداء ونقد وتحسين"
    i["direction"].update(host=read["identity"],visual=read["art"],audio=read["dimensions"][15])
    i["narration"].update(opening=cards[0]["meaning"],ending=choice["closing"])
    s["suggestion"]=dict(name=read["title"],question=read["question"],visual=cards[0]["action"])
    s["quality"]["visual_tests"]=list(VISUAL_TESTS)
    for at,field in [(7,"identity"),(8,"motif"),(12,"caution")]:
        s["steps"][at]["instruction"]+=" "+read[field]
    rows=i["inference"]
    totals=Counter()
    for row in rows:
        totals.update(row["usage"])
    d=i["director"]=dict(revision=rev,boards=cards,cast=cast,moments=moments,concepts=h,edits=[],music=False,
        selected_name=read["title"],ordered=True,expected=len(cards),reveal=idx,time_feasible=True,
        authority=authority_report(s),arcs=arcs(r,cards),critique=[],consult=[],issues={"ambiguity":{}},
        axes=[dict(axis=k,value=v,basis="قراءة Astra") for k,v in zip(AXES,read["dimensions"],strict=True)],
        model_pass=dict(name=NAME,provider=rows[0]["provider"],model=MODEL,effort=EFFORT,
                        started=started,finished=finished,accepted=True,usage=dict(totals),
                        choices={c["id"]:x["shot"] for c,x in zip(cards,shots)}))
    d["bible"]=bible(s,d,cast)
    d["bible"].update(place=read["setting"],art_direction=read["art"],
                      identity=dict(host=read["identity"],character=read["lead"],place=read["setting"],
                                    art=read["art"],language=i["language"],voice=b["presentation"]["voice"]))
    d["bible"]["preview_palette"] = d["bible"].pop("palette")
    for change in d["arcs"]["events"]:
        change["relation"] = next(c["relation"] for c in cards if change["index"] in c["refs"])
    d["bible"]["reference"]["distribution"]=dict(Counter(c["relation"] for c in cards))
    d["timeline"]=tracks(s,d)
    sync_views(s,d)
    creative["view_digest"]=digest([cards,cast,moments,d["timeline"],i["sample"]])
    inspect_creative(s,d)


def inspect_creative(s,d):
    i=s["info"]
    trace=i["creative"]
    t=d["timeline"]
    critique=trace["result"]["rounds"][-1]
    cards=d["boards"]
    ids=[k for c in cards for k in c["refs"]]
    proofs=[v for finding in critique["findings"] for v in finding["reviews"]]
    checks=[
        ("fields","حقول كل بطاقة",all(set(c)==set(FIELDS) for c in cards)),
        ("source","تغطية المقاطع",ids==list(range(1,len(i["reading"]["parts"])+1))),
        ("audit","نقد صريح لكل لوحة",len(cards)==len(proofs) and not critique["required"]
         and all(v["decision"]=="keep" and v["evidence"] in c["action"] for c,v in zip(cards,proofs))),
        ("moments","تطابق النص والصوت والتوقيت مع مراجعة Astra",
         digest([cards,d["cast"],d["moments"],t,i["sample"]])==trace["view_digest"]),
        ("direct","التطابق مع قرارات المخرج",materialize(s,trace["result"])==(cards,d["cast"],d["moments"])),
        ("selection","المفاضلة والاختيار كما أقرّهما Astra",
         d["concepts"] == alternatives(trace["context"],trace["result"]["read"],trace["result"]["choice"])
         and d["reveal"] == trace["result"]["choice"]["reveal"]
         and d["model_pass"]["accepted"]
         and [v["value"] for v in d["axes"]] == trace["result"]["read"]["dimensions"]),
        ("time","تغطية الزمن",cards[-1]["clock"][1]==round(1000*i["estimates"]["seconds"])),
        ("text","سلامة طبقة النص",not t["issues"]),
        ("silence","الموسيقى معطّلة",not t["music"] and not any(x["music"] for x in t["audio"])),
    ]
    if trace["version"] == 7:
        checks.append(("screen", "تطابق العرض والقطع والمؤثر مع اللحظات", tracks(s,d)==t))
    d["checks"]=[dict(key=k,title=msg,ok=ok)for k,msg,ok in checks]
    ok=all(row["ok"] for row in d["checks"])
    d.update(status="REVIEW" if ok else "NEEDS_FIX",
             reason="راجع الدلالة والتوقيت المقترح قبل الاعتماد." if ok else "تحتاج اللوحات إلى إعادة نقد بعد التعديل.")
    return d


def edited(s,d):
    """Owner edits stay local and expire the model review until replanned."""
    for c,mark in zip(d["boards"],d["cast"],strict=True):
        beats=d["moments"][c["id"]]
        weights=[m["to"]-m["from"] for m in beats]
        if c["duration"] < 100*len(beats):
            raise ValueError("لا تكفي المدة للحظات اللوحة.")
        start=c["clock"][0]
        for m,width in zip(beats,allocate(c["duration"],weights)):
            if width<1:
                raise ValueError("المدة قصيرة.")
            if "motion_at" in m:
                if width < 100:
                    raise ValueError("اللحظة أقصر من 100 مللي ثانية.")
                for key in ("motion_at", "fx_at"):
                    if m[key] >= 0:
                        m[key]=min(width-1,round(width*m[key]/(m["to"]-m["from"])))
            m.update({"from":start,"to":start+width})
            start+=width
        mark.update(onset_ms=c["clock"][0],release_ms=c["clock"][1])
        spoken_ms=sum(m["to"]-m["from"] for m in beats if m["text"])
        mark["performance"].update(rate=round(len(c["text"].split())*60000/max(1,spoken_ms)),
                                  silence_ms=sum(m["to"]-m["from"] for m in beats if not m["text"]))
    d["timeline"]=tracks(s,d)
    d["model_pass"]["accepted"]=False
    return d
