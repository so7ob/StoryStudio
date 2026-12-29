"""Production decisions made before research. No religious facts or generated dialogue."""

import re
from itertools import pairwise
from math import floor
from statistics import mean

from ziydia_live.core import normalized

from .controls import PANELS, REFERENCE, TIMING
from .creative import check_grounding, start_reading, working_limits
from .quality import THRESHOLDS
from .spec import AUDIENCES, timing

TRACKS = {
    "الصورة": (
        "الخلفية",
        "البيئة الوسطى",
        "مقدمة الكادر",
        "الشخصية الأساسية",
        "الشخصيات الأخرى",
        "الحكواتي",
        "الإيماءة",
        "التفاصيل",
        "الظلال",
        "الإضاءة",
        "المؤثرات البصرية",
        "الكاميرا",
    ),
    "الكتابة": (
        "العناوين",
        "الفُقاعات",
        "خط الفُقاعات",
        "التسميات",
        "الترجمة",
        "إحالات المصادر",
        "الخاتمة",
    ),
    "الصوت": ("الحكواتي", "الحوار", "البيئة", "المؤثرات", "الوقفات", "المزيج"),
    "المراجعة": ("علامات العبارات", "حدود اللوحات", "ملاحظات النسخة"),
}

PACE = {"early": 95, "child": 110, "teen": 125, "expert": 120}
AUTO = {"early": (45, 75), "child": (75, 120), "teen": (105, 150), "expert": (180, 300)}
LIMITS = {"calm": 10, "normal": 13.7, "quick": 17}
ROLES = {
    "ziydia": "البحث الحي ثم قراءة مستقلة",
    "fiction": "حكاية أصلية",
    "documentary": "توثيق وقائع قبل الكتابة",
    "clarify": "تحديد طبيعة المادة",
}
# Examples from the visual analysis are transferable direction techniques, never sources.
METHODS = {
    "focus": (
        "19 و24",
        "اربط وضع اليدين بالحيرة أو التوتر، واختبر الفرق دون قراءة الفقاعة.",
    ),
    "reveal": ("15 و16", "دع المشاهد يلاحظ رد الفعل قبل التعرف على سببه."),
    "pause": ("58 إلى 62", "افصل لحظة السكون عن الإشارة، وافصل السؤال عن جوابه."),
    "contrast": ("69 و70", "ميّز الاحتمال من الحدث بصريًا، ولا تعرض المقترح كأنه وقع."),
}
DUTIES = [
    "حدّد الطلب والقيود، وافصل فرضيات التخطيط عما عيّنه المالك.",
    "اعرض الخيارات المتعارضة وسجّل نسخة الموجز التي أجازها صاحب القرار.",
    "ابحث من الموضوع وحده. سجّل ما أرسلته وموضع النتيجة وصاحب النص قبل أي استنتاج.",
    "افتح الموضع باتصال مستقل. اربط كل ادعاء بلفظ وسياق وحكم مبرّر.",
    "حدّد أين يتغير فهم المشاهد، ومتى يرى الإجابة لأول مرة.",
    "افصل الخبر عن تعليق الراوي. التزم بحدود اللغة ولا تحول الاستنتاج إلى حوار.",
    "راجع الإضافات في العنوان والنص والصور. أعد أي إضافة خبرية للتدقيق.",
    "ثبّت ورقة الشخصيات والألوان والملابس واتجاهات النظر ومكان الراوي.",
    "اربط العبارة بالفعل والإحساس ولحظة القطع. أرفق ما يُحجب قبل الكشف.",
    "حدّد مساحة الفقاعة ومكان ذيلها قبل الرسم. احمِ إيماءة الراوي.",
    "اختبر المدخل والتحول والكشف على عينة مترابطة قبل التوسّع.",
    "صف العينة صامتة دون كتابة، ثم اختبر مطابقة كل لوحة مع عبارتها وجارتيها.",
    "سجّل النطق والوقفات ثم قِس الحدود الزمنية الفعلية لكل عبارة.",
    "راجع الاستمرارية مع الجوار. أعد الجزء المخالف وحده عند الإمكان.",
    "قابل المكتوب بالمنطوق وبالنص المعتمد واعزل التصحيحات في طبقة مستقلة.",
    "أعد ضبط حدود اللوحات على التسجيل الفعلي وتحقق من عدم انكشاف الجواب قبل صوته.",
    "اربط الملاحظات بأرقام اللوحات والتوقيت والنسخة، وراجع التغطية كاملة.",
    "اجمع الملفات المجازة وحدها واشرح ما استُبعد. يظل النشر بيد المالك.",
]
# Inputs are explicit. Changes can invalidate dependent tasks without losing unrelated work.
DEPS = [
    (),
    (1,),
    (2,),
    (3,),
    (2, 4),
    (5,),
    (6, 4),
    (7,),
    (7, 8),
    (9,),
    (8, 9, 10),
    (11,),
    (7, 9, 12),
    (8, 9, 10, 12, 13),
    (7, 13, 14),
    (13, 14, 15),
    (4, 12, 16),
    (17,),
]
GATE_AT = (2, 4, 5, 7, 8, 10, 12, 13, 14, 15, 16, 17)
PURPOSE = (
    "شد الانتباه دون جواب",
    "تعريف الحد الأدنى اللازم",
    "تحديد السؤال المحرّك",
    "تقريب المشاهد من القرار",
    "تثبيت نقطة التحول",
    "الإجابة بالقدر المتاح",
    "العودة إلى السؤال الأول",
)


