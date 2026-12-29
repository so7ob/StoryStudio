"""A01 V7. The program checks constraints. Model turns own the artistic choices."""
from copy import deepcopy
from hashlib import sha256

from .astra import check
from .astra_contract import DISCOVER, COMPARE
from .astra_review import exploration, selection, alignment, review, patched, line, duration
from .v7_contract import (DISCOVER7, JURY, VOTE, COMPARE7, DIRECT7, DRAFT7,
                          CRITIQUE7, CRITIC7, PATCH7, PATCH_PROMPT7)

GUIDE = {
    "identity": "حكواتي يمني بشال نيلي وثوب فاتح. غيّر الحركة والدور مع ثبات الشخصية.",
    "examples": [
        "جريج ٤. المال في جهتين وشارة تقابل مرئية قبل شرح الفرق.",
        "جريج ١٥–١٦. حركة الإنصات وأثر الطريق قبل ظهور صاحبه.",
        "جريج ٥٨–٦٢. السكون ثم تفصيل اليد ثم السؤال والجواب وأثره.",
    ],
    "density": "٦٨٢ كلمة في نحو ٣١٠٫٦ ثانية شاملة الوقفات. قارن دون فرض مدة.",
    "host": "٣٥ يمينًا و٣٥ يسارًا وواحد وسطًا؛ وزّع بحسب البؤرة لا بحسب التناوب الآلي.",
}

def prepare(ctx):
    ctx = deepcopy(ctx)
    ctx["revision"] = 7
    ctx["guide"] = GUIDE
    b = ctx["brief"]
    if b["panel_mode"] == "auto":
        ctx["estimate"].pop("panels", None)
    if b["duration_mode"] == "auto" and not b["audio_seconds"]:
        ctx["estimate"].pop("seconds_range", None)
    return ctx


def ballot(ctx, read, reverse=False):
    ideas = {x["code"]: x["idea"] for x in read["ideas"]}
    seed = str(ctx["parts"]) + "|A01V7|"
    def key(item):
        return sha256((seed + item["middle"]).encode()).hexdigest()
    order = sorted(read["developed"], key=key, reverse=reverse)
    mapping = {101 + j: item["code"] for j, item in enumerate(order)}
    locked = ctx["brief"]["method_code"]
    masked = [dict(item, code=k, idea=ideas[mapping[k]]) for k, item in zip(mapping, order)]
    brief = {k: v for k, v in ctx["brief"].items() if k != "method_code"}
    data = dict(brief=brief, parts=ctx["parts"], guide=ctx["guide"], candidates=masked,
                criteria=ctx["criteria"], count=ctx["counts"][2],
                locked=next((k for k, v in mapping.items() if v == locked), 0))
    return data, mapping


def unmask(vote, mapping, data):
    codes = {v["code"] for v in vote["finalists"]}
    check(len(codes) == len(vote["finalists"]) == data["count"] and codes <= mapping.keys()
          and vote["selected"] in codes and (not data["locked"] or vote["selected"] == data["locked"])
          and all(len(v["ratings"]) == len(data["criteria"]) and all(1 <= x <= 5 for x in v["ratings"])
                  for v in vote["finalists"]), "أعد التصويت بالأكواد المجهلة حصراً والتزم بالمعايير.")
    return dict(vote, selected=mapping[vote["selected"]],
                finalists=[dict(v, code=mapping[v["code"]]) for v in vote["finalists"]])


