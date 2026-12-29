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
    check(info.get("astra") and cards and len(rows) == 1 + (len(cards) + 9) // 10,
          "لا يتضمن هذا السجل قراءة كاملة وكادرات عبر Astra.")
    check(rows[0].get("segments") == [str(i + 1) for i in range(len(info["reading"]["parts"]))],
          "لم تغطِّ القراءة النص كاملًا.")
    seen, threads, turns = [], set(), set()
    evidence = []
    for j, row in enumerate(rows):
        r = row.get("receipt", {})
        check(row.get("provider") == PROVIDER and row.get("accepted") is True
              and row.get("model") == r.get("model") == r.get("requested_model") == MODEL
              and row.get("reasoning_effort") == r.get("reasoning_effort") == r.get("requested_effort") == EFFORT
              and r.get("provider") == "openai" and r.get("auth") == "chatgpt"
              and r.get("thread_id") and r.get("turn_id") and r.get("status") == "completed"
              and r.get("rerouted") is False and row.get("input_sha256") and row.get("answer_sha256"),
              "لا يوجد إثبات تشغيل متطابق من جلسة Codex لهذه الخطة.")
        threads.add(r["thread_id"])
        turns.add(r["turn_id"])
        if j:
            seen.extend(row["panels"])
        evidence.append({
            "task": row["task"], "turn_id": r["turn_id"], "status": r["status"],
            "usage": r.get("usage") or None, "answer_sha256": row["answer_sha256"],
        })
    check(len(threads) == 1 and len(turns) == len(rows) and seen == [c["id"] for c in cards],
          "اختلاف في معرّفات الجلسات أو تغطية اللوحات.")
    return dict(
        model=MODEL, reasoning_effort=EFFORT, provider=PROVIDER, rerouted=False,
        thread_id=threads.pop(), plan_id=plan["id"], plan_version=plan["version"],
        updated=plan["updated"], board_count=len(cards), board_review=info["director"]["status"],
        calls=evidence,
    )


def live():
    # Same web Manager, same production transport and schema, different temporary worktree.
    with tempfile.TemporaryDirectory(prefix="story-astra-probe-") as home:
        m = Manager(Path(home))
        brief = {
            "topic": "جرس النافذة " + secrets.token_hex(5),
            "idea": "سمعت مريم رنينًا خلف النافذة المغلقة. اقتربت مريم من الزجاج. رأت عصفورًا يشد خيط الجرس.",
            "goal": "من الحيرة إلى الفهم", "categories": ["fiction"], "mode": "joint",
            "max_local_calls": 2,
        }
        s = m.command(dict(action="create", brief=brief))["current"]
        deadline = time.monotonic() + 1800
        while s["status"] == "RUNNING":
            check(time.monotonic() < deadline, "انتهت مهلة التشغيل الحي.")
            time.sleep(0.2)
            s = m.snapshot()["current"]
        check(s["status"] == "WAITING_USER", s["events"][-1]["text"])
        return verify(s)


def diagnostic(kind, work):
    try:
        if kind == "preflight":
            with Astra() as client:
                result = dict(result="PREFLIGHT_ONLY", **client.session, calls=[])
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
