"""Read the owner's Arabic brief. References here are spans in a request, never historical evidence."""

import re
from collections import Counter

from ziydia_live.core import normalized


def fold(text):
    return normalized(text).translate(str.maketrans("أإآى", "اااي"))


# Signals vote for a dramatic question. A setting, subject label or moral alone
# must not overturn what actually happens in the synopsis.
SIGNALS = {
    "absence": (
        (
            9,
            r"(?:لم|لن|لا|ما)\s+(?:ي|ت|ا|ن)?(?:سمع|رن|دق|صدر|يصدر)|بلا (?:صوت|صدي|رنين)|غاب (?:الصوت|الرنين)|صمت (?:الجرس|الهاتف|المذياع)",
        ),
        (3, r"هد[او]ء|سكون|ينتظر|انتظر"),
    ),
    "promise": (
        (6, r"\b(?:[وفب]?وعد|الوعد|عهد)|امانة|مؤتمن|اتفاق|محجوز|ائتمن|حلف"),
        (
            4,
            r"اغرا|يرشي|اضعاف|ضعف(?:ي|ان)? (?:ال)?(?:ثمن|اجر|سعر)|ربح|مقابل المال|مبلغا|صفقة",
        ),
        (2, r"يتردد|تردد|يختار|تختار|يقرر|تقرر|اختيار|يفاضل|حار بين|محتار"),
    ),
    "repeat": (
        (
            6,
            r"مرات|مرتين|المرة|يكرر|تكرر|يتكرر|مرار|يعيد المحاولة|العادة نفسها|كل صباح|كل مساء|كل يوم",
        ),
        (2, r"من جديد|مجددا|مرة اخري|كلما"),
    ),
    "memory": (
        (
            6,
            r"تذكر|يتذكر|ذكري|ذكريات|طفول|منذ سنوات|سنوات مضت|في صغره|ايام زمان|ايام الدراسة|الماضي|في صغرها",
        ),
        (2, r"اليوم|قديم|كبرت|قبل اعوام|بعد اعوام|نفسها"),
    ),
    "clue": (
        (
            6,
            r"ضائع|ضاعت|فقدت|مفقود|ضاع |اضاع|لقيطة|صاحبته|صاحبه|صاحبها|ادعي|ملكية|ليس له|يخص",
        ),
        (
            3,
            r"وصفت|علامة|بصمة|دليل|لمن |يتعرف|تعر[فّ]|برهان|يتنازع|يتنازعان|يطالبان|يطالبون|يتخاصم|تصارعا|تدعي|وصف |ادلة",
        ),
        (1, r"وجد|عثر|تجد|يجد"),
    ),
    "sound": (
        (4, r"سمع|ينصت|تنصت|اصغي|صدي|هتاف|يسمع|ينادي|يناديها|همس|استمع|طرق[ةا]"),
        (
            3,
            r"رنين|جرس|صوت|حفيف|صفير|نداء|دوي|صياح|بكاء|قرع|طرق الباب|صرخة|ضجيج|لحن|خشخشة",
        ),
        (1, r"تبع|بحث عن مصدر"),
    ),
    "journey": (
        (
            4,
            r"الطريق|الممر|رحلة|منعطف|مسارا|جسر|العقبة|يعبر|تقطع|تعبر|القافلة|ضلت |عليها ان تصل|قطع السيل|مسافة",
        ),
        (
            2,
            r"قبل الغروب|سفر|الوجهة|يسافر|تسافر|يصل|تصل|مسافر|المسافرين|العاصفة|بعيد|الوادي|القمة|اغلق|سد |مغلق|مدرجات",
        ),
    ),
    "reversal": (
        (
            6,
            r"العودة|عاد الي|ترجع|عادت الي|حيث بدا|نقطة البداية|في جيبه|بخطه|في يدها|نفسه هو|نفسها هي|تعود|يعود|عكس ما|منزله نفسه",
        ),
        (3, r"يظن|ظنت|يحسب|تظن|يتضح|كان يعتقد|حسبت|يفاجا|دون ان يدري"),
    ),
    "repair": (
        (
            5,
            r"مكسور|ممزق|انكسر|صلح|رتق|عطل|اتلف|ينقذ|تنقذ|رمم|يخيط|تخيط|كسر|اصلاح|زرع|يزرع|تنمو|ينمو|تزرع|يصلح|ترمم|تصنع|يصنع",
        ),
        (2, r"محاولة|يصمد|يحاول|يحاولون|تحاول|تبني|يبني"),
    ),
    "race": (
        (
            5,
            r"مهلة|نفاد|سباق|اللحظة الاخيرة|الوقت ينفد|دقائق|تبقي|فات الاوان|قبل ان|توشك|يوشك|تاخر",
        ),
        (2, r"يلحق|تسرع|يسرع|اخر |موعد|فوات|قبل |ثوان|ساعة"),
    ),
    "secret": (
        (
            4,
            r"لم تجد (?:فيه|فيها) اي|مثقوب|خفي|يخبا|تخبا|غامض|سر\b|خبا|يخفي|تخفي|اختفي|مجهول|حيرة|غامضة|غموض|لغز|يكتشف|تكتشف|اكتشف|رسالة بلا",
        ),
    ),
}
FRICTION = re.compile(
    r"لكن|رغم|منع|عائق|اعترض|تردد|ضعف|رفض|\bعرض\b|غير ان|انقطع|لم |لا يستطيع|توقف|انكسر|فقد|تعذر|قطع |ادعي|يزعم|من دون"
)
SHIFT = re.compile(
    r"^([وف]?(?:حين|عندما|عند |فاذا|اليوم|اخيرا|حتي|ثم |اكتشف|اتضح|تبين|اكتشفت|وجدت|رات|لاحظ|قلب|رأي|ظهر|عرف|كشف|اذا )|ف(?:يكتشف|تكتشف|تعرف|يعرف|وجد|قرر|اختار|عاد|قلب|اعاد|اتضح|راي|عاد|رفعت|تعود))"
)
BREAKS = r"[،؛,.!؟?\n…]+|\s+(?=(?:ولكن|لكن(?:ه|ها|هم)?|فجأة|حتى(?= (?:رأ|سمع|شاهد|وجد|تبي|اكتشف|لمح|ظهر|أدرك))|ثم|عندما|حين|غير أن|إلا أن|واليوم|فإذا|ليكتشف|لتكتشف|فاكتشف|فتكتشف|فيكتشف|فتعود|فيعود|فرأى|فرأت|فلاحظ|فوجد|فقرّر|فقررت|فاتضح|فتبيّن|فاختار|فاختارت|فترددت|فتوقّف|فأعادته|فأعاده|فوجدت|فقرر|فقررت|فأدرك|فأدركت)\s)"
WORD = re.compile(r"[\u0621-\u063a\u0641-\u064a\u064b-\u065f\u0670\u0671]+")
STOP = set(
    fold(
        "من في على عند ان يا الى لكن ما مع وراء حتى داخل فوق تحت بينما هناك الذي التي فهذا هذه هذا بها وفي كان كانت تكون صار صارت بدأ كل عندها الآن كانوا جدا ثم مرة قريبا بعيد خلال ثلاث احد قبل بعد سمع سمعت لم يسمع رأى رأت غير اليوم بنفس نفس وجد وجدت إلا على يد عندها أحد لحظة بين مرة كلما معه عن كيف لو كي أي شيء ذلك لا أيها نحو فتح أولا أول آخر يجد منه منها نفسه نفسها يكون أخرى جديد صوت أمام إلى عند ثم وقد الآن في حين حينها كلما يخاف خاف عند تلك تراه اسم يوم قرب دون منه القديم القديمة منه رأيت رجل ولد طفل طفلة امرأة فتاة شاب وراء بينما بعدما انهم احدهم ذلك قصة نريد كما به قد هو هي منه لها له حوله عندنا عليهم حقا معا نفسه هن هم أنفسهم ليل ليلة نهار"
    ).split()
)
# Semantic types, never topic- or title-to-treatment lookup.
OBJECTS = r"شراع|مجداف|قمرية|قمريه|سجادة|صفارة|قنينة|دور|لوح|منديل|محراث|حافلة|قطار|رمانة|لوح|مصباح|قفص|جرس|مفتاح|رغيف|خاتم|رقعة|رقعه|سلة|زجاجة|قنينة|مرآة|مراة|ساعة|صندوق|جرار|جرة|ستارة|قميص|دفتر|صورة|خريطة|عربة|حذاء|مقعد|كرسي|طائرة|بطاقة|منديل|شال|كتاب|رسالة|شجرة|مصباح|زر|كبريت|حبل|نافذة|ضوء|شمعة|قارب|جسر|دلو|حقيبة|امانة|حجر|ورقة|شريط|لعبة|طرد|قلم|وشاح|سوار|قبعة|مسمار|ثوب|مرايا|برعم|زهرة|بذرة|سفينة|منارة|كوب|قطرة|كيس|جناح|شمعة|قطار|مركب|بئر|سجادة|باب|دراجة|راديو|مذياع|هاتف|جدار|سقف|سراج|حقيبة|جناح|رداء|حافلة|خروف|شباك|مزهرية|قدر|تمرة|شتلة|عصفور|ظل|خيط|لوحة|نافورة|نبتة|وشم|قماش|مطرقة|عصا|حجر|حليب|نقش|حافظة|مظلة|دمية|مرساة|دمعة|قمح|صحن|حقل|ماء|واد|طريق|بركة|مصعد|نافذة|كعكة|نظارة|جبل|مركبة|مذكرة|مطر|جريدة|سور|نافذة"
OBJECT = re.compile(
    r"^(?:[وفبلك]?ال|[وفبلك]?)(" + OBJECTS + r")(?:ه|ها|هم|ا|ي|ين|ان)?$"
)
PEOPLE = re.compile(
    r"^(?:ال)?(?:حارس|راعي|[خح]باز|صانع|مزارع|معلم|طفل|جار|تاجر|بنت|طفلة|بائع|خياط|نجار|جدة|بحار|جد|بائع|عامل|سائق|مدرس|مهندس|طبيب|حداد|ساعي|فتاة|امرأة|ولد|رجل|فتى|رسام|امراة|فتي|صبي|فتاة|فتاه|طالب|صياد|ام|اب|صاحب|صانع|طباخ|بقال|خزاف|صائغ|خادمة|فتاة|شرطي|تلميذ)ة?$"
)
VERB = re.compile(
    r"^(?:تنفض|ينفض|ينتظر|وضع|وضعت|ناول|ناولت|وقفت|نهض|نزل|نزلت|سار|سارت|توقفت|جلس|رسمت|ترسم|ابحر|اراد|اصرت|اصر|سمع|وجد|حمل|شاهد|تجر|يجر|انتظر|ارتدي|انتظرت|جلس|رفض|خب[اأ]|طلب|عثر|قام|خرج|حاول|وعد|اخذ|اعاد|نهض|فتح|يجد|راي|عاد|عاتب|تمشي|يعثر|تعثر|يلمح|تلمح|قال|تقرع|يقرع|تطرق|يطرق|تحمل|يحمل|ترسم|يرسم|وقفت|يبحث|تبحث|تجد|درس|وقف|تريد|يريد|زرع|لعب|لاحظ|ركض|اسرع|فقد|يقرر|قررت|قرر|راي|سمح|اخذ|ارتدت|تلتقط|يحتفظ|يركب|تخفي|يخفي|تكتب|يكتب|نام|يستيقظ|استيقظ|فوجئ|يفتح|ترفع|اخفي|اختار|يسال|اصبح|تمزق|حلم|بدا|اعطي|يحاول|تدخل|ركب|يستعد)(?:ت|تْ)?$"
)