def allocate(count, weights):
    """Largest remainders preserve all totals, including small panel counts."""
    raw = [count * v / sum(weights) for v in weights]
    rooms = [floor(x) for x in raw]
    order = sorted(range(len(weights)), key=lambda i: raw[i] - rooms[i], reverse=True)
    for i in order[: count - sum(rooms)]:
        rooms[i] += 1
    return rooms


def estimate(b, info):
    """Working budget, never a command to pad a story or crop a quotation."""
    mode = b["duration_mode"]
    rate = min(PACE.get(k, 132) for k in [b["audience"], *b["audiences"]])
    per_min = LIMITS[b["density"]] if b["panel_mode"] == "density" else 13.7
    count = b["measurement"].get("words")
    zero_voice = b["presentation"]["voice"] == "صامت"
    reasons = []
    issues = []
    warnings = []
    if mode == "auto":
        if b["audio_seconds"] or count:
            seconds = b["audio_seconds"] or max(1, round(count * 60 / rate))
            lo = hi = seconds
            reasons.append(
                "اعتمدنا مدة التسجيل المدخلة."
                if b["audio_seconds"]
                else "بُني التقدير على كلمات المسودة."
            )
        elif b["panels"]:
            seconds = max(1, round(b["panels"] * 60 / per_min))
            lo, hi = max(1, round(seconds * 0.85)), round(seconds * 1.15)
            reasons.append("اشتُق الزمن من عدد اللوحات المطلوب وكثافة العرض.")
        elif info["route"] == "fiction" and b["idea"]:
            parts = info["reading"]["parts"]
            length = sum(len(v["text"].split()) for v in parts)
            # Intro, reading and visual holds. Never treat word capacity as a writing quota.
            reading = round(length * 60 / rate)
            holds = min(3 * len(parts), max(3, reading))
            seconds = max(18, reading + holds + 11)
            lo, hi = round(seconds * 0.85), round(seconds * 1.15)
            reasons.append(
                f"في الموجز {length} كلمة و{len(parts)} مقاطع. خُصّصت {reading} ث للقراءة التقديرية و{holds} ث لاستيعاب التحولات و١١ ث للافتتاح والخاتمة، بحد أدنى ١٨ ث. سعة الكلمات سقف تخطيطي وليست طلبًا للحشو."
            )
        else:
            lo, hi = min(
                [AUTO.get(x, (120, 180)) for x in [b["audience"], *b["audiences"]]],
                key=lambda limits: limits[1],
            )
            seconds = round(mean((lo, hi)))
            reasons.append(
                "نطاق عمل مقترح للجمهور المختار في غياب نص أو تسجيل. يتقلّص إذا قلّت المادة دون حشو."
            )
    elif mode == "range":
        lo, hi = b["time_min"], b["time_max"]
        seconds = round(mean((lo, hi)))
        reasons.append("استُخدم منتصف النطاق مؤقتًا حتى يتوافر التسجيل.")
    elif mode == "reference":
        seconds = lo = hi = REFERENCE["seconds"]
        reasons.append(
            "اخترت زمن المرجع. ٧٥ صورة تشمل العناوين والوصلة، منها ٧١ لوحة للحكاية."
        )
    elif mode == "audio":
        seconds = lo = hi = b["audio_seconds"]
        reasons.append("الزمن مدخل من تسجيل المالك. لم يُحلّل النطق.")
    elif mode == "text":
        seconds = lo = hi = max(1, round(count * 60 / rate))
        reasons.append("قُسّم عدد كلمات المسودة على سرعة السرد التقديرية.")
    else:
        seconds = b["seconds"]
        delta = round(seconds * b["tolerance"] / 100) if mode == "target" else 0
        lo, hi = max(1, seconds - delta), seconds + delta
        reasons.append(
            "مدة ملزمة."
            if mode == "exact"
            else f"هامش مسموح {b['tolerance']}٪ حول الهدف."
        )
    if seconds > 86400:
        raise ValueError("المسودة أطول من حدود حلقة واحدة.")
    words = (
        0
        if zero_voice
        else (
            count
            if count
            and mode in ("auto", "text")
            and not (b["audio_seconds"] and mode == "auto")
            else round(seconds * rate / 60)
        )
    )
    if (
        count
        and (mode not in ("auto", "text") or (mode == "auto" and b["audio_seconds"]))
        and not zero_voice
    ):
        if count > hi * rate / 60 * 1.15:
            issues.append(
                "المسودة أطول من الزمن المتاح. زِد المدة أو راجع المسودة مع حفظ المنقول."
            )
        if count < lo * rate / 60 * 0.65:
            warnings.append(
                "النص أقصر من الزمن المستهدف. راجع الوقفات أو خفّض المدة دون حشو."
            )
    if b["audio_seconds"] and not lo <= b["audio_seconds"] <= hi:
        issues.append("مدة التسجيل خارج النطاق المحدد. اختر مدة التسجيل أو عدّل النطاق.")
    if zero_voice and (
        b["audio_seconds"]
        or mode == "text"
        or b["presentation"]["bubble"] == "النص المنطوق كاملًا"
    ):
        issues.append(
            "الصوت صامت مع اختيار يعتمد على المنطوق. راجع الصوت والفقاعات والمدة."
        )
    target = max(1, round(seconds * per_min / 60))
    if (
        info["route"] == "fiction"
        and len(info["reading"]["parts"]) >= 9
        and b["panel_mode"] == "auto"
    ):
        target = len(info["reading"]["parts"]) + (0 if b["verbatim"] else 1)
        reasons.append("تتبّع المقاطع الطويلة بالترتيب مع حجز لوحة لكل وحدة صريحة.")
    lower, upper = 1, 20000
    if b["panel_mode"] == "range":
        lower, upper = b["panel_min"], b["panel_max"]
        reasons.append(f"عدد اللوحات محصور بين {lower} و{upper}.")
    if b["panels"]:
        lower = upper = b["panels"]
    panels = max(lower, min(upper, target))
    interval = seconds / panels
    if interval < 1 and b["presentation"]["bubble"] == "النص المنطوق كاملًا":
        issues.append(
            "أقل من ثانية للوحة في المتوسط. خفّض عدد اللوحات أو زد المدة لتبقى الفقاعة مقروءة."
        )
    elif interval < 2 or interval > 9:
        warnings.append(
            "الإيقاع خارج المدى المعتاد. اختبر القراءة والحركة في عينة قبل تثبيته."
        )
    if words > 16 * panels and b["presentation"]["bubble"] == "النص المنطوق كاملًا":
        warnings.append(
            "تجاوز المتوسط ١٦ كلمة للوحة. قسّم الفقاعة زمنيًا قبل زيادة اللوحات."
        )
    if info["route"] == "ziydia":
        reasons.append(
            "هذا تقدير للإيقاع فقط. لا يمكن تثبيت أحداث أو مدة نهائية قبل التحقيق والتسجيل."
        )
    elif info["route"] == "clarify":
        issues.append(
            "حدّد طبيعة المادة في خيارات الطلب. هل هي خيالية، واقعية للتوثيق، أم دينية؟"
        )

    def avoid(key):
        return {normalized(t) for t in re.split("[،,]", b[key]) if t.strip()}

    if avoid("terms_keep") & avoid("terms_avoid"):
        issues.append("هناك تعبير مطلوب ومستبعد معًا في قاموس الراوي.")
    info["estimates"] = {
        "seconds": seconds,
        "seconds_range": [lo, hi],
        "words": words,
        "panels": panels,
        "fixed_panels": bool(b["panels"]),
        "words_per_minute": 0 if zero_voice else rate,
        "seconds_per_panel": round(interval, 2),
        "words_per_panel": round(words / panels, 1),
        "duration_mode": TIMING[mode],
        "panel_mode": PANELS[b["panel_mode"]],
        "basis": reasons,
        "warnings": warnings,
        "final": False,
    }
    arc = timing(seconds, info["reading"]["rhythm"])
    weights = [a["percent"] for a in arc]
    budget, boards = allocate(words, weights), allocate(panels, weights)
    if info["route"] == "fiction" and panels >= len(arc):
        boards = [1 + v for v in allocate(panels - len(arc), weights)]
    cursor = 1
    for i, a in enumerate(arc):
        n = boards[i]
        a.update(
            words=budget[i],
            panels=n,
            first=cursor if n else None,
            last=cursor + n - 1 if n else None,
            purpose=PURPOSE[i],
        )
        cursor += n
    info["arc"] = arc
    info["issues"] = issues


