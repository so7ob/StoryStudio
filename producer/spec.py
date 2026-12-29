"""The producer's plan. A named owner is a proposed recipient, never evidence of work."""

import re

from ziydia_live.core import SEARCH, normalized, phrases

from .controls import classify, configure, validate

MODES = {"joint": "تشاركي", "supervised": "إشرافي", "auto": "تلقائي"}
CATEGORIES = {
    "quran": "القصص القرآنية",
    "prophets": "الأنبياء",
    "sira": "السيرة النبوية",
    "family": "أهل البيت",
    "scholars": "الأئمة والعلماء والصالحون",
    "faith": "دينية ووعظية",
    "history": "التاريخ",
    "yemen": "التاريخ والتراث اليمني",
    "social": "اجتماعية",
    "values": "تربوية وأخلاقية",
    "reality": "واقعية",
    "fiction": "خيالية",
    "mystery": "غموض وتشويق",
    "children": "قصص الأطفال",
    "science": "علمية ومعرفية",
    "biography": "سير وشخصيات",
    "humor": "فكاهة وطرائف",
    "custom": "مخصصة",
}
RELIGIOUS = {"quran", "prophets", "sira", "family", "scholars", "faith"}
AUDIENCES = {
    "general": "الجمهور العام بطابع عائلي",
    "early": "من ٤ إلى ٦ سنوات",
    "child": "من ٧ إلى ١٢ سنة",
    "teen": "من ١٣ إلى ١٧ سنة",
    "young": "من ١٨ إلى ٣٠ سنة",
    "adult": "البالغون",
    "family": "العائلة",
    "expert": "المتخصصون",
    "custom": "جمهور مخصص",
}
LANGUAGES = {
    "blend": "فصحى بلمسة يمنية",
    "easy": "فصحى ميسرة",
    "formal": "فصحى أدبية",
    "white": "يمنية بيضاء",
    "sanaa": "صنعانية",
    "aden": "عدنية",
    "hadramout": "حضرمية",
    "arabic": "لهجة عربية أخرى",
    "custom": "نمط مخصص",
    "reference": "وفق وصف مرجعي",
}
STYLES = (
    "هجين بصوت حكواتي يمني",
    "حكواتي",
    "زمني",
    "تشويقي",
    "درامي",
    "حواري",
    "بضمير المتكلم",
    "استرجاعي",
    "عكسي",
    "متوازٍ",
    "وثائقي",
    "تأملي",
    "فكاهي",
    "تفاعلي",
    "مستنبط",
    "مخصص",
)
AGENTS = {
    "A01": "مدير الإنتاج",
    "A02": "باحث المصادر الزيدية",
    "A03": "مدقق الرواية والدلالة",
    "A04": "محرر القصة وكاتب السيناريو",
    "A05": "مخرج الأداء الصوتي",
    "A06": "مخرج المشاهد",
    "A07": "مدير الهوية والاستمرارية",
    "A08": "رسام المشاهد",
    "A09": "محرر الفقاعات والمطابقة العربية",
    "A10": "المونتير ومهندس المزج",
    "A11": "ناقد المشاهدة ومراجع التسليم",
}
# Output and acceptance test are separate so the UI can show what is still needed.
STAGES = (
    ("استلام الطلب", "A01", "موجز الطلب", "موضوع واحد مع توضيح نطاق المصادر والجمهور"),
    ("خطة الإنتاج", "A01", "خطة مرقمة", "ضبط الإيقاع والأدوار وشروط الانتقال"),
    (
        "البحث الحي",
        "A02",
        "سجل البحث والمواضع",
        "نتيجة فعلية وقراءة المتن والسياق والتحقق من النسبة والطبعة",
    ),
    ("تحقيق الرواية", "A03", "مصفوفة الشواهد", "قراءة مستقلة وقرار معلل لكل واقعة"),
    ("بناء الحبكة", "A04", "خريطة الحكاية", "تمهيد وتصاعد وذروة وكشف وخاتمة منسجمة"),
    (
        "كتابة السيناريو",
        "A04",
        "نص الراوي والحوار",
        "لغة تناسب الجمهور مع حفظ المنقول حرفيًا",
    ),
    (
        "مراجعة النص",
        "A01",
        "نسخة النص المعتمدة",
        "قبول المختصين وصاحب القرار وفق نمط المشاركة",
    ),
    ("تثبيت الهوية", "A07", "دليل الهوية", "ثبات الشخصيات والبيئة والراوي بين اللقطات"),
    (
        "إخراج المشاهد والصوت",
        "A06 A05",
        "بطاقات اللقطات والأداء",
        "لكل عبارة فعل وإحساس وموضع كشف",
    ),
    (
        "تخطيط الفقاعات",
        "A09",
        "خريطة النص داخل الكادر",
        "مساحة مقروءة مع حفظ اليدين ومركز الانتباه",
    ),
    (
        "إنتاج العينة",
        "A08 A05 A09 A10",
        "عينة من ٣ إلى ٥ لوحات",
        "اختبار التعبير والصوت والتوقيت قبل التوسع",
    ),
    (
        "مراجعة العينة",
        "A11",
        "محضر مستقل",
        "فهم المشهد دون صوت أو كتابة، وفحص علاقته بجاريه",
    ),
    (
        "تسجيل الراوي",
        "A05",
        "التسجيل النهائي",
        "مراجعة النطق والوقف وقياس زمن كل عبارة",
    ),
    (
        "رسم المشاهد",
        "A08 A07",
        "اللوحات والطبقات",
        "صحة الفعل والهوية والتسلسل دون كشف مبكر",
    ),
    (
        "تنفيذ الفقاعات",
        "A09",
        "طبقة عربية مستقلة",
        "مطابقة المنطوق واتجاه القراءة وزمن الظهور",
    ),
    (
        "المونتاج والمزج",
        "A10",
        "نسخة المشاهدة",
        "تزامن القطع مع الصوت الفعلي ووضوح المزيج",
    ),
    (
        "المشاهدة المستقلة",
        "A11",
        "تقرير جودة موثق",
        "تغطية كاملة ومعالجة جميع الملاحظات الحرجة والكبيرة",
    ),
    (
        "التسليم للمالك",
        "A01",
        "حزمة قابلة للتحرير",
        "مطابقة النسخ وقرارات المراجعة مع بقاء النشر معطلاً",
    ),
)