def units(b):
    """Unmodified pieces of the owner's synopsis, in order. Never use a goal as a plot fact."""
    parts = []
    for field in ("idea" if b["idea"] else "topic", "turn"):
        if field == "idea" and b.get("verbatim"):
            # The owner controls paragraph boundaries. Keep internal punctuation verbatim.
            parts.extend(
                {"field": field, "text": t}
                for t in re.split(r"(?<=[.!؟])\s+|\s*\|\s*", b[field])
                if t
            )
            continue
        for a in re.split(BREAKS, b[field]):
            value = a.strip(" -")
            if value:
                parts.append({"field": field, "text": value})
    return parts


def lexeme(word):
    word = fold(word)
    match = OBJECT.fullmatch(word)
    if match:
        return match[1]
    return re.sub(r"^(?:[وفبكل]?ال|لل)", "", word)


def tokens(text):
    return [lexeme(x) for x in WORD.findall(text) if len(x) > 2 and fold(x) not in STOP]


def anchor(text, hero):
    """Prefer a photographed prop in the premise, never a noun from the ending."""
    candidates = WORD.findall(text)
    # A directly held or transported object outranks the setting of the action.
    held = re.search(
        r"(?:يحمل|تحمل|تمسك|يمسك|بيده|بيدها|يحفظ له|تحفظ له)\s+(?:[ء-ي]+\s+)?([ء-ي\u064b-\u065f]+)",
        text,
    )
    if held:
        for noun in WORD.findall(held[0])[1:]:
            if noun != hero and OBJECT.fullmatch(fold(noun)):
                return noun
    for word in candidates:
        if (
            OBJECT.fullmatch(fold(word))
            and word != hero
            and fold(word) not in {"الدوران"}
        ):
            return word
    for word in candidates:
        if (
            fold(word).startswith("ال")
            and fold(word) not in STOP
            and word != hero
            and len(word) > 4
        ):
            return word
    return ""


