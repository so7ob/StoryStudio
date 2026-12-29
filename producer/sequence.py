"""Read long-form Arabic sequences by local evidence, keeping future revelations off the stage."""

import re
from collections import Counter, defaultdict

from .creative import short
from .reading import OBJECT, PEOPLE, STOP, VERB, WORD, fold, lexeme

# A name in the opening has to reappear as an actor or in reported speech.
NARRATIVE_VERB = re.compile(
    r"^(?:و|ف)?(?:امسك|ازاح|اقترب|انحن|ابعد|مد|حفر|الصق|سال|ثن|طلب|نادي|نادا|ملا|اغلق|حشا|اكمل|بكي|لمح|ابتسم|اشار|شاهد|هتف|تذكر|ناد|عاد|غادر|جمع|غسل|انتبه|توقف|رسم|انطلق|طلب|احتفظ|راح|شعر|استمع|بدا|فتح|وضع|رفع|ادار|صعد|سجل|فكر|دفع|اخرج|نزل|اوما|تسلل|وقف|افاق)(?:ت|ا|تها?|ه|ها)?$"
)


def actors(parts):
    mentions = Counter()
    agents = Counter()
    labels = {}
    for part in parts:
        words = WORD.findall(part["text"])
        for j, w in enumerate(words):
            key = fold(w)
            if (
                len(key) < 3
                or key in STOP
                or OBJECT.fullmatch(key)
                or VERB.fullmatch(key)
            ):
                continue
            if key.startswith(("ال", "لل", "بال")) and not PEOPLE.fullmatch(key):
                continue
            mentions[key] += 1
            labels.setdefault(key, w)
            if (
                j
                and (
                    VERB.fullmatch(fold(words[j - 1]))
                    or NARRATIVE_VERB.fullmatch(fold(words[j - 1]))
                )
                or j + 1 < len(words)
                and VERB.fullmatch(fold(words[j + 1]))
            ):
                agents[key] += 1
    return [
        labels[k]
        for k, n in agents.most_common()
        if mentions[k] >= 2 and (n >= 2 or PEOPLE.fullmatch(k))
    ]


def motif(parts, hero):
    objects = defaultdict(list)
    for j, part in enumerate(parts):
        for raw in WORD.findall(part["text"]):
            if raw != hero and OBJECT.fullmatch(fold(raw)):
                objects[lexeme(raw)].append((j, raw))
    # The opening object must be present in one of the introductory lines.
    choices = [rows for rows in objects.values() if rows[0][0] < 3 and len(rows) > 1]
    if choices:
        first = max(
            choices, key=lambda rows: (rows[-1][0] - rows[0][0], len(rows), -rows[0][0])
        )[0]
        return first[1]
    return ""


def sentence_focus(text):
    return next((w for w in WORD.findall(text) if OBJECT.fullmatch(fold(w))), "")


