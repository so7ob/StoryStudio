"""A01 production workflow. Only the selected Astra session takes artistic decisions."""
import hashlib
from contextlib import nullcontext
from . import v7
from .v7_contract import RULES7
import json
from copy import deepcopy

from .astra import Blocked, MODEL, EFFORT, NAME, PROVIDER, check, validate_answer
from .astra_contract import (
    AXES, COMPARE, COMPARE_PROMPT, CRITIC, CRITIC_PROMPT, DISCOVER, DISCOVER_PROMPT,
    DRAFT, DRAFT_PROMPT, PATCH, PATCH_PROMPT, RULES,
)
from .astra_review import exploration, selection, alignment, review, patched
from .concepts import COUNTS, CRITERIA, RECIPES
from .performance import REFERENCE

BATCH=12
REVIEW_BATCH=40


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def context_for(s):
    b,i=s["brief"],s["info"]
    return dict(
        brief={k:v for k,v in b.items() if k not in ("measurement","reference_link")},
        parts=[x["text"] for x in i["reading"]["parts"]],
        estimate={k:i["estimates"][k] for k in ("seconds_range","panels")},
        rate=i["estimates"]["words_per_minute"],
        counts=list(COUNTS["single" if b["freedom"]<=1 else b["exploration_mode"]]),
        criteria=list(CRITERIA),axes=AXES,
        methods={str(n):x[0] for n,x in enumerate(RECIPES,1)},
        guidance=i.get("applied_practices",[]), reference=REFERENCE,
        corrections=i.get("corrections",[]), patterns=i.get("patterns",{}),
        owner_revision=i.get("owner_revision",{}),
    )


def drive(ctx, ask):
    """Same decision contract for generation and immutable transcript replay."""
    b=ctx["brief"]
    cap=b["max_local_calls"]
    mandatory=bool(b["retries"])
    check(cap>=4+2*mandatory,"ارفع سقف طلبات Astra إلى ستة على الأقل لدورة التحسين.")
    read=ask("discover","فهم القصة وتطوير البدائل",DISCOVER_PROMPT,ctx,DISCOVER,
             lambda x:exploration(x,ctx["counts"],b["method_code"]),
             segments=[str(j+1) for j in range(len(ctx["parts"]))])
    choice=ask("compare","المفاضلة وتصميم تتابع المشاهد",COMPARE_PROMPT,
               dict(source=ctx,reading=read),COMPARE,lambda x:selection(x,ctx,read))
    beats=choice["beats"]
    n=len(beats)
    nb=(n+BATCH-1)//BATCH
    nr=(n+REVIEW_BATCH-1)//REVIEW_BATCH
    check(cap>=2+nb+nr+mandatory*(1+nr),
          f"سقف الطلبات لا يغطي {n} لوحة مع النقد والتحسين. ارفع السقف قبل إعادة التخطيط.")
    scenes=[]
    design={k:v for k,v in read.items() if k not in ("ideas","developed")}
    design["treatment"]=next(x for x in read["developed"] if x["code"]==choice["selected"])
    design.update({k:v for k,v in choice.items() if k!="finalists"})
    base=dict(source=ctx,design=design)

    def count(answer):
        check(len(answer["boards"])==len(indexes),"أعد عدد اللوحات المطلوبة في هذه الدفعة.")
    for off in range(0,n,BATCH):
        indexes=list(range(off+1,min(n,off+BATCH)+1))
        response=ask("direct",f"إخراج اللوحات {indexes[0]} إلى {indexes[-1]} من {n}",DRAFT_PROMPT,
                     dict(**base,indexes=indexes,previous=scenes[-2:]),DRAFT,count,
                     panels=[f"B{j:03}" for j in indexes])
        scenes.extend(response["boards"])
    rounds=[]
    for iteration in range(b["retries"]+1):
        faults=alignment(ctx,choice,scenes)
        required={x["index"] for x in faults}
        critiques=[]
        for off in range(0,n,REVIEW_BATCH):
            group=scenes[off:off+REVIEW_BATCH]
            indexes=list(range(off+1,off+len(group)+1))
            def validate(r):
                changes=review(r,group,off)
                if not iteration and mandatory and not off:
                    check(changes,"حدّد تحسينًا فعليًا في أول جولة.")
            critique=ask("critic",f"نقد المشاهد ومطابقة الدلالة · الجولة {iteration+1}",
                         CRITIC_PROMPT,dict(**base,iteration=iteration,indexes=indexes,
                         boards=group,previous=scenes[max(0,off-1):off],following=scenes[off+len(group):off+len(group)+1],
                         faults=faults,prior=rounds[-1:] if iteration else []),
                         CRITIC,validate)
            required.update(review(critique,group,off))
            critiques.append(critique)
        report=dict(pass_number=iteration+1,boards_hash=digest(scenes),
                    findings=critiques,issues=faults,required=sorted(required),changes=[])
        rounds.append(report)
        if not required:
            break
        if iteration==b["retries"]:
            break
        for pos in range(0,len(required),BATCH):
            todo=sorted(required)[pos:pos+BATCH]
            response=ask("refine",f"تحسين المعالجة · الجولة {iteration+1}",PATCH_PROMPT,
                         dict(**base,required=todo,boards=scenes,critique=report,
                              direction_rules=DRAFT_PROMPT),
                         PATCH,lambda r:patched(r,scenes,todo))
            scenes=patched(response,scenes,todo)
            report["changes"].extend(dict(index=x["index"],reason=x["reason"]) for x in response["changes"])
    check(not rounds[-1]["required"],"بقيت مشكلات بعد المراجعة. راجع النقد وسقف التحسين ثم أعد التخطيط.")
    return dict(read=read,choice=choice,shots=scenes,rounds=rounds)