def brief(data):
    if not isinstance(data, dict):
        raise TypeError("بيانات الطلب غير صالحة.")

    def field(name, limit=300):
        value = data.get(name, "")
        if (
            not isinstance(value, str)
            or len(value) > limit
            or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", value)
        ):
            raise ValueError("راجع النص المدخل وطوله.")
        return " ".join(value.split())

    def choice(key, values, fallback):
        value = data.get(key, fallback)
        if not isinstance(value, str) or value not in values:
            raise ValueError("خيار غير معروف في إعدادات الخطة.")
        return value

    def number(key, default, lo, hi):
        value = data.get(key, default)
        if type(value) is not int or not lo <= value <= hi:
            raise ValueError("راجع المدة وعدد اللوحات ونسبة اللهجة.")
        return value

    topic = field("topic", 240)
    if not topic:
        candidate = field("idea", 18000) or field("goal")
        topic = " ".join(candidate.split()[:12])[:200]
    if (
        len(normalized(topic)) < 3
        or not re.search("[ء-ي]", topic)
        or re.search(r"[:/]|www\.", topic)
    ):
        raise ValueError(
            "اكتب عنوانًا أو فكرة أو هدفًا بالعربية. يلزم عنوان واضح من ٣ إلى ٢٤٠ حرفًا دون روابط حتى مع إرفاق مسودة."
        )
    kinds = data.get("categories", [])
    if (
        not isinstance(kinds, list)
        or len(kinds) > len(CATEGORIES)
        or any(not isinstance(x, str) or x not in CATEGORIES for x in kinds)
    ):
        raise ValueError("تصنيف غير معروف.")
    audience = choice("audience", AUDIENCES, "general")
    language = choice("language", LANGUAGES, "blend")
    style = choice("style", STYLES, STYLES[0])
    notes = field("notes", 800)
    if (
        audience == "custom"
        or language in ("custom", "arabic", "reference")
        or style == "مخصص"
        or "custom" in kinds
    ) and not notes:
        raise ValueError("أضف وصفًا في الملاحظات للخيار الذي خصّصته.")
    religious = data.get("religious", False)
    if type(religious) is not bool:
        raise ValueError("حدّد سياسة التوثيق.")
    return validate(
        {
            **configure(data, field, choice, number, AUDIENCES),
            "topic": topic,
            "goal": field("goal"),
            "notes": notes,
            "mode": choice("mode", MODES, "joint"),
            "categories": list(dict.fromkeys(kinds)),
            "audience": audience,
            "language": language,
            "yemeni": number("yemeni", 15, 0, 100),
            "style": style,
            "seconds": number("seconds", 0, 0, 86400),
            "panels": number("panels", 0, 0, 20000),
            "religious": religious,
        }
    )


