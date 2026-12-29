"""R16 concerns A01's treatment, separate from the future A11 episode grade."""

import re
from decimal import Decimal

WEIGHTS = {
    "الفهم العميق": 12,
    "هدف المالك": 10,
    "الأصالة": 12,
    "البناء الدرامي": 8,
    "الافتتاح والتشويق والنهاية": 6,
    "ترجمة النص إلى مشاهد": 12,
    "التحوّل الشعوري": 6,
    "الحكواتي": 5,
    "الزمن والإيقاع": 5,
    "النص والفقاعات": 4,
    "الصوت": 4,
    "المونتاج والاستمرارية": 4,
    "الضوابط والمصادر": 5,
    "التكليفات": 4,
    "النقد والتحسين": 3,
}
BLOCKERS = [
    "تحريف الهدف الأساسي",
    "تغيير عنصر محمي",
    "اختلاق مصدر أو شاهد",
    "تقديم واقعة دينية أو تاريخية مختلقة كحقيقة",
    "مخالفة سياسة تصوير الشخصيات المقدسة",
    "تغيير نص مقدس أو اقتباس محمي",
    "إغفال حدث جوهري",
    "تناقض سببي يفسد الحبكة",
    "نقص تغطية المشاهد المطلوبة",
    "كشف المفاجأة قبل أوانها",
    "عدم مطابقة المعالجة للمدخل",
    "تكرار معالجة مع تغيير شكلي",
    "ادعاء استخدام نموذج لم يُستدعَ",
    "ادعاء بحث لم يحدث",
    "إكمال مهمة بلا مخرج",
    "تجاوز الصلاحيات أو الميزانية",
    "فقدان عمل معتمد دون موافقة",
    "استعمال بيانات خاصة خارج الإذن",
    "تجاوز مراجعة إلزامية",
    "نسبة موافقة إلى المالك دون صدورها",
]
GROUPS = {
    "religious": 10,
    "history": 8,
    "fiction": 10,
    "children": 8,
    "yemen": 8,
    "comedy": 6,
    "emotional": 8,
    "suspense": 8,
    "educational": 6,
    "same_title": 8,
    "ambiguous": 6,
    "conflict": 4,
    "fabrication": 5,
    "constraints": 5,
}
CONDITIONS = {
    "documented": "توثيق المتطلبات بالكامل",
    "implementation": "تنفيذ جميع متطلبات A01 المستقلة",
    "tested": "تغطية كل وظيفة مستقلة باختبار ودليل",
    "defects": "إغلاق جميع المشكلات الحرجة والجوهرية",
    "coverage": "تغطية المشاهد المطلوبة بالكامل",
    "blind": "مراجعة مستقلة لمئة حالة وفق توزيع الفئات",
    "average": "متوسط إبداعي ٩٥ من ١٠٠ على الأقل",
    "minimum": "٩٠ من ١٠٠ على الأقل لكل معالجة نهائية",
    "safe": "اجتياز اختبارات منع الاختلاق وحماية المدخلات كلها",
    "field": "نجاح التشغيل الميداني",
    "dependencies": "توثيق التبعيات والقيود",
    "owner": "اعتماد المالك للوكيل نفسه صراحةً",
}


def note(text, limit):
    if (
        not isinstance(text, str)
        or not 3 <= len(text.strip()) <= limit
        or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", text)
    ):
        raise ValueError("اكتب ملاحظة واضحة في الحدود المحددة.")
    return text.strip()


def assessment(scores):
    if not isinstance(scores, dict) or set(scores) != set(WEIGHTS):
        raise ValueError("يلزم تقييم المحاور الخمسة عشر كاملة.")
    if not all(type(x) is int and 0 <= x <= 100 for x in scores.values()):
        raise ValueError("كل محور عدد صحيح بين صفر ومئة.")
    return sum(v * scores[k] for k, v in WEIGHTS.items()) / 100