def research(b, info):
    r = info["research"]
    if not r:
        return
    topic = b["topic"]
    main = next(
        (x for x in r["terms"] if x and x not in ("ليصرمنها", "قصة", "حكاية")), topic
    )
    quran = "القصص القرآنية" in info["categories"]
    if quran:
        questions = [
            f"ما السورة وأرقام الآيات التي تتصل بموضوع «{main}»؟ حدّد اللفظ القرآني وحدود المقطع.",
            f"ما الذي يثبته نص الآيات عن «{main}» وما الذي يضيفه المفسّر؟ حدّد القائل في كل موضع.",
            "هل يصحّ تحديد الأسماء والعدد والمكان وترتيب الوقائع؟ اترك ما لا يثبته شاهد، بما في ذلك الرسم.",
        ]
    else:
        questions = [
            f"ما أصل الخبر المتعلق بـ«{main}» وفي أي باب ورد؟",
            "من الراوي ومن صاحب الشرح؟ ما الحكم المنسوب إلى قائله وما حدود ألفاظ الرواية؟",
            "ما المشترك بين الروايات؟ افصل الحوار الثابت عن التعليق وعن التفاصيل المختلف فيها.",
        ]
    normal = normalized(topic).replace("أ", "ا")
    if "اصحاب الفيل" in normal:
        questions.insert(
            2,
            "هل يعيّن النص عدد الأفيال أو أسماء القادة أو هيئة الجيش؟ لا تحوّل صيغة العنوان إلى عدد مرسوم، ولا تضف زيًّا أو راية بلا مستند.",
        )
        questions.append(
            "أي جزء من تتابع المشاهد منصوص عليه، وأي جزء ترتيب اختاره المفسّر؟ حدّد موضع القطع الذي لا يضيف سببًا من عند الراوي."
        )
    elif "اصحاب الجنة" in normal and "القلم" in normal:
        questions.insert(
            2,
            "ميّز عزم أصحاب الجنة على القطاف من وقوعه. هل يوحي رسم اليد أو نص الفقاعة بأن القطاف تم بالفعل؟",
        )
    elif "جريج" in normal:
        if "جريج" not in r["terms"]:
            r["terms"].append("جريج")
        questions.insert(
            2,
            "هل يثبت ترتيب النداء والجواب وتكرارهما في النص؟ ميّز كلام جريج المنقول من سؤال الراوي. لا يُحتج بترتيب صور المرجع.",
        )
    if b["goal"]:
        questions.append("هل تسند الشواهد غرض المالك أم يجب عرضه كتأمل منفصل؟")
    r.update(
        questions=questions,
        classification="التفسير" if quran else "وفق نتائج بحث نصوص الكتب",
        ordered=[
            "ابدأ من الموضوع",
            "أرسل اللفظ عبر نموذج نصوص الكتب",
            "اختر نتيجة ظاهرة",
            "افتح المتن والجوار والبطاقة",
            "تحقق من نسبة الكتاب والمؤلف والطبعة ورأس الجزء والصفحة",
            "اطلب قراءة مستقلة وحكمًا لكل ادعاء",
        ],
        evidence_fields=[
            "الادعاء",
            "صاحب القول",
            "نوع النص",
            "الكتاب",
            "المؤلف",
            "النسبة الزيدية",
            "الطبعة",
            "الجزء",
            "الصفحة",
            "الرابط",
            "السياق",
            "حكم المدقق",
        ],
        retries="أوقف التتابع عند 429 واحترم Retry-After المشترك. لا تستبدل مصدرًا أو نسخة محفوظة.",
        status="NOT_STARTED",
        confirmed_claims=[],
        results=None,
    )
    if quran:
        for term in list(r["terms"]):
            if term.startswith(("أصحاب ", "اصحاب ")):
                noun = term.split(" ", 1)[1]
                if noun not in r["terms"]:
                    r["terms"].append(noun)
                break