def protagonist(text):
    words = WORD.findall(text)
    if not words:
        return ""
    start = 1 if VERB.fullmatch(fold(words[0])) else 0
    if len(words) > start:
        w = words[start]
        if PEOPLE.fullmatch(fold(w)):
            if (
                start + 1 < len(words)
                and fold(w) in {"صانع", "راعي", "بائع", "صاحب", "ساعي"}
                and words[start + 1].startswith("ال")
            ):
                return w + " " + words[start + 1]
            return w
        if (
            (start or len(words) > 1 and VERB.fullmatch(fold(words[1])))
            and len(w) >= 3
            and fold(w) not in STOP
            and not OBJECT.fullmatch(fold(w))
        ):
            return w
    return ""


def signals(parts):
    text = fold(" ".join(p["text"] for p in parts))
    # Keep the name يحيى distinct from the inflected verb يحيي.
    if "يحيى" in " ".join(p["text"] for p in parts):
        text = re.sub(r"\bيحيي\b", "", text)
    scores = Counter()
    hits = {}
    for key, pairs in SIGNALS.items():
        for weight, rx in pairs:
            m = re.search(rx, text)
            if m:
                scores[key] += weight
                hits.setdefault(key, m[0])
    if hits.get("journey") in ("مسافة", "مسافه") and re.search(
        "اطول|اقصر|اكبر|اضيق|اوسع", text
    ):
        scores.pop("journey", None)
        scores["reversal"] += 6
    if scores["repeat"] >= 6 and re.search("كل (?:صباح|مساء|يوم)", text):
        scores["repeat"] += 2
    if scores.get("absence", 0) < 9:
        scores.pop("absence", None)
    else:
        scores.pop("sound", None)
    # In a time jump, an object repaired in the present can simply link two periods.
    if scores["memory"] >= 6:
        scores["memory"] += 3
    return scores, hits