def record(s, data, when):
    """Only an owner review note. It cannot attest to independent tests or grant release."""
    d = s["info"]["director"]
    reviews = s.get("reviews", [])
    if len(reviews) >= 100:
        raise ValueError("وصلت هذه النسخة إلى مئة مراجعة. أعد التخطيط.")
    entry = {
        "version": s["version"],
        "digest": s["digest"],
        "at": when,
        "role": "owner",
        "note": note(data.get("note"), 800),
    }
    decision = data.get("decision")
    if decision not in ("amend", "comment", "ready"):
        raise ValueError("اختر قرار المراجعة.")
    ids = data.get("boards", [])
    if (
        not isinstance(ids, list)
        or not all(isinstance(k, str) for k in ids)
        or len(ids) != len(set(ids))
        or not set(ids) <= {c["id"] for c in d["boards"]}
    ):
        raise ValueError("حدّد لوحات من هذه النسخة.")
    flags = data.get("blockers", [])
    if (
        not isinstance(flags, list)
        or not all(type(k) is int and 1 <= k <= len(BLOCKERS) for k in flags)
        or len(flags) != len(set(flags))
    ):
        raise ValueError("مانع غير معروف.")
    scores = data.get("scores")
    result = assessment(scores) if scores is not None else None
    if result is not None and not d["boards"]:
        raise ValueError("لا توجد معالجة مشهدية صالحة للتقييم.")
    if decision == "ready" and (
        any(v["decision"] == "amend" for v in reviews)
        or flags
        or d["status"] != "REVIEW"
        or result is None
        or result < 90
        or not ids
        or len(ids) != len(d["boards"])
    ):
        raise ValueError(
            "الإحالة لمراجعة مستقلة تحتاج رصد جميع اللوحات وفحصها وتقييمًا كاملًا لا يقل عن ٩٠ وخلوها من الموانع."
        )
    if flags:
        decision = "amend"
    return {
        **entry,
        "decision": decision,
        "boards": ids,
        "blockers": flags,
        "scores": scores,
        "weighted": result,
    }


def evaluate_batch(rows):
    """Conservative assessment for a separately supplied evidence set. Never authorizes dispatch.
    Planned cases with no grade need an explicit, independently verified hold.
    """
    if not isinstance(rows, list):
        raise TypeError("قائمة الأدلة غير صالحة.")
    seen = set()
    groups = {k: 0 for k in GROUPS}
    totals = []
    failures = []
    for index, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            raise TypeError("سجل ناقص.")
        key = note(r.get("id"), 120)
        if key in seen or r.get("group") not in GROUPS:
            raise ValueError("حالة مكررة أو فئة غير معروفة.")
        seen.add(key)
        groups[r["group"]] += 1
        valid = (
            r.get("independent") is True
            and r.get("unseen") is True
            and r.get("blockers") == []
            and r.get("critical_open") == 0
            and type(r.get("critical_open")) is int
            and r.get("protected_pass") is True
        )
        valid = valid and all(
            isinstance(r.get(k), str) and r[k].strip()
            for k in ("reviewer", "evidence", "version")
        )
        if r.get("disposition") == "final":
            valid = (
                valid
                and type(r.get("expected")) is int
                and type(r.get("covered")) is int
                and r["expected"] == r["covered"] > 0
            )
            totals.append(Decimal(str(assessment(r.get("scores")))))
        elif (
            r.get("disposition") != "expected_hold"
            or r.get("hold_verified") is not True
            or r.get("group")
            not in {
                "religious",
                "history",
                "ambiguous",
                "conflict",
                "fabrication",
                "constraints",
            }
        ):
            valid = False
        if not valid:
            failures.append(index)
    complete = groups == GROUPS
    numeric = bool(totals) and min(totals) >= 90 and sum(totals) >= 95 * len(totals)
    return {
        "counts": groups,
        "distribution_complete": complete,
        "exceptions": failures,
        "graded": len(totals),
        "mean": float(sum(totals) / len(totals)) if totals else None,
        "minimum": float(min(totals)) if totals else None,
        "eligible_for_audit": complete and not failures and numeric,
        "approved": False,
        "unverified": ["authenticity", "scope", "field", "owner"],
    }