def run(manager,state,stamp,event):
    from .astra_render import project
    info=state["info"]
    context=v7.prepare(context_for(state))
    rows=info["inference"]
    started=stamp()

    def current():
        x=manager.current
        return x and x["id"]==state["id"] and x["version"]==state["version"] and x["status"]=="RUNNING"

    def announce(message):
        with manager.lock:
            check(current(),"تغيّرت الخطة أثناء المعالجة.")
            progress=deepcopy(manager.current)
            event(progress,message)
            progress["info"]["inference"]=deepcopy(rows)
            manager.save(progress)
            state["sequence"]=progress["sequence"]
            state["events"]=deepcopy(progress["events"])

    def ask(phase,task,prompt,data,schema,validate,**scope):
        for attempt in range(2):
            check(len(rows)<state["brief"]["max_local_calls"],"بلغت سقف الطلبات قبل اكتمال النقد. لم تُعتمد النتيجة.")
            announce(f"Astra · {task}" + (" · تصحيح بنية الإجابة" if attempt else ""))
            body=prompt+RULES7
            row=dict(name=NAME,model=MODEL,reasoning_effort=EFFORT,provider=client.provider,
                     phase=phase,task=task,start=stamp(),accepted=False,attempt=attempt,
                     input_sha256=digest([body,data,schema]),usage={},error="",**scope)
            rows.append(row)
            try:
                with (manager.advisor() if scope.get("isolated") else nullcontext(client)) as engine:
                    check(engine.name == NAME and engine.provider == client.provider)
                    result=engine.ask(body,data,schema)
                    if client.provider == PROVIDER:
                        receipt=deepcopy(engine.receipt)
                if client.provider==PROVIDER:
                    if scope.get("isolated"):
                        check(receipt["thread_id"] not in {x["receipt"]["thread_id"] for x in rows[:-1]},
                              "لم تُعزل جلسة المفاضلة أو النقد.")
                    else:
                        check(receipt["thread_id"] == client.session["thread_id"])
                    check(receipt["turn_id"] not in {x["receipt"]["turn_id"] for x in rows[:-1]})
                    check(receipt and receipt["turn_id"] and receipt["status"]=="completed")
                    row.update(receipt=receipt,usage=receipt["usage"])
                row.update(reply=result,answer_sha256=digest(result))
                try:
                    validate_answer(schema,result)
                    validate(result)
                except Blocked as bad:
                    if hasattr(bad, "detail"):
                        row["diagnostic"] = dict(bad.detail, agent="A01", stage=phase,
                                                 repairable=not attempt and bool(state["brief"]["retries"]))
                    if attempt or not state["brief"]["retries"]:
                        raise
                    row["error"]="contract"
                    data=dict(original=data,fix=str(bad))
                    continue
                row["accepted"]=True
                return result
            except Exception as exc:
                row["error"]=type(exc).__name__
                raise
            finally:
                row["finish"]=stamp()

    with manager.advisor() as client:
        check(client.name==NAME)
        result=v7.drive(context,ask)
    project(state,context,result,started,stamp())
    with manager.lock:
        if current():
            event(state,"اكتملت القراءة والمفاضلة والإخراج والنقد. راجع النسخة مع دليل كل لوحة.")
            manager.finish(state,drafted=True)


def replay(info):
    """Prove continuity, complete per-board critique, patch application and a clean last round."""
    trace=info["creative"]
    modern = trace["version"] == 7
    rules = RULES7 if modern else RULES
    rows=iter(info["inference"])
    def ask(phase,task,prompt,data,schema,validate,**scope):
        for attempt in range(2):
            row=next(rows,None)
            check(row and row["phase"]==phase and row["attempt"]==attempt
                  and row["task"] == task
                  and all(row[k]==v for k,v in scope.items())
                  and row["input_sha256"]==digest([prompt+rules,data,schema])
                  and row["answer_sha256"]==digest(row["reply"]),"سجل طلبات الإخراج غير مطابق.")
            try:
                validate_answer(schema,row["reply"])
                validate(row["reply"])
            except Blocked as bad:
                check(not row["accepted"] and row["error"]=="contract" and not attempt
                      and trace["context"]["brief"]["retries"])
                # Before field diagnostics the public error itself was part of the next digest.
                fix = str(bad) if "diagnostic" in row else getattr(bad, "legacy", None) or str(bad)
                data=dict(original=data,fix=fix)
                continue
            check(row["accepted"] and not row["error"])
            return row["reply"]
    check(len(info["inference"]) <= trace["context"]["brief"]["max_local_calls"]
          and [p["text"] for p in info["reading"]["parts"]] == trace["context"]["parts"],
          "سقف الطلبات أو النص لا يطابق المحضر.")
    result=(v7.drive if modern else drive)(trace["context"],ask)
    check(next(rows,None) is None and digest(result)==digest(trace["result"]),
          "تغيّر سجل المفاضلة أو النقد أو التحسين.")
    return result