def drive(ctx, ask):
    from .astra_story import digest, BATCH, REVIEW_BATCH
    from .v7_timing import validate_frame, metrics
    b = ctx["brief"]
    mandatory = bool(b["retries"])
    check(b["max_local_calls"] >= 6 + 2*mandatory, "السقف الأدنى ستة طلبات، وثمانية مع التحسين.")
    read = ask("discover", "الفهم واستكشاف البدائل", DISCOVER7, ctx, DISCOVER,
               lambda r: exploration(r, ctx["counts"], b["method_code"]),
               segments=[str(j+1) for j in range(len(ctx["parts"]))])
    juries = []
    for reverse, phase in enumerate(("jury", "counter")):
        data, mapping = ballot(ctx, read, bool(reverse))
        vote = ask(phase, f"مفاضلة مجهّلة · {reverse+1}", JURY, data, VOTE,
                   lambda x: unmask(x, mapping, data), isolated=True)
        juries.append(unmask(vote, mapping, data))

    def plan(prior=None):
        def validate(value):
            selection(value, ctx, read)
            if not prior:
                check(value["selected"] in [v["selected"] for v in juries],
                      "اختر من الفائزين وعلل القرار.")
        payload = dict(source=ctx, reading=read, juries=juries)
        if prior:
            payload["rebuild"] = prior
        return ask("rebuild" if prior else "compare",
                   "إعادة بناء التتابع" if prior else "الترجيح وتصميم التتابع",
                   COMPARE7, payload, COMPARE, validate)

    def draft(choice, generation):
        n = len(choice["beats"])
        design = {k:v for k,v in read.items() if k not in ("ideas", "developed")}
        design["treatment"] = next(x for x in read["developed"] if x["code"] == choice["selected"])
        design.update({k:v for k,v in choice.items() if k != "finalists"})
        base = dict(source=ctx, design=design)
        scenes = []
        def count(answer):
            check(len(answer["boards"]) == len(indexes), "أعد العدد المطلوب في الدفعة.")
            for x in answer["boards"]:
                validate_frame(x)
        for off in range(0, n, BATCH):
            indexes = list(range(off+1, min(n, off+BATCH)+1))
            result = ask("direct", f"إخراج اللوحات {indexes[0]} إلى {indexes[-1]} من {n}",
                         DIRECT7, dict(**base, indexes=indexes, previous=scenes[-2:]), DRAFT7,
                         count, panels=[f"B{j:03}" for j in indexes], generation=generation)
            scenes.extend(result["boards"])
        return base, scenes

    generation = 1
    choice = plan()
    base, shots = draft(choice, generation)
    rounds, snapshots = [], []
    for iteration in range(b["retries"]+1):
        snapshots.append(dict(choice=choice, shots=shots))
        faults = alignment(ctx, choice, shots)
        required = {x["index"] for x in faults}
        critiques = []
        measure = metrics(shots)
        for off in range(0, len(shots), REVIEW_BATCH):
            group = shots[off:off+REVIEW_BATCH]
            indexes = list(range(off+1, off+len(group)+1))
            must = bool(mandatory and not iteration and not off)
            def validate(r):
                changes = review(r, group, off)
                check((r["strategy"] != "keep") == bool(changes)
                      and (changes or not must)
                      and all(z["index"] in changes for z in faults if z["index"] in indexes),
                      "صحح المخالفات، وطابق استراتيجية التعديل مع قرارات النقد والتحسين.")
                check(all(len(r[k].strip()) > 5 for k in ("silent_test", "rhythm_test",
                          "blocking_test", "alternative")), "أكمل اختبارات الإخراج الأربعة.")
            critique = ask("critic", f"نقد مستقل · الجولة {iteration+1}", CRITIQUE7,
                           dict(**base, iteration=iteration, indexes=indexes, boards=group,
                                first_improvement=must, faults=faults, metrics=measure,
                                captions=[validate_frame(x) for x in group],
                                sequence=[x["visual"] for x in shots],
                                previous=shots[max(0, off-1):off], following=shots[indexes[-1]:indexes[-1]+1]),
                           CRITIC7, validate, isolated=True)
            required.update(review(critique, group, off))
            critiques.append(critique)
        rebuild = any(c["strategy"] == "rebuild" for c in critiques)
        report = dict(pass_number=iteration+1, boards_hash=digest(shots), generation=generation,
                      findings=critiques, issues=faults, metrics=measure, required=sorted(required),
                      changes=[], strategy="rebuild" if rebuild else "patch" if required else "keep")
        rounds.append(report)
        if not required:
            break
        check(iteration < b["retries"], "بقيت مشكلات بعد النقد. أعد التخطيط أو ارفع سقف التحسين.")
        if rebuild:
            generation += 1
            choice = plan(dict(choice=choice, critique=report, boards=shots))
            base, shots = draft(choice, generation)
            check(digest(shots) != report["boards_hash"], "لم يتغير التتابع بعد طلب إعادة بنائه.")
            continue

        def validate_patch(r):
            patched(r, shots, todo)
            for edit in r["changes"]:
                validate_frame(edit["board"])
        for pos in range(0, len(required), BATCH):
            todo = sorted(required)[pos:pos+BATCH]
            response = ask("refine", f"تحسين البطاقات · الجولة {iteration+1}", PATCH_PROMPT7,
                           dict(**base, required=todo, boards=shots, critique=report, direction_rules=DIRECT7),
                           PATCH7, validate_patch)
            shots = patched(response, shots, todo)
            report["changes"].extend(dict(index=x["index"], reason=x["reason"]) for x in response["changes"])
    return dict(read=read, choice=choice, shots=shots, rounds=rounds, juries=juries, snapshots=snapshots)
