"""R09, R13–R16. All records describe observations made by A01, never another agent."""

import json
from collections import Counter
from copy import deepcopy

from ziydia_live.core import fingerprint, write

from .boards import build, enrich, inspect
from .direction import direct
from .timeline import reassign

DEPICTION = [
    "لا تمثيل للذات الإلهية أو صفاتها بصورة أو صوت منسوب.",
    "لا تجسيد للأنبياء والرسل أو تقليد أصواتهم.",
    "لا تجسيد مباشر لأهل البيت.",
    "لا توحِ بملامح الشخصية المقدسة من ظل أو انعكاس.",
    "لا تخترع هيئة للملائكة أو الغيب.",
    "أبقِ الحكواتي خارج زمن الخبر.",
    "اجعل الرمز توضيحًا معلنًا لا واقعة.",
    "لا توحِ الأزياء والأماكن بنسبة تاريخية مجهولة.",
    "ميّز المروي عن صوت الناقل.",
    "لا تنطق على لسان شخصية قولًا بلا شاهد.",
    "لا تضع المنقول المعدّل في فقاعات.",
    "أوقف أي مشهد لم يجزه التدقيق المستقل.",
]
EVIDENCE = [
    "سؤال مفتوح",
    "بحث مطلوب",
    "نتيجة مرشّحة",
    "قراءة أولى",
    "فحص النسبة",
    "تحديد الطبعة",
    "قراءة مستقلة",
    "تعارض",
    "استبعاد",
    "قرار موثق",
]
CONFLICTS = [
    "مقارنة اللفظ بسياقه",
    "تمييز القائل عن الناقل",
    "ردّ الادعاء الزائد",
    "تمييز القولين",
    "القدر المشترك",
    "تعليق النقطة",
    "إحالة للمراجعة",
]


def protection(i):
    if i["route"] == "fiction":
        return {}
    faith = i["route"] == "ziydia"
    return {
        "route": i["route"],
        "status": "RESEARCH_REQUIRED",
        "url": "https://ziydia.com/search" if faith else "",
        "lookup": "موضوع القصة فقط" if faith else "مصادر بحاجة إلى تحديد",
        "submitted": False,
        "verified": [],
        "rules": DEPICTION if faith else DEPICTION[5:],
        "states": EVIDENCE,
        "state": EVIDENCE[1],
        "resolve": CONFLICTS,
        "needed": [
            "نص شاهد مطابق",
            "اسم القائل",
            "المؤلف والنسبة والطبعة",
            "الجزء والصفحة من الرأس",
            "السياق",
            "قراءة مستقلة",
            "قرار معلل",
        ],
        "gate": "لا تمثيل أو أداء أو تغيير للمنقول حتى ورود أدلة مستقلة. لم يُرسل أي استعلام أو تكليف.",
    }


def clean_pattern(s):
    d = s["info"].get("director", {})
    if (
        not s["brief"].get("learn_patterns")
        or not d.get("boards")
        or d["status"] != "REVIEW"
    ):
        return None
    # No words, subjects, names or story hashes are used for cross-story ranking.
    return {
        "technique": d["concepts"]["selected"]["code"],
        "method": s["info"]["reading"]["method"],
        "angle": s["brief"]["approach"],
        "lens": s["info"]["reading"]["lens_key"],
        "panels": len(d["boards"]),
        "edited": bool(d["edits"]),
        "feedback": len(s.get("reviews", [])),
    }


def patterns(manager):
    rows = []
    excluded = manager.root / "producer" / "pattern-exclusions.json"
    ids = (
        set(json.loads(excluded.read_text(encoding="utf8")))
        if excluded.exists()
        else set()
    )
    for old in sorted(manager.history.values(), key=lambda x: x["updated"]):
        if old["id"] in ids:
            continue
        row = clean_pattern(manager.read(old["id"]))
        if row:
            rows.append(row)
    return rows