# Match actions, not substrings in names or nouns such as «موعد».
OBSERVATIONS = [
    (
        r"لم (?:تسمع|يسمع)|صمت|غاب الصوت|بلا صوت",
        "أبقِ الكادر ثابتًا واترك غياب الإشارة يأخذ زمنه.",
        "توقّف",
    ),
    (
        r"رن[تة]?|صرير|خرير|طقطق[ةت]?|صوت|سمع[توا]*|اصغي|تسمع|يسمع",
        "قدّم استجابة السمع قبل أن تحدّد مصدره في الصورة.",
        "سماع",
    ),
    (
        r"راي|رات|راقب[توا]*|نظر[توا]*|التفت[توا]*|تامل[توا]*|لاحظ[توا]*|لمح[توا]*",
        "ابدأ بمحور النظرة ثم اتّبعه إلى ما يجيزه السطر.",
        "نظرة",
    ),
    (
        r"وعد[ته]*|عاهد[ته]*|تردد[توا]*|طلب[توا]*",
        "ثبّت لحظة الاختيار قبل الانتقال إلى الاستجابة.",
        "اختيار",
    ),
    (
        r"قال[توا]*|سال[توهام]*|اجاب[توا]*|ناد[ايتوهام]*|اشار[توا]*|ابلغ[توا]*",
        "اتبع اتجاه الخطاب ولا تضف جوابًا أو حوارًا.",
        "قول",
    ),
    (
        r"ارتجف[توا]*|حرك[توا]*|تحرك[توا]*|اهتز[توا]*|تهتز|دارت|تدور|يرتعش",
        "قارن الحركة الصغيرة بحافة ثابتة في الخلفية.",
        "حركة",
    ),
    (
        r"اخذ[توا]*|حمل[توا]*|وضع[توهام]*|امسك[توا]*|رفع[توا]*|التقط[توا]*|سحب[توا]*|ازاح[توا]*|خلع[توا]*|حفر[توا]*|ابعد[توا]*|مد[توا]*",
        "اتبَع اليد من اقترابها إلى آخر نقطة تماس.",
        "يد",
    ),
    (
        r"جاف[اة]*|يابس[اة]*|بارد[ةا]*|برودة|وخز[تهام]*|تراب|طين",
        "اقترب من ملمس السطح. تجنّب اختراع سبب حالته.",
        "ملمس",
    ),
    (
        r"انحن[يتوا]*|رسم[توا]*|خط[توا]*|فرد[توا]*|تتابع[توا]*|دوائر|مسافة|دائرة",
        "استخدم كادرًا علويًا يحفظ الاتجاه بين المواضع المذكورة.",
        "موضع",
    ),
    (
        r"فتح[توا]*|كشف[توا]*|اخرج[توا]*|انكشف[توا]*|ظهر[توا]*|فاذا",
        "أظهر التفصيل الجديد على آخر كلمة من الجملة.",
        "ظهور",
    ),
    (
        r"خاط[توا]*|رتق[توا]*|ربط[توا]*|ثبت[توا]*|حشا|ثنت|ملا[توا]*",
        "اعزل نقطة التماس، ثم اتسع بمقدار التغيّر الحاصل.",
        "تغيير",
    ),
    (
        r"مشي|سار[توا]*|ركض[توا]*|وصل[توا]*|عاد[توا]*|خرج[توا]*|صعد[توا]*|نزل[توا]*|تبع[توهام]*|تابع[توا]*|عبر[توا]*|اقترب[توا]*|سبقت|تنساب|طفت|تنزلق|يتسرب",
        "حافظ على اتجاه السير عند القطع واترك مساحة للحركة.",
        "اتجاه",
    ),
    (r"تذكر[توا]*|الامس|زمان", "ثبّت علامة تربط الحاضر بوقت التذكر.", "ذكرى"),
    (
        r"انتظر[توا]*|تاخر[توا]*|وقف[توا]*|غاب[توا]*|اختف[يتوا]*|لحظة",
        "اترك جهة الانتظار فارغة حتى تتبدل الحالة.",
        "انتظار",
    ),
    (
        r"خاف[توا]*|حزن[توا]*|فرح[توا]*|ابتسم[توا]*",
        "ابدأ بتغير التعبير دون إضافة حوار.",
        "انفعال",
    ),
    (
        r"الجمعة|الصباح|فجر|غدا|الليل|المساء",
        "هيّئ وقت المشهد بدرجة الضوء ودع الحركة تستقر.",
        "زمن",
    ),
    (
        r"عند|محاذاة|تحت|حافة|فناء|منعطف|فوق|خلف|وراء|بين|طرف",
        "حافظ على اتجاه النظر والمسافة بين العناصر المكانية.",
        "حيّز",
    ),
    (r"كيف|اين|لماذا|متي|هل", "اترك للمشاهد لحظة لتركيب السؤال، وأجّل الجواب.", "سؤال"),
]
PATTERNS = [(re.compile(r"\b[وف]?(?:" + k + r")\b"), v, n) for k, v, n in OBSERVATIONS]


def shot(text, stage, concept, people):
    raw = fold(text)
    who = [
        a for a in people if re.search(r"\b[وفلب]?" + re.escape(fold(a)) + r"\b", raw)
    ]
    item = sentence_focus(text)
    hit = next(((v, n) for rx, v, n in PATTERNS if rx.search(raw)), None)
    if hit:
        cue, kind = hit
    else:
        cue = (
            concept["start"]
            if stage < 2
            else concept["hold"]
            if stage < 5
            else concept["close"]
        )
        kind = "استمرار"
    detail = item or (" و".join(who) if who else "")
    if detail:
        cue += " بؤرة الكادر «" + detail + "»."
    return {
        "direction": cue,
        "focus": kind + " · " + (detail or short(text, 56)),
        "prop": item,
        "who": " و".join(who),
        "kind": kind,
    }
