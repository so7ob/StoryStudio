"""A01 creative authority is scoped to one plan. Nothing here enables dispatch."""

import re

from ziydia_live.core import normalized

ASPECTS = {
    "topic": "الموضوع",
    "goal": "رسالة المالك",
    "idea": "ترتيب الأحداث",
    "lead": "الشخصيات",
    "motif": "التفصيل المحوري",
    "turn": "الحل",
    "audience": "الجمهور",
    "language": "لغة السرد",
    "style": "أسلوب السرد",
    "opening": "الافتتاح",
    "suspense": "التشويق",
    "ending": "الخاتمة",
    "perspective": "وجهة النظر",
    "approach": "المعالجة",
    "emotion": "التحول الشعوري",
    "duration": "المدة",
    "panels": "اللوحات",
    "host": "حضور الحكواتي",
    "art": "هوية الرسم",
    "composition": "التكوين",
    "motion": "الحركة",
    "voice": "الأداء",
    "bubble": "الكتابة",
    "cut": "الانتقالات",
}
AUTHORITIES = {
    "lock": "محمي",
    "enrich": "إثراء داخل الحدث",
    "ask": "استشرني قبل الاعتماد",
    "delegate": "تفويض داخل حدود الخيال",
}
LEVELS = [
    "مطابقة حرفية",
    "تنسيق",
    "توضيح",
    "إبراز بصري",
    "إيقاع متكيّف",
    "تنويع وجهة النظر",
    "استكشاف موسّع",
    "تفويض إبداعي في الخيال",
]
MODES = {
    "single": "زاوية واحدة",
    "fast": "موجز",
    "standard": "اعتيادي",
    "professional": "احترافي",
    "extended": "موسّع",
    "survey": "مسح المناهج",
    "manual": "اختيار المالك",
}
RHYTHMS = {
    "adaptive": "متكيّف",
    "still": "متأمل",
    "breath": "أنفاس الراوي",
    "fast": "متسارع",
    "slow": "متباطئ",
    "children": "للأطفال",
    "comic": "مفارقة",
    "suspense": "ترقّب",
    "memory": "استرجاع",
    "dialogue": "تبادل حوار",
    "climax": "تثبيت الذروة",
    "reveal": "كشف على مرحلتين",
    "contrast": "تقابل",
    "step": "تدرّج",
    "pause": "وقفات ممتدة",
    "equal": "نبض منتظم",
}
POLICIES = {
    "quality": "أولوية الجودة",
    "time": "اقتراح تعديل النص",
    "split": "اقتراح تقسيم",
    "hold": "إيقاف عند التعارض",
    "count": "إعادة تقدير العدد",
    "compress": "تقليل الوقفات",
}
HOSTING = {
    "adaptive": "التوزيع المتكيّف",
    "reference": "حضور مستمر كالعينة المرجعية",
    "edges": "طرفا القصة",
    "hidden": "خارج الكادر",
}
BUDGETS = {
    "auto": "المتاح محليًا",
    "rules": "قواعد فقط",
    "require": "نموذج محلي مطلوب",
    "compare": "مقارنة النموذج بالقواعد",
}
LOCKED = {"topic", "goal", "idea", "lead", "turn"}
FIELDS = {
    "emotion": ("feel_from", "feel_to"),
    "duration": (
        "duration_mode",
        "seconds",
        "audio_seconds",
        "time_min",
        "time_max",
        "tolerance",
    ),
    "panels": ("panels", "panel_mode", "panel_min", "panel_max", "density"),
    "language": ("language", "yemeni"),
    "voice": ("voice", "effects", "voice_note"),
    "host": ("host", "hosting"),
    "approach": ("approach", "method_code"),
    "bubble": ("bubble", "shape"),
    "composition": ("composition", "frame", "location_note"),
    "motion": ("motion", "motion_level"),
    "audience": ("audience", "audiences"),
}


