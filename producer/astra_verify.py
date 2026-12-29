"""Explicit diagnostics. Never choose a demo plan as evidence of a fresh model run."""
import json
import secrets
import sys
import tempfile
import time
from pathlib import Path

from .astra import Astra, Blocked, EFFORT, MODEL, PROVIDER, check
from .manager import Manager, plan_digest


def verify(plan):
    check(plan.get("status") in ("WAITING_USER", "ARCHIVED") and not plan.get("demo")
          and plan.get("digest") and plan["digest"] == plan_digest(plan),
          "الخطة غير مكتملة أو تغيّرت أو تخص مثالًا محفوظًا.")
    info = plan["info"]
    rows = info.get("inference", [])
    cards = info.get("director", {}).get("boards", [])
    revision=info.get("planning_revision")
    v6=revision in (6,7)
    check(v6 or not (info.get("creative") or info.get("director", {}).get("revision") in (6,7)),
          "إصدار الخطة لا يطابق سجل الإخراج.")
    if v6:
        from .astra_story import replay
        from .astra_render import inspect_creative
        from copy import deepcopy
        replay(info)
        d=info["director"]
        check(d["revision"]==info["creative"]["version"]==revision and d["status"]=="REVIEW"
              and inspect_creative(plan,deepcopy(d))["status"]=="REVIEW"
              and {k:v for k,v in plan["brief"].items() if k not in ("measurement","reference_link")}
                  == info["creative"]["context"]["brief"],
              "تغيّرت الخطة بعد النقد. أعد التخطيط.")
    check(info.get("astra") and cards and (v6 or len(rows) == 1 + (len(cards) + 9) // 10),
          "لا يتضمن هذا السجل قراءة كاملة وكادرات عبر Astra.")
    check(rows[0].get("segments") == [str(i + 1) for i in range(len(info["reading"]["parts"]))],
          "لم تغطِّ القراءة النص كاملًا.")
    seen, threads, turns = [], set(), set()
    evidence = []
    for j, row in enumerate(rows):
        r = row.get("receipt", {})
        check(row.get("provider") == PROVIDER and (row.get("accepted") is True or (v6 and row.get("error")=="contract"))
              and row.get("model") == r.get("model") == r.get("requested_model") == MODEL
              and row.get("reasoning_effort") == r.get("reasoning_effort") == r.get("requested_effort") == EFFORT
              and r.get("provider") == "openai" and r.get("auth") == "chatgpt"
              and r.get("thread_id") and r.get("turn_id") and r.get("status") == "completed"
              and r.get("rerouted") is False and row.get("input_sha256") and row.get("answer_sha256"),
              "لا يوجد إثبات تشغيل متطابق من جلسة Codex لهذه الخطة.")
        isolated = revision == 7 and row["phase"] in ("jury", "counter", "critic")
        if not j:
            primary = r["thread_id"]
        check(bool(row.get("isolated")) == isolated and
              (r["thread_id"] not in threads if isolated else r["thread_id"] == primary),
              "فشل التحقق من عزل جلسات التحكيم والنقد.")
        threads.add(r["thread_id"])
        turns.add(r["turn_id"])
        if j and (not v6 or (row["phase"]=="direct" and row["accepted"]
                            and (revision != 7 or row["generation"] ==
                                 info["creative"]["result"]["rounds"][-1]["generation"]))):
            seen.extend(row["panels"])
        evidence.append({
            "phase": row.get("phase"), "accepted": row["accepted"],
            "task": row["task"], "thread_id": r["thread_id"], "turn_id": r["turn_id"], "status": r["status"],
            "usage": r.get("usage") or None, "answer_sha256": row["answer_sha256"],
        })
    check(len(turns) == len(rows) and seen == [c["id"] for c in cards],
          "اختلاف في معرّفات الجلسات أو تغطية اللوحات.")
    return dict(
        model=MODEL, reasoning_effort=EFFORT, provider=PROVIDER, rerouted=False,
        thread_id=primary, thread_count=len(threads), revision=revision, plan_id=plan["id"], plan_version=plan["version"],
        updated=plan["updated"], board_count=len(cards), board_review=info["director"]["status"],
        calls=evidence,
        **(dict(rhythm=[x["metrics"] for x in info["creative"]["result"]["rounds"]],
                strategies=[x["strategy"] for x in info["creative"]["result"]["rounds"]]) if revision==7 else {}),
    )


def live():
    # Same web Manager, same production transport and schema, different temporary worktree.
    with tempfile.TemporaryDirectory(prefix="story-astra-probe-") as home:
        m = Manager(Path(home))
        brief = {
            "topic": "جرس النافذة " + secrets.token_hex(5),
            "idea": "سمعت مريم رنينًا خلف النافذة المغلقة. اقتربت مريم من الزجاج. رأت عصفورًا يشد خيط الجرس.",
            "goal": "من الحيرة إلى الفهم", "categories": ["fiction"], "mode": "joint",
            "max_local_calls": 12, "exploration_mode": "fast",
        }
        s = m.command(dict(action="create", brief=brief))["current"]
        deadline = time.monotonic() + 1800
        while s["status"] == "RUNNING":
            check(time.monotonic() < deadline, "انتهت مهلة التشغيل الحي.")
            time.sleep(0.2)
            s = m.snapshot()["current"]
        check(s["status"] == "WAITING_USER", s["events"][-1]["text"])
        return verify(s)


def trilogy(work):
    """Create three independent plans in a private run folder, in sequence."""
    from .trilogy import NAMES, briefs

    root = work / "astra-trials" / secrets.token_hex(8)
    root.mkdir(mode=0o700, parents=True)
    print(f"A01 · {root}", file=sys.stderr, flush=True)
    reports = {}
    for key, brief in briefs():
        print(f"A01 · {NAMES[key]} · ChatGPT", file=sys.stderr, flush=True)
        m = Manager(root / key)
        plan = m.command(dict(action="create", brief=brief))["current"]
        deadline = time.monotonic() + 7200
        sequence = None
        while plan["status"] == "RUNNING":
            if sequence != plan["sequence"]:
                print(plan["events"][-1]["text"], file=sys.stderr, flush=True)
                sequence = plan["sequence"]
            check(time.monotonic() < deadline, "انتهت مهلة القصة.")
            time.sleep(0.4)
            plan = m.snapshot()["current"]
        check(plan["status"] == "WAITING_USER", plan["events"][-1]["text"])
        saved = m.read(plan["id"])
        proof = verify(saved)
        check(not any(saved[k] for k in ("approved", "plan_approved", "exported", "handoff"))
              and not any(step["dispatched"] for step in saved["steps"])
              and proof["revision"] == 7
              and all(not {c[k] for c in proof["calls"]} & {c[k] for r in reports.values() for c in r["calls"]}
                      for k in ("thread_id", "turn_id"))
              and [r["phase"] for r in proof["calls"] if r["accepted"]][:4] == ["discover", "jury", "counter", "compare"]
              and {"refine", "rebuild"} & {r["phase"] for r in proof["calls"] if r["accepted"]},
              "لم يثبت استقلال الجلسات أو اكتمال دورة الإخراج ومراجعة المالك.")
        reports[key] = dict(proof, path=str(m.path(plan["id"])), title=saved["info"]["astra"]["title"])
    report = dict(result="PASS_TRILOGY", directory=str(root), stories=reports)
    (root / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    return report


def diagnostic(kind, work):
    try:
        if kind == "preflight":
            with Astra() as client:
                result = dict(result="PREFLIGHT_ONLY", **client.session, calls=[])
        elif kind == "trilogy":
            result = trilogy(work)
        elif kind == "live":
            print("A01 · اختبار حي بقصة قصيرة مؤقتة عبر حساب ChatGPT", file=sys.stderr, flush=True)
            result = dict(result="PASS_LIVE", **live())
        else:
            files = [p for p in work.glob("a01_*/producer/plan.json") if p.is_file()
                     and not any(k.is_symlink() for k in (p, p.parent, p.parent.parent))]
            check(files, "لا توجد خطة في مجلد العمل. شغّل قصة من الواجهة أولًا.")
            path = max(files, key=lambda p: p.stat().st_mtime_ns)
            plan = json.loads(path.read_text(encoding="utf8"))
            check(plan.get("id") == path.parents[1].name)
            result = dict(result="PASS_SAVED", **verify(plan))
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except Exception as exc:
        message = str(exc) if isinstance(exc, Blocked) else type(exc).__name__
        print(json.dumps({"result": "BLOCKED", "reason": message}, ensure_ascii=False))
        return 2