def pattern_report(rows):
    def stats(r):
        return {
            "samples": len(r),
            "treatments": dict(Counter(v["method"] for v in r)),
            "lenses": dict(Counter(v["lens"] for v in r)),
            "edits": sum(v["edited"] for v in r),
            "comments": sum(v["feedback"] for v in r),
            "distinct": len({v["technique"] for v in r}),
        }

    return {
        "recent": [v["technique"] for v in rows[-5:]],
        "total": len(rows),
        "summary": stats(rows),
        "periods": [stats(rows[j : j + 10]) for j in range(0, len(rows) - 9, 10)],
    }


def forget(manager):
    write(
        manager.root / "producer" / "pattern-exclusions.json",
        sorted(
            set(manager.history)
            | ({manager.current["id"]} if manager.current else set())
        ),
    )


def audit(s):
    d = s["info"]["director"]
    i = s["info"]
    b = s["brief"]
    if not d["boards"]:
        return
    issues = []

    def add(condition, kind, why, repair, level="P1"):
        if condition:
            issues.append(
                {"kind": kind, "cause": why, "action": repair, "severity": level}
            )

    public = " ".join(c["text"] or c["meaning"] for c in d["boards"])
    add(
        any(
            t.strip() and t.strip() not in public
            for t in b.get("protected", "").split("|")
        ),
        "محمي",
        "عبارة محمية غير متصلة باللوحات",
        "أعد العبارة كما هي أو صحّح موضعها.",
        "P0",
    )
    add(
        bool(d["timeline"]["issues"]),
        "نص",
        "اختلاف التقسيم عن السطر",
        "أعد ضبط فواصل النص.",
    )
    if d["issues"]["ambiguity"]:
        add(
            True,
            "التباس",
            "تطابق تعبير إخراجي مع مفردة من الحل",
            "راجع الألفاظ المعلّمة في وقت العرض.",
            "P2",
        )
    add(
        any(len(c["text"].split()) > 28 for c in d["boards"]),
        "كثافة",
        "عبارة طويلة للقراءة دفعة واحدة",
        "قسّمها على فواصل المعنى أو اختبر التقسيم الآلي.",
        "P2",
    )
    add(
        bool(
            b["terms_keep"]
            and any(
                k.strip() and k.strip() not in public
                for k in b["terms_keep"].replace("،", ",").split(",")
            )
        ),
        "قاموس",
        "عبارة من قاموس التفضيل غير مستخدمة",
        "تحقق من ملاءمتها قبل إدراجها.",
        "P2",
    )
    required = b["model_policy"] == "require"
    add(
        required and i["reading"]["engine"] not in ("local_model", "astra"),
        "النموذج",
        "النموذج الذي اشترطه المالك لم يُتمّ القراءة.",
        "تحقق من جلسة Astra 6.3 Max ثم أعد التخطيط.",
    )
    add(
        required and d["model_pass"] and not d["model_pass"]["accepted"],
        "الكادرات",
        "لم يجتز اقتراح النموذج قيود التكوين.",
        "أعد التخطيط أو اختر القواعد.",
    )
    if d.get("shot_limit"):
        add(
            True,
            "الميزانية",
            d["shot_limit"]["reason"],
            "اختر التكوين بالقواعد أو عدّل السقف إذا رغبت.",
            "P2",
        )
    for c in d["checks"]:
        if not c["ok"]:
            why = c["title"] + " · " + "، ".join(d["issues"].get(c["key"], []))
            add(
                True,
                c["key"],
                why,
                d["timeline"]["conflict"]
                or "صحّح اللوحة أو توزيع المقاطع ثم أعد الاختبار.",
            )
    d["critique"] = issues
    d["consult"] = [v["label"] for v in d["authority"].values() if v["mode"] == "ask"]
    if any(x["severity"] != "P2" for x in issues):
        d.update(status="NEEDS_FIX", reason="هناك عائق يتطلب تصحيحًا قبل موافقة الخطة.")