def editorial(b, info):
    p = b["presentation"]
    topic = b["topic"]
    route = info["route"]
    has_host = p["host"] != "صوت دون ظهور"
    info["audiences"] = [
        AUDIENCES[x] for x in dict.fromkeys([b["audience"], *b["audiences"]])
    ]
    info["intent"] = (
        b["goal"]
        or {
            "ziydia": f"فهم ما ثبت في «{topic}» وتمييز المنقول عن تعليق الحكواتي.",
            "fiction": f"اكتشاف أثر الاختيار في «{topic}» من خلال فعل واضح ونتيجة.",
            "documentary": f"فهم «{topic}» في سياقه وفصل الموثّق عن التقدير.",
            "clarify": f"تحديد زاوية «{topic}» قبل البدء.",
        }[route]
    )
    info["intent_origin"] = "اختيار المالك" if b["goal"] else "اقتراح المدير"
    info["narration"] = {
        "route": ROLES[route],
        "opening": p["opening"],
        "ending": p["ending"],
        "suspense": p["suspense"],
        "audience_note": (
            "فكرة واحدة للجملة، اشرح المفردات الغريبة وصوّر الأثر بلا تخويف."
            if {b["audience"], *b["audiences"]} & {"early", "child"}
            else "عرّف المصطلح وانسب الأقوال بدقة مع إبقاء التفصيل في بطاقة التوثيق."
            if b["audience"] == "expert"
            else "عرّف الشخص أو المصطلح عند أول ظهور واختبر الفهم دون معرفة مسبقة."
        ),
        "dialect": "تقتصر اللمسة اليمنية على المداخل والانتقالات وأسئلة الراوي. استبعد النص المنقول من حساب النسبة."
        if b["language"] == "blend" and b["yemeni"]
        else "حافظ على لغة الراوي المختارة وعلى المنقول حرفيًا.",
        "protected": "لا تعديل في النصوص المقدسة أو المنقولة. لا تنسب تعليق الراوي إلى أصحاب القصة.",
        "keep": b["terms_keep"],
        "avoid": b["terms_avoid"],
    }
    info["direction"] = {
        "visual": f"{p['art']} · {p['composition']} · {p['motion']}. اربط كل تغيّر في المعنى بفعل مرئي.",
        "host": f"{p['host']}. "
        + (
            "ثبّت الهوية واختر موضع الإيماءة بحسب مركز الانتباه."
            if has_host
            else "عبّر عن التحول بتكوين الصورة دون مقدّم مرئي."
        ),
        "audio": f"{p['voice']} · {p['effects']}. اضبط الوقفات وفق المعنى.",
        "bubbles": (
            f"{p['bubble']} · {p['shape']}. نص عربي مستقل لا يحجب موضع الدلالة."
            if p["bubble"] != "بدون نص"
            else "لا فقاعات في اللوحة."
        ),
        "edit": f"{p['cut']} · {p['frame']}. معاينة 720p وتسليم 1080p بمعدل 25 إطارًا.",
        "religious": "لا تُجسّد الأنبياء أو الغيب ولا تخترع حدثًا أو حوارًا. دون موسيقى."
        if route == "ziydia"
        else None,
    }
    if route == "ziydia":
        q = (
            "ما الذي تذكره الآيات عن «" + topic + "»؟"
            if "القصص القرآنية" in info["categories"]
            else f"ماذا نعرف عن «{topic}» من أصل الخبر؟"
        )
    elif route == "documentary":
        q = f"ماذا يمكن توثيقه من «{topic}»؟"
    else:
        q = f"ما لحظة الاختيار في «{topic}»؟"
    info["question"] = q
    if route != "fiction":
        info["arc"][0]["purpose"] = q
        info["arc"][1]["purpose"] = "عرّف ما يثبته المصدر وحده واعزل الشرح."
        info["arc"][2]["purpose"] = "حدّد موضع السؤال دون افتراض دافع أو حوار."
        info["arc"][3]["purpose"] = "رتّب ما أجازه المدقق فقط، واحذف ما لا شاهد له."
        info["arc"][4]["purpose"] = "اختبر وجود تحوّل ثابت قبل تخصيص لقطة له."
        info["arc"][5]["purpose"] = "اعرض الجواب الموثّق دون تعميم أو تفاصيل زائدة."
    info["arc"][-1]["purpose"] = p["ending"] + "، مع فصل صوت الراوي عن المنقول."
    info["timeline"] = {
        "tracks": {k: list(v) for k, v in TRACKS.items()},
        "state": "PROPOSED",
        "sync": "actual_narration"
        if p["voice"] != "صامت"
        else "approved_visual_timing",
        "rendered": False,
    }
    info["outputs"] = list(b["outputs"])
    if p["bubble"] == "بدون نص" and "فيديو بالفقاعات" in info["outputs"]:
        info["outputs"] = [
            "فيديو دون فقاعات" if v == "فيديو بالفقاعات" else v for v in info["outputs"]
        ]
        info["outputs"] = list(dict.fromkeys(info["outputs"]))
        info["estimates"]["warnings"].append(
            "اخترت لوحة بلا نص، فاقتُرحت النسخة الخالية من الفقاعات في طلب التسليم."
        )
    if route == "ziydia" and "بطاقات المصادر" not in info["outputs"]:
        info["outputs"].append("بطاقات المصادر")
    info["review_required"] = route != "fiction"
    info["method_cards"] = [
        {
            "key": key,
            "basis": "REF-0001",
            "frames": refs,
            "apply": note,
            "evidence": False,
        }
        for key, (refs, note) in METHODS.items()
        if key != "contrast" or route != "fiction"
    ]
    info["scene_contract"] = [
        "العبارة",
        "الدلالة",
        "الإحساس",
        "الفعل",
        "الشخصيات",
        "البيئة",
        "التكوين",
        "الزاوية",
        "حجم اللقطة",
        "الحكواتي",
        "الفقاعة",
        "الإضاءة",
        "الحركة",
        "الاستمرارية",
        "المحجوب",
        "الإحالات",
        "وصف الرسم",
        "اختبار القبول",
    ]