def scope(b):
    # Conservative routing hints. These never attest to a fact or authorize writing.
    text = normalized(
        " ".join(
            b.get(k, "")
            for k in (
                "topic",
                "idea",
                "goal",
                "notes",
                "series",
                "terms_keep",
                "turn",
                "lead",
                "motif",
                "feel_from",
                "feel_to",
                "protected",
                "location_note",
                "voice_note",
            )
        )
    )
    kinds = set(b["categories"])
    signal = classify(text)
    if (
        signal
        or kinds & RELIGIOUS
        or b["religious"]
        or b["measurement"].get("protected")
        or b["evidence_type"] == "religious"
    ):
        return "ziydia", signal or "faith"
    if (
        kinds.intersection({"history", "reality", "biography", "science", "yemen"})
        or b["evidence_type"] == "documented"
    ):
        return "documentary", None
    if (
        "fiction" in kinds
        or b["evidence_type"] == "original"
        or re.search(r"خيالي|متخيل|من وحي الخيال", text)
    ):
        return "fiction", "fiction"
    return "clarify", None


ARC = (
    ("الافتتاح", 5),
    ("السياق", 15),
    ("المشكلة", 15),
    ("التصاعد", 25),
    ("الذروة", 15),
    ("الكشف", 15),
    ("الخاتمة", 10),
)


def timing(seconds, weights=None):
    start = 0
    arc = []
    for ix, (name, original) in enumerate(ARC):
        percent = weights[ix] if weights else original
        end = start + percent
        arc.append(
            {
                "name": name,
                "percent": percent,
                "start": round(seconds * start / 100, 2) if seconds else None,
                "end": round(seconds * end / 100, 2) if seconds else None,
            }
        )
        start = end
    return arc


def intake(b):
    route, suggested = scope(b)
    labels = list(b["categories"])
    if (
        suggested
        and not set(labels).intersection(RELIGIOUS)
        and suggested not in labels
    ):
        labels.append(suggested)
    seconds = b["seconds"]
    panels = b["panels"] or (max(1, round(seconds * 13.7 / 60)) if seconds else None)
    language = LANGUAGES[b["language"]]
    if b["language"] == "blend":
        language = f"{100 - b['yemeni']}٪ فصحى ميسّرة و{b['yemeni']}٪ يمنية"
    return {
        "route": route,
        "categories": [CATEGORIES[k] for k in labels],
        "audience": AUDIENCES[b["audience"]],
        "language": language,
        "mode": MODES[b["mode"]],
        "style": b["style"],
        "arc": timing(seconds),
        "direction": {
            "visual": "كل لوحة تعبّر عن فعل وإحساس محددين. اخفِ ما لم يكشفه السرد بعد.",
            "host": "حكواتي يمني مستقل عن زمن القصة، بإيماءات مقروءة ووجه مبسّط.",
            "audio": "صوت راوٍ واحد، مع تدقيق النطق والتوقفات. تُضبط المدة على الأداء الفعلي.",
            "bubbles": "فقاعة بيضاء بحد داكن للنص المنطوق، بطبقة مستقلة لا تحجب اليدين أو الحدث.",
            "edit": "أولوية للقطع على المعنى. معاينة 720p وتسليم أفقي 1080p بمعدل 25 إطارًا.",
            "religious": "لا تُجسّد الأنبياء أو الغيب، ولا تخترع حدثًا أو حوارًا. دون موسيقى."
            if route == "ziydia"
            else None,
        },
        "estimates": {
            "words": round(seconds * 132 / 60) if seconds else None,
            "panels": panels,
            "seconds": seconds or None,
            "fixed_panels": bool(b["panels"]),
        },
        "research": {
            "url": SEARCH,
            "tab": "نصوص الكتب",
            "terms": phrases(b["topic"])[:4],
            "independent_reader": "A03",
            "submitted": False,
            "rule": "فحص نسبة الكتاب ومؤلفه والطبعة والسياق. لا يُعوّض الاتصال بمتن محفوظ.",
        }
        if route == "ziydia"
        else None,
    }


def schedule(info, mode):
    stages = []
    previous = "طلب المالك"
    for i, (title, owners, output, test) in enumerate(STAGES, 1):
        skip = info["route"] == "fiction" and i in (3, 4)
        if info["route"] == "documentary" and i in (3, 4):
            title, owners, output, test = (
                (
                    "تحديد مواد التوثيق",
                    "A01",
                    "قائمة المواد المصرّح بها",
                    "تحديد مصدر موثوق لكل معلومة، وفصل أي مادة دينية",
                )
                if i == 3
                else (
                    "مراجعة الحقائق",
                    "A03",
                    "كشف الحقائق المراجعة",
                    "فحص كل معلومة مستقلاً قبل سردها",
                )
            )
        stages.append(
            {
                "id": f"P{i:02}",
                "title": title,
                "owners": owners.split(),
                "input": previous,
                "output": output,
                "test": test,
                "status": "SKIPPED" if skip else "DRAFT",
                "requires_owner": not skip
                and (mode == "supervised" or (mode == "joint" and i == 2)),
            }
        )
        if not skip:
            previous = output
    return stages