def edit_timing(s, payload):
    d = deepcopy(s["info"]["director"])
    reassign(s, d, payload)
    return inspect(s, enrich(s, d))


def compare_rules(s):
    """Recompute from clean inputs to avoid leaking prior choices into the second path."""
    from .planning import prepare
    from .spec import intake, schedule

    b = deepcopy(s["brief"])
    b.update(fiction_reader="rules", model_policy="rules")
    i = intake(b)
    base = {
        "brief": b,
        "info": i,
        "steps": schedule(i, b["mode"]),
        "version": s["version"],
        "quality": {"target": 95},
    }
    prepare(base)
    if i["issues"]:
        return None
    direct(base, None, None)
    d = build(base)
    live = s["info"]["director"]
    return {
        "source": "قواعد محلية من الموجز الأصلي",
        "size_changes": [
            x["id"]
            for x, y in zip(d["boards"], live["boards"], strict=True)
            if x["size"] != y["size"]
        ],
        "rows": [
            {"key": k, "rules": i["reading"][k], "selected": s["info"]["reading"][k]}
            for k in ("pressure", "lens", "feeling", "preview")
        ],
        "model_accepted": bool(live["model_pass"] and live["model_pass"]["accepted"]),
    }


def execution(s):
    i = s["info"]
    d = i["director"]
    audit(s)
    i["editorial_policy"] = protection(i)
    r = i["reading"]
    if r["is_fiction"] and s["brief"]["model_policy"] == "compare" and d.get("boards"):
        d["comparison"] = compare_rules(s)
    trail = []
    for label, part in [
        ("المدخل", s["brief"]),
        ("المقاطع", r["parts"]),
        ("القراءة", r.get("advice") or {"method": r["method"]}),
        ("البدائل", d.get("concepts", {}).get("finalists")),
        ("اللوحات", d.get("boards")),
        ("الزمن", d.get("timeline")),
        ("التدقيق", d.get("checks")),
        ("قيود التوثيق", i.get("editorial_policy")),
    ]:
        if part:
            trail.append(
                {
                    "output": label,
                    "digest": fingerprint(part),
                    "version": s["version"],
                    "by": "A01",
                }
            )
    i["receipts"] = trail


def reset_review(s, was, why):
    previous = was.get("reviews", [])
    if not previous and not was["info"].get("corrections"):
        return
    before = was["info"].get("director", {})
    after = s["info"].get("director", {})
    corrections = []
    for row in previous:
        if row["decision"] != "amend":
            continue
        old = {x["id"]: x for x in before.get("boards", [])}
        new = {x["id"]: x for x in after.get("boards", [])}
        diffs = [
            key for key in row["boards"] or list(old) if old.get(key) != new.get(key)
        ]
        corrections.append(
            {
                "version": row["version"],
                "note": row["note"],
                "blockers": row["blockers"],
                "boards": diffs,
                "change": why,
                "state": "بانتظار إعادة فحص المالك",
            }
        )
    earlier = was["info"].get("corrections", [])
    if corrections or earlier:
        s["info"]["corrections"] = (earlier + corrections)[-100:]


def review_seal(s):
    return fingerprint(
        {
            "id": s["id"],
            "version": s["version"],
            "digest": s.get("digest"),
            "reviews": s.get("reviews", []),
        }
    )


def gate(s):
    """The approval of a plan cannot certify the agent, even in automatic mode."""
    d = s["info"].get("director", {})
    return bool(
        d.get("status") in ("NEEDS_FIX", "NEEDS_MATERIAL")
        and s["brief"]["idea"]
        or any(x["decision"] == "amend" for x in s.get("reviews", []))
        or d.get("boards")
        and (d.get("consult") or s["info"].get("corrections"))
        and not any(x["decision"] == "ready" for x in s.get("reviews", []))
    )
