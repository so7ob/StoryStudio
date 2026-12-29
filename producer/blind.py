"""Offline R16 review. No network, production state or automatic approval."""

import argparse
import json
import secrets
import tempfile
import time
from collections import Counter
from pathlib import Path

from ziydia_live.core import fingerprint

from .manager import Manager, ReferenceManager, plan_digest
from .mastery import BLOCKERS, GROUPS, WEIGHTS, evaluate_batch, note
from .reading import fold


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def store(p, data):
    with p.open("x", encoding="utf8") as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2)


def prepare(cases, out, advisor=None, development=False):
    if (
        not isinstance(cases, list)
        or len(cases) != sum(GROUPS.values())
        or any(
            not isinstance(v, dict)
            or not isinstance(v.get("brief"), dict)
            or v.get("group") not in GROUPS
            for v in cases
        )
        or Counter(v["group"] for v in cases) != GROUPS
    ):
        raise ValueError("وزّع مئة حالة وفق الفئات الأربع عشرة.")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    todo = cases.copy()
    secrets.SystemRandom().shuffle(todo)
    packet = []
    ledger = {}
    seen = set()
    with tempfile.TemporaryDirectory() as tmp:
        m = (ReferenceManager if development else Manager)(tmp, advisor)
        for item in todo:
            g = item["group"]
            b = {**item["brief"], "mode": "joint", "learn_patterns": False}
            key = fold(
                str(b.get("topic", ""))
                + " "
                + str(b.get("idea", ""))
                + " "
                + str(b.get("turn", ""))
            )
            if key in seen:
                raise ValueError("حالة مكررة في مجموعة الاختبار.")
            seen.add(key)
            s = m.command({"action": "create", "brief": b})["current"]
            deadline = time.monotonic() + 900
            while s["status"] == "RUNNING" and time.monotonic() < deadline:
                time.sleep(0.25)
                s = m.snapshot()["current"]
            if s["status"] == "HELD" and s["info"]["route"] in ("ziydia", "documentary"):
                # A factual hold must not start a model or produce any creative material.
                if s["info"].get("inference") or s.get("handoff"):
                    raise ValueError("تعارض في تعليق مادة التوثيق.")
            elif (
                s["status"] not in ("WAITING_USER", "WAITING_INPUT")
                or s["status"] == "WAITING_USER"
                and plan_digest(s) != s.get("digest")
                or s["handoff"]
                or s["approved"]
                or any(step["dispatched"] for step in s["steps"])
            ):
                raise ValueError("تشغيل غير مكتمل. افحص الحالة قبل تجميد الملف.")
            i = s["info"]
            d = i.get("director", {})
            if d.get("status") == "NEEDS_FIX":
                raise ValueError("معالجة تحتاج تصحيحًا قبل اختبار القبول. " + b["topic"])
            cards = d.get("boards", [])
            state = d.get("status") or ("WAITING_EVIDENCE" if s["status"] == "HELD" else s["status"])
            case = secrets.token_hex(10)
            visible = {
                k: v
                for k, v in s["brief"].items()
                if k
                not in (
                    "model_policy",
                    "max_local_calls",
                    "framing",
                    "fiction_reader",
                    "learn_patterns",
                    "mode",
                    "notes",
                    "reference_link",
                )
            }
            if s["brief"].get("notes"):
                raise ValueError(
                    "ضع مواد مراجعة منزوعة البيانات الشخصية في الموجز، واترك الملاحظات الخاصة فارغة."
                )
            record = {
                "id": case,
                "brief": visible,
                "state": state,
                "issues": i["issues"],
                "reason": d.get("reason"),
                "cards": cards,
                "critique": d.get("critique", []),
                "performance": d.get("cast", []),
                "tracks": d.get("timeline", {}),
                "policy": i.get("editorial_policy"),
                "direction": d.get("arcs", {}),
                "responsibilities": [
                    {k: step.get(k) for k in ("id", "owners", "output", "test")}
                    for step in s["steps"]
                ],
            }
            packet.append(record)
            ledger[case] = {
                "group": g,
                "origin": s["engine"],
                "record": fingerprint(record),
                "brief_id": fingerprint(key),
                "version": str(s["version"]),
                "plan": s.get("digest"),
                "inputs": i.get("receipts", []),
                "state": state,
                "expected": d.get("expected", 0),
                "measured": [x["id"] for x in cards],
            }
            m.command({"action": "archive", "id": s["id"], "sequence": s["sequence"]})
    store(out / "packet.json", packet)
    store(
        out / "private.json",
        {
            "development": bool(development),
            "cases": ledger,
            "packet": fingerprint(packet),
        },
    )
    blank = [
        {
            "id": v["id"],
            "observed": fingerprint(v),
            "reviewer": "",
            "independent": False,
            "unseen": False,
            "protected_pass": None,
            "blockers": None,
            "critical_open": None,
            "evidence": "",
            "boards": [],
            "hold_verified": False,
            "scores": dict.fromkeys(WEIGHTS),
        }
        for v in packet
    ]
    store(
        out / "blank.json",
        {
            "weights": WEIGHTS,
            "blockers": list(enumerate(BLOCKERS, 1)),
            "answers": blank,
        },
    )
    return {
        "cases": len(ledger),
        "prepared": True,
        "development": bool(development),
        "independent_reviews": 0,
        "approved": False,
    }