def prepare(s):
    from .permissions import limits

    b, info = s["brief"], s["info"]
    research(b, info)
    start_reading(b, info)
    estimate(b, info)
    working_limits(b, info)
    limits(b, info)
    editorial(b, info)
    s["quality"]["target"] = THRESHOLDS.get(b["quality_level"], b["target_score"])
    s["quality"]["level"] = b["quality_level"]
    s["quality"]["panel_min"] = (
        90 if b["quality_level"] == "excellent" else min(s["quality"]["target"], 90)
    )
    s["quality"]["coverage_required"] = 100
    s["quality"]["blocking"] = ["P0", "P1"]
    s["quality"]["tested"] = 0
    e = info["estimates"]
    info["workload"] = {
        "boards": e["panels"],
        "word_capacity": e["words"],
        "sample": min(e["panels"], 3 if e["panels"] < 25 else 5),
        "iterations_max": b["retries"],
        "external_calls": 0,
        "currency": "USD",
        "ceiling": 0,
    }
    rows = s["steps"]
    for n, step in enumerate(rows, 1):
        step["depends_on"] = [
            rows[i - 1]["id"] for i in DEPS[n - 1] if rows[i - 1]["status"] != "SKIPPED"
        ]
        step["instruction"] = DUTIES[n - 1]
        step["gate"] = f"Q{GATE_AT.index(n) + 1:02}" if n in GATE_AT else None
        step["brief_version"] = s["version"]
        step["dispatched"] = False
        step["evidence"] = []
        if info["route"] == "documentary" and n in (3, 4):
            step["instruction"] = step["test"]
        if step["status"] == "SKIPPED":
            step["instruction"] = "تُستعاد هذه المرحلة إذا ظهر مضمون يتطلب توثيقًا."
    if b["presentation"]["voice"] == "صامت":
        rows[12].update(
            title="توقيت المشاهدة الصامتة",
            output="خطوط زمنية بصرية",
            test="منح كل لقطة وقتًا كافيًا للفهم",
            instruction="اختبر المدة بصريًا قبل التركيب.",
        )
        rows[13]["input"] = rows[12]["output"]
        rows[15]["instruction"] = "اضبط الانتقالات على زمن الفهم المقاس للعينة الصامتة."
        rows[15]["test"] = "ارتباط القطع بالدلالة مع وضوح التكوين"
        rows[8]["title"] = "إخراج المشاهد"
    if b["presentation"]["bubble"] == "بدون نص":
        rows[9].update(
            title="تخطيط مساحة الدلالة",
            output="توزيع مراكز الانتباه",
            test="تُفهم كل لوحة من تعبيرها",
            instruction="راجع تميّز كل إشارة دون نص داخل الصورة.",
        )
        rows[10]["input"] = rows[9]["output"]
        rows[14].update(
            title="فحص الصورة الخالية من الكتابة",
            output="لوحات دون كتابة",
            test="لا فقاعات ولا نص مدمج",
            instruction="تحقق من خلو اللوحات من كتابة مدمجة.",
        )
        rows[15]["input"] = rows[14]["output"]
    if info["route"] == "ziydia":
        rows[2]["instruction"] += (
            f" سؤالك الأول هو «{info['research']['questions'][0]}»"
        )
    rows[5]["instruction"] += " " + info["language"] + " · " + info["style"]
    for i, key in (
        (8, "host"),
        (9, "visual"),
        (10, "bubbles"),
        (13, "audio"),
        (16, "edit"),
    ):
        rows[i - 1]["instruction"] += " " + info["direction"][key]
    rows[16]["instruction"] += f" الهدف {s['quality']['target']} من ١٠٠."
    rows[17]["instruction"] += " المطلوب يشمل " + "، ".join(info["outputs"]) + "."