def pivot(parts, method):
    n = len(parts)
    if n == 1:
        return None
    if parts[-1]["field"] == "turn":
        return next(k for k, x in enumerate(parts) if x["field"] == "turn")
    if method == "reversal" and re.match("كان|كانت|اتضح", fold(parts[-1]["text"])):
        return n - 1
    if method == "secret" and re.match(
        r"^(?:عندها|فاذا|حتي|حينها|و?ثم|ظهر)", fold(parts[-1]["text"])
    ):
        return n - 1
    if n >= 9:
        decisive = [
            j
            for j, x in enumerate(parts)
            if j >= n * 0.68
            and re.search(
                "اكتشف|انكشف|اتضح|تبين|فاذا|اخيرا|ظهرت|عرفت|انفتح|وجدت|انفرج",
                fold(x["text"]),
            )
        ]
        return decisive[-1] if decisive else n - 1
    if method == "repair" and n > 3:
        for k, p in enumerate(parts[2:], 2):
            if re.search(
                r"^(?:ضم|جمع|ربط|اصلح|بدأ|لصق|ثبت|خاط|زرع|وصل|اعاد|استبدل)",
                fold(p["text"]),
            ):
                return k
    if method == "clue":
        for k, p in enumerate(parts[1:], 1):
            if k < n - 1 and re.search(
                r"(?:طلب|سال|يطلب|اختبر).*(?:وصف|علامة|اثبات)", fold(p["text"])
            ):
                continue
            if re.search(r"وصف|علامة|اثبت|برهن|بصمة", fold(p["text"])):
                return k
    marks = [
        k
        for k, p in enumerate(parts)
        if k >= max(1, n // 2) and SHIFT.search(fold(p["text"]))
    ]
    return marks[-1] if marks else n - 1


def protected_method(b, info):
    if info["route"] == "documentary":
        return (
            "compare"
            if re.search(
                "صورت|صورة|لوحت|رسم|نسخت|وثيقت|خريطت",
                fold(b["idea"] + " " + b["topic"]),
            )
            else "record"
        )
    questions = " ".join(info["research"]["questions"]) if info["research"] else ""
    subject = fold(" ".join([b["idea"], b["goal"], b["topic"]]))
    if info["route"] == "ziydia":
        if "القصص القرآنية" in info["categories"]:
            if re.search("نوي|نية|عزم|قصد|وقوع|قطاف", subject + " " + fold(questions)):
                return "intent"
            if re.search("حوار|قول|قال|نداء|كلام", subject):
                return "voices"
            return "word"
        if re.search("تاريخ|سيرة|ولادة|نشاة|زمان", subject):
            return "record"
        return "voices"
    return "record"


def compact(parts, k):
    return "، ".join(x["text"] for x in parts[k:]) if k is not None else ""


def read_request(b, info):
    parts = units(b)
    fiction = info["route"] == "fiction"
    scores, hits = signals(parts) if fiction else (Counter(), {})
    key = (
        (
            scores.most_common(1)[0][0]
            if scores and max(scores.values()) >= 3
            else "action"
        )
        if fiction
        else protected_method(b, info)
    )
    if key == "sound" and b["presentation"]["voice"] == "صامت":
        key = "gesture"
    start = parts[0]["text"] if parts else b["topic"]
    lead = (b["lead"] or protagonist(start)) if fiction else ""
    prop = b["motif"] or anchor(start, lead)
    if not b["motif"] and prop and prop in lead:
        prop = ""
    cut = pivot(parts, key) if fiction else None
    if fiction and len(parts) >= 9:
        from .sequence import actors, motif

        prefix = parts[:cut]
        names = actors(prefix)
        early = " ".join(x["text"] for x in prefix[:4])
        if not b["lead"] and not lead:
            lead = next((name for name in names if name in early), "")
        if not b["motif"] and (not prop or not OBJECT.fullmatch(fold(prop))):
            prop = motif(prefix, lead) or prop
    prompt = compact(parts, cut)
    pressure = next(
        (x["text"] for x in parts[1:cut] if FRICTION.search(fold(x["text"]))), ""
    )
    if not pressure and cut and FRICTION.search(fold(start)):
        pressure = start
    if not pressure and cut and cut > 1:
        pressure = parts[cut - 1]["text"]
    actual = fold(start)
    sparse = (
        fiction
        and not b["idea"]
        and not b["turn"]
        and key == "action"
        and not re.search(
            r"يت|تحاول|يحاول|يطلب|ينقذ|تريد|يريد|قرر|يبحث|تبحث|ينتظر|وجد|صنع|زرع|تعيد|تكتشف|يصنع|راعي |رجل |طفل |فتاة |امرأة ",
            actual,
        )
        and len(actual.split()) < 6
    )
    if not parts:
        sparse = True
        parts = [{"field": "topic", "text": b["topic"]}]
    if not fiction:
        pressure = prompt = ""
        # The topic is a search lead. Even the suggested actor stays outside the story.
        start = b["topic"]
        prop = ""
    if (
        not b["idea"]
        and fiction
        and len(actual.split()) <= 2
        and not b["turn"]
        and not b["lead"]
    ):
        sparse = True
    return {
        "method": key,
        "source": "owner" if b["idea"] else "title",
        "parts": parts,
        "premise": start,
        "lead": lead,
        "prop": prop,
        "pivot": cut,
        "pressure": pressure,
        "turn": prompt,
        "trigger": hits.get(key, ""),
        "alternatives": [
            k for k, _ in scores.most_common() if scores[k] >= 3 and k != key
        ][:2],
        "insufficient": sparse,
        "is_fiction": fiction,
    }