def configure_direction(data, field, choice, number):
    values = data.get("authority", {})
    if not isinstance(values, dict) or any(
        k not in ASPECTS or not isinstance(v, str) or v not in AUTHORITIES
        for k, v in values.items()
    ):
        raise ValueError("تحكم غير معروف في صلاحيات المعالجة.")
    extra = {}
    for k in ("verbatim", "learn_patterns"):
        if type(data.get(k, False)) is not bool:
            raise ValueError("قيمة خيار غير صالحة.")
        extra[k] = data.get(k, False)
    liberty = number("freedom", 5, 0, 7)
    if liberty == 0:
        extra["verbatim"] = True
    extra.update(
        freedom=liberty,
        authority={
            k: values.get(k, "lock" if k in LOCKED else "enrich") for k in ASPECTS
        },
        protected=field("protected", 600),
        location_note=field("location_note", 150),
        voice_note=field("voice_note", 180),
        exploration_mode=choice("exploration_mode", MODES, "professional"),
        method_code=number("method_code", 0, 0, 36),
        rhythm_mode=choice("rhythm_mode", RHYTHMS, "adaptive"),
        conflict_policy=choice("conflict_policy", POLICIES, "quality"),
        hosting=choice("hosting", HOSTING, "adaptive"),
        model_policy=choice("model_policy", BUDGETS, "auto"),
        motion_level=number("motion_level", 3, 0, 7),
        max_local_calls=number("max_local_calls", 4, 1, 49),
    )
    return extra


def guard(old, b, changes=None):
    """The owner may explicitly unlock exactly the changed protected aspects."""
    previous = old["brief"]
    if "authority" not in previous:
        return

    def value(brief, k):
        return brief.get("presentation", {}).get(k, brief.get(k))

    locked = [
        k
        for k, mode in previous["authority"].items()
        if mode == "lock"
        and any(
            value(previous, x) not in (None, "") and value(previous, x) != value(b, x)
            for x in FIELDS.get(k, (k,))
        )
    ]
    if previous["protected"] != b["protected"]:
        locked.append("protected")
    if locked and (
        not isinstance(changes, list)
        or any(not isinstance(k, str) for k in changes)
        or set(changes) != set(locked)
    ):
        raise ValueError(
            "التعديل يمسّ عناصر محمية. أكّد تعديل هذه العناصر في إعدادات الصلاحيات. "
            + "، ".join(ASPECTS.get(k, "النص المحمي") for k in locked)
        )


def limits(b, i):
    if i["route"] != "fiction":
        return
    r = i["reading"]
    raw = " ".join(x["text"] for x in r["parts"])
    protected = [p.strip() for p in b["protected"].split("|") if p.strip()]
    if any(p not in raw for p in protected):
        i["issues"].append("يلزم إدراج كل عبارة محمية حرفيًا في مقطع من القصة.")
    if any(
        normalized(x) and normalized(x) in normalized(raw)
        for x in re.split("[،,]", b["terms_avoid"])
    ):
        r["preview"] = ""
        i["issues"].append(
            "يوجد تعبير مستبعد في نص المالك، عدّل النص أو الاستبعاد قبل إخراجه."
        )
    if b["exploration_mode"] == "manual" and not b["method_code"]:
        i["issues"].append("حدّد منهج الإخراج اليدوي.")
    if (
        len(r["parts"]) > 480
        or max((len(p["text"]) for p in r["parts"]), default=0) > 1600
    ):
        i["issues"].append(
            "قسّم الجمل الطويلة بنقطة. الحد ١٦٠٠ حرف للمقطع و٤٨٠ مقطعًا لخطة واحدة."
        )
    if b["verbatim"] and not b["idea"]:
        i["issues"].append("يتطلب وضع المطابقة نصًّا للقصة.")
    if b["model_policy"] == "require" and (
        b["fiction_reader"] == "rules" or b["framing"] == "local"
    ):
        i["issues"].append(
            "النموذج مطلوب لقراءة المضمون لكن القراءة مقصورة على القواعد أو التكوين."
        )
    if b["authority"]["composition"] == "lock" and b["model_policy"] == "compare":
        i["estimates"]["warnings"].append(
            "حُفظ التكوين المقفل. لا تُطبّق عليه بدائل النموذج."
        )


def authority_report(s):
    b = s["brief"]
    protected = s["info"]["route"] != "fiction"
    return {
        k: {
            "label": ASPECTS[k],
            "mode": "lock" if protected else v,
            "ceiling": 0
            if protected or v == "lock"
            else min(3, b["freedom"])
            if v == "enrich"
            else b["freedom"],
        }
        for k, v in b["authority"].items()
    }


def catalog5():
    return {
        "levels": LEVELS,
        "aspects": ASPECTS,
        "authority": AUTHORITIES,
        "rhythm_mode": RHYTHMS,
        "hosting": HOSTING,
        "conflict_policy": POLICIES,
        "exploration_mode": MODES,
        "model_policy": BUDGETS,
        "locked": sorted(LOCKED),
        "fields": FIELDS,
    }