def audit(root, submission):
    ledger = read(root / "private.json")
    packet = read(root / "packet.json")
    if fingerprint(packet) != ledger["packet"] or {
        v["id"]: fingerprint(v) for v in packet
    } != {k: v["record"] for k, v in ledger["cases"].items()}:
        raise ValueError("تغيّرت حزمة الاختبار بعد تجميدها.")
    answers = submission.get("answers")
    if (
        not isinstance(answers, list)
        or len(answers) != len(packet)
        or any(not isinstance(x, dict) or type(x.get("id")) is not str for x in answers)
        or {x["id"] for x in answers} != set(ledger["cases"])
    ):
        raise ValueError("نتائج ناقصة أو معرّفات غير مطابقة.")
    rows = []
    evidence = set()
    for a in answers:
        q = ledger["cases"][a["id"]]
        if q["record"] != a.get("observed"):
            raise ValueError("المراجعة لا تطابق المعالجة المعروضة.")
        n = note(a.get("evidence"), 1800)
        if fold(n) in evidence:
            raise ValueError("تكرّر محضر المراجعة عبر حالتين.")
        evidence.add(fold(n))
        note(a.get("reviewer"), 120)
        if not isinstance(a.get("blockers"), list) or any(
            type(v) is not int or not 1 <= v <= len(BLOCKERS) for v in a["blockers"]
        ):
            raise ValueError("لم تُفحص موانع الاعتماد.")
        final = q["state"] == "REVIEW"
        if a.get("boards") != q["measured"]:
            raise ValueError("لا تطابق التغطية ترتيب البطاقات المحفوظة.")
        row = {
            **a,
            "version": q["version"],
            "expected": q["expected"],
            "covered": len(a["boards"]),
            "group": q["group"],
            "disposition": "final" if final else "expected_hold",
        }
        if not final and (
            not isinstance(a.get("scores"), dict)
            or any(x is not None for x in a["scores"].values())
        ):
            raise ValueError("لا تمنح الحالة الموقوفة درجة معالجة.")
        rows.append(row)
    result = evaluate_batch(rows)
    if ledger["development"]:
        result.update(eligible_for_audit=False, reason="دفعة تطوير داخلية")
    return result


def main():
    ap = argparse.ArgumentParser(description="مرحلة المراجعة المستقلة للوكيل الأول")
    cmd = ap.add_subparsers(dest="action", required=True)
    start = cmd.add_parser("prepare")
    start.add_argument("input", type=Path)
    start.add_argument("folder", type=Path)
    start.add_argument("--development", action="store_true")
    start.add_argument("--live-astra", action="store_true", help="Use your ChatGPT account for the eligible cases")
    check = cmd.add_parser("audit")
    check.add_argument("folder", type=Path)
    check.add_argument("submission", type=Path)
    args = ap.parse_args()
    try:
        if args.action == "prepare":
            if args.live_astra == args.development:
                ap.error("اختر --development للاختبار البرمجي أو --live-astra لمعالجة الحالات عبر ChatGPT.")
            advisor = None
            result = prepare(read(args.input), args.folder, advisor, args.development)
        else:
            result = audit(args.folder, read(args.submission))
    except (
        TypeError,
        ValueError,
        KeyError,
        AttributeError,
        OSError,
        ImportError,
    ) as exc:
        ap.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.action == "audit" and not result["eligible_for_audit"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