def valid_sample(s):
    i = s["info"]
    cards = i.get("sample", [])
    e = i["estimates"]
    positions = [x["board"] for x in cards]
    return (
        bool(cards)
        and len(cards) == i["workload"]["sample"]
        and positions == sorted(set(positions))
        and all(
            1 <= x["board"] <= e["panels"]
            and 0 <= x["at"] < x["until"] <= e["seconds"]
            and x["withhold"]
            and x["test"]
            and x["phrase"] is None
            and not x["refs"]
            and x["status"] == "BRIEF_ONLY"
            for x in cards
        )
        and all(a["until"] <= b["at"] for a, b in pairwise(cards))
    )


def inspect_plan(s):
    info = s["info"]
    e, arc = info["estimates"], info["arc"]
    research = info["research"]
    rows = s["steps"]
    checks = [
        ("D01", "نمط المشاركة", s["brief"]["mode"] in ("auto", "joint", "supervised")),
        ("D02", "موضوع واحد محدد", bool(s["brief"]["topic"])),
        (
            "D03",
            "تحديد مسار التوثيق",
            info["route"] != "clarify"
            and (
                info["route"] != "ziydia"
                or bool(
                    research
                    and not research["submitted"]
                    and research["questions"]
                    and research["independent_reader"] == "A03"
                )
            ),
        ),
        ("D04", "جمهور معلوم", bool(info["audiences"])),
        (
            "D05",
            "تعليمات اللغة وحماية المنقول",
            bool(info["language"] and info["narration"]["protected"]),
        ),
        (
            "D06",
            "اتساق الوقت والكلمات واللوحات",
            not info["issues"]
            and sum(a["words"] for a in arc) == e["words"]
            and sum(a["panels"] for a in arc) == e["panels"]
            and arc[-1]["end"] == e["seconds"],
        ),
        (
            "D07",
            "اتساق المعالجة مع الموجز وحدود الكشف",
            len(arc) == 7
            and sum(a["percent"] for a in arc) == 100
            and all(a["purpose"] for a in arc)
            and (check_grounding(s) if not info.get("creative") else (
                [ref for card in info["director"]["boards"] for ref in card["refs"]]
                == list(range(1,len(info["reading"]["parts"])+1))
                and all(p["text"] in s["brief"][p["field"]] for p in info["reading"]["parts"])
                and info["director"]["status"]=="REVIEW"
            )),
        ),
        (
            "D08",
            "مواصفات العينة",
            valid_sample(s)
            and len(info["scene_contract"]) == 18
            and all(
                list(c["sheet"]) == info["scene_contract"]
                and c["sheet"]["الإحالات"] == []
                for c in info["sample"]
            ),
        ),
        (
            "D09",
            "إيماءة ونقطة تركيز",
            all(c["gesture"] and c["direction"] for c in info.get("sample", [])),
        ),
        ("D10", "توجيهات أداء", bool(info["direction"]["audio"])),
        ("D11", "سياسة الكتابة على الشاشة", bool(info["direction"]["bubbles"])),
        (
            "D12",
            "التسليم والمونتاج",
            bool(info["outputs"] and info["direction"]["edit"]),
        ),
        (
            "D13",
            "غياب الاستدعاءات الوهمية",
            len(rows) == 18
            and all(
                not row["dispatched"]
                and row["instruction"]
                and row["id"] == f"P{n + 1:02}"
                and set(row["depends_on"])
                == {
                    rows[k - 1]["id"]
                    for k in DEPS[n]
                    if rows[k - 1]["status"] != "SKIPPED"
                }
                for n, row in enumerate(rows)
            ),
        ),
        (
            "D14",
            "حظر الإنفاق غير المفوّض",
            not s["cost"]["paid_allowed"]
            and (
                not s["cost"]["cloud_allowed"]
                or (
                    s["cost"].get("provider") == "codex-chatgpt"
                    and s["cost"].get("model") == "gpt-6.3-astra"
                    and s["cost"].get("effort") == "max"
                )
            )
            and s["cost"]["spent"] == 0,
        ),
        (
            "D15",
            "فصل المرجع الفني عن الإثبات",
            all(not m["evidence"] for m in info["method_cards"]),
        ),
        (
            "D16",
            "تعريف شروط الجودة دون منح درجة",
            s["quality"]["score"] is None
            and sum(s["quality"]["weights"].values()) == 100
            and s["quality"]["reviewer"] == "A11"
            and len(s["quality"]["visual_tests"]) == 8
            and len(s["quality"]["gates"]) == 12,
        ),
    ]
    return [
        {"decision": k, "title": name, "status": "PASS" if yes else "HOLD"}
        for k, name, yes in checks
    ]
