"""D16. Assess independently supplied observations. Missing evidence never earns points."""

from math import isfinite

WEIGHTS = {
    "facts": 12,
    "plot": 10,
    "suspense": 8,
    "language": 5,
    "image_text": 15,
    "art": 10,
    "continuity": 8,
    "host": 7,
    "voice": 8,
    "bubbles": 5,
    "editing": 7,
    "overall": 5,
}
THRESHOLDS = {
    "explore": 65,
    "draft": 75,
    "standard": 85,
    "professional": 90,
    "excellent": 95,
}
GATES = [
    "الطلب",
    "المصادر",
    "الحبكة",
    "النص",
    "الهوية",
    "الإخراج",
    "العينة",
    "التسجيل",
    "اللوحات",
    "الفقاعات",
    "المونتاج",
    "المشاهدة النهائية",
]


def pilot_check(expected, revision, report):
    """Planning helper only. The caller must authenticate A11 and verify its evidence."""

    def measured(value):
        return type(value) in (int, float) and 0 <= value <= 100 and isfinite(value)

    def complete(obj):
        return (
            isinstance(obj, dict)
            and isinstance(obj.get("evidence"), str)
            and obj["evidence"].strip()
        )

    if (
        not expected
        or len(set(expected)) != len(expected)
        or not complete(report)
        or not revision
        or report.get("revision") != revision
        or report.get("reviewer") != "A11"
    ):
        return {"status": "HELD", "reason": "المراجعة المستقلة أو نسختها غير مكتملة."}
    scores, scenes, issues = (report.get(k) for k in ("scores", "scenes", "issues"))
    if (
        not isinstance(scores, dict)
        or set(scores) != set(WEIGHTS)
        or not all(map(measured, scores.values()))
        or not isinstance(scenes, dict)
        or set(scenes) != set(expected)
        or any(not complete(x) or not measured(x.get("score")) for x in scenes.values())
        or not isinstance(issues, list)
        or any(x not in ("P0", "P1", "P2", "P3", "P4", "P5") for x in issues)
    ):
        return {"status": "HELD", "reason": "تغطية المراجعة ناقصة أو غير صالحة."}
    total = sum(scores[k] * v for k, v in WEIGHTS.items()) / 100
    lowest = min(x["score"] for x in scenes.values())
    blocked = bool({"P0", "P1"}.intersection(issues))
    passed = total >= THRESHOLDS["excellent"] and lowest >= 90 and not blocked
    return {
        "status": "PASS" if passed else "REVISION_REQUIRED",
        "weighted": total,
        "lowest": lowest,
        "blocking": blocked,
    }
