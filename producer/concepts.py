"""Auditable visual recipes. Rank by concrete fit signals, never by fabricated quality."""

from .creative import short
from .reading import fold
from .treatments import METHODS

# Name | applicable story mechanisms | lens | family | opening | withholding | return
_RECIPES = """إصغاء خارج الإطار|sound absence|gaze|witness|أبقِ جهة النداء خالية.|ثبّت أول التفاتة قبل أن تتحرك الكاميرا.|ارجع إلى جهة النداء وهي مفهومة.
أثر قبل السبب|sound secret|object|detail|ابدأ بما يمكن رصده من الأثر وحده.|انقل الانتباه من المتأثر إلى حد الكادر.|اجمع الأثر والسبب بعد انكشاف الصلة.
الفاصل الصامت|absence gesture|space|distance|حدّد موضع الإشارة المنتظرة.|أطل فراغًا في الزمن المفترض لوصولها.|خَلِّ الصورة تشرح البديل.
ترقّب مشترك|absence race|gaze|adaptive|ضع المشاهد في انتظار الشخصية.|لا تقطع حين يوشك الانتظار أن ينتهي.|اختم على أول إشارة تغيّر الاستجابة.
سؤال المكان|journey sound|space|distance|حدّد حدود المكان دون الطرف الآخر.|أبق وجهة الحركة ثابتة عند القطع.|اتّسع حتى تُقرأ الصلة بين الموضعين.
قلب المسار|journey reversal|space|echo|احفظ اتجاه الخروج من اللقطة الأولى.|ثبّت المحور ودَع الحاجز يقطع المسار.|قابل نقطة النهاية بموضع البداية.
قرب يضلّل|clue secret|object|detail|اقتطع الجزء المألوف من التفصيل.|أخفِ الحافة التي تمنح الجواب.|ضع الجزء في كلّه لحظة المطابقة.
اختبار الدليل|clue|hand|adaptive|أظهر موضع الخلاف دون ترجيح.|انتظر اكتمال الوصف قبل اختبار صحته.|اترك وقتًا لمقارنة الادعاء بما شوهد.
تكافؤ الروايتين|clue promise|space|distance|وازن بين طرفي المسألة بصريًا.|ثبّت الإضاءة والمقياس على الطرفين.|انقل الثقل إلى الفعل الفاصل وحده.
عين الباحث|clue secret|gaze|witness|ابدأ بما تراه الشخصية فقط.|اقطع من النظرة إلى مجالها دون استباق.|أعد الصورة كما صارت مفهومة الآن.
تردّد اليد|promise gesture|hand|witness|دع اليد تستقر قرب موضع القرار.|احبس آخر حركة قبل الاختيار.|اتبع اليد حتى نهاية الفعل.
كلفة الوعد|promise|object|detail|ثبّت موضع الأمانة داخل الكادر.|قابل ثباتها بإغراء التغيير.|أرِ ما آل إليه موضعها.
كفّتا الاختيار|promise reversal|hand|adaptive|خصّص لكل احتمال جهة.|أبقِ اليد في المنتصف عند التردد.|ليظهر رجحان الخيار بالحركة.
ما بقي ثابتًا|promise memory|object|echo|ثبّت علامة الوعد أو الذكرى.|غيّر السياق حول العلامة دون تحريكها.|قارِن ثبات العلامة بما تبدّل حولها.
صورتان وزمنان|memory|space|echo|اختر حدًا مشتركًا بين الزمنين.|اعبر الحد عند كلمة التذكّر.|عد عبر الحد نفسه عند الرجوع للحاضر.
ذاكرة الملمس|memory repair|hand|detail|قرّب الملمس الذي يقود إلى التذكّر.|احتفظ بالملمس بين صورتين.|اكشف أثره على القرار الأخير.
صدى النظرة|memory reversal|gaze|witness|احفظ اتجاه النظرة في الحاضر.|غيّر ما يُرى في اتجاهها لا موضع العين.|ارجع إلى النظرة وقد تبدّل مدلولها.
الخلل ثم الإصلاح|repair|object|adaptive|اعرض موضع العطب دون حل مقترح.|اتبع حافة التغيّر ولا تخفِ العائق.|اختبر الفرق من زاوية موضع العطب.
خطّ الوصل|repair|hand|detail|ابدأ بالحافتين المنفصلتين.|أظهر فعل الربط إن ورد وعلّق النتيجة.|اتسع من نقطة الاتصال إلى الكل.
انتهاء المهلة|race journey|space|adaptive|ثبّت علامة قرب المهلة الواردة في النص.|قصّر الانتقالات مع بقاء العبارة مقروءة.|اترك لحظة سكون بعد الحسم.
اتساع العائق|journey race|space|distance|صغّر الشخصية أمام المسافة.|قسّم المسار على العوائق المذكورة.|أظهر ما بقي من الطريق.
تكرار مع فارق|repeat|object|echo|احفظ التكوين وقيمة التفصيل الأولى.|كرّر الفعل بعدد ورود محاولاته فقط.|غيّر التفصيل المفسّر عند المحاولة الأخيرة.
توقيت المفارقة|repeat reversal|gaze|witness|ابدأ بتوقّع طبيعي.|أخّر رد الفعل مقدار نبضة بعد التغيّر.|دَع المفارقة تنهي اللقطة.
خارج مجال البصر|secret repeat|gaze|adaptive|ثبّت حد ما تعرفه الشخصية.|تحرّك معها دون تجاوز مجالها.|وسّع المجال لحظة الاكتشاف.
إطار داخل إطار|secret sound|space|distance|استعمل حاجزًا ورد في الموجز كحد للصورة.|أبقِ ما خلفه مجهولًا.|أعد قراءة الحد بعد كشف الجهة الأخرى.
إبطال التوقع|reversal|object|adaptive|حدّد ما يظنه المشاهد من البداية.|ثبّت ظاهر المشهد من دون إضافة تفسير.|استعد التكوين بعد سقوط التوقّع.
الدائرة المغلقة|reversal journey|space|echo|اختر علامة يستطيع المشاهد تمييزها.|اترك مسافة كافية لنسيانها مؤقتًا.|أبرز ما يربط النهاية بالبداية.
تعليق الاستجابة|gesture action|gaze|witness|ابدأ بتغير صغير في التعبير.|دع النظرة تسبق الفعل.|أظهر أثر الحركة بهدوء.
تعاقب الأفعال|action repair|hand|adaptive|ابدأ بأول فعل صريح.|اربط نهاية كل فعل ببداية التالي.|اختم على أثر آخر فعل معلوم.
تكوين من مستويين|action journey|space|distance|ضع الفعل في المقدمة وسياقه خلفه.|بدّل الأولوية بين المستويين.|اجمعهما من جديد لتوضيح العلاقة.
مقابلة الحركة بالسكون|gesture sound|hand|detail|ابدأ بسكون موضع الحركة.|اعزل الحركة الأولى عن الخلفية.|قارن موضع الاستقرار بالوضع الأول.
نظرة المشاهد|action clue|gaze|witness|دع المشاهد يفحص ما تراه الشخصية.|افصل التوقّع عن ظهور الجواب بوقفة.|أكّد الإجابة من دون تسمية الزائد.
تفصيل يتغيّر|action memory|object|detail|أبرز تفصيلًا متاحًا من أول سطر.|كرّر موضعه عند كل تغير جوهري.|أرِ أثر التحوّل على قراءته.
عودة بصرية|action reversal|object|echo|اختر حدود أول صورة لتعود إليها.|غيّر ترتيب الانتباه مع حفظ المكان.|دع آخر لقطة تستدعي الأولى.
إيقاع الجملة|action race|hand|adaptive|زامن الدخول مع الفعل الأول.|انتظر اكتمال كل وحدة لغوية قبل القطع.|أعطِ آخر فعل وقتًا لقراءته.
من الكل إلى الجزء|action gesture|space|distance|عرّف المشاهد ببيئة الحدث.|ضيّق نطاق النظر عند التحول.|اترك التفصيل الأخير في سياقه."""
RECIPES = [line.split("|") for line in _RECIPES.splitlines()]
CRITERIA = (
    "ملاءمة الحدث",
    "البؤرة",
    "الموضوع المرئي",
    "الشخصية",
    "العائق",
    "موضع التحول",
    "وضوح ترتيب الأفعال",
    "ملاءمة الصمت",
    "الجمهور",
    "وقفة زمنية",
    "تجنّب الحرق اللفظي",
    "الدائرة الختامية",
    "توزيع الراوي",
    "صلاحية زاوية النظر",
    "جدة المنهج",
)
COUNTS = {
    "professional": (20, 10, 5),
    "single": (1, 1, 1),
    "fast": (6, 3, 2),
    "standard": (12, 6, 3),
    "extended": (30, 16, 5),
    "survey": (36, 18, 5),
    "manual": (1, 1, 1),
}
PHASES = [
    "قراءة",
    "ضبط القيود",
    "تحديد نقطة التوتر",
    "اختيار المناهج",
    "توليد البدائل",
    "تدقيق المصدر",
    "تطوير المرشحين",
    "المفاضلة",
    "اختيار زاوية",
    "صياغة إخراجية",
]


def pitch(s):
    i, b = s["info"], s["brief"]
    r = i["reading"]
    p = b["presentation"]
    method = r["method"]
    anchor = short(r["premise"], 78)
    focus = r["lead"] if method in ("sound", "absence") else r["prop"] or r["lead"]
    focus = focus or "أول فعل مرئي"
    recent = i.get("patterns", {}).get("recent", [])
    mode = b["exploration_mode"]
    n, k, m = COUNTS[mode]
    selected = b["method_code"]
    if b["freedom"] <= 1:
        n = k = m = 1
    all_rows = []
    for j, (name, applies, lens, family, start, hold, end) in enumerate(RECIPES, 1):
        flags = [
            method in applies.split(),
            lens == r["lens_key"],
            bool(r["prop"]) or lens != "object",
            bool(r["lead"]) or family != "witness",
            bool(r["pressure"]),
            bool(r["turn"]),
            len(r["parts"]) > 1,
            p["voice"] != "صامت" or "سمع" not in start + hold,
            b["audience"] not in ("early", "child") or lens in ("object", "hand"),
            i["estimates"]["seconds_per_panel"] >= 2,
            not r["turn"] or r["turn"] not in start + hold,
            p["ending"] != "خاتمة دائرية" or family == "echo",
            p["host"] != "صوت دون ظهور" or "الراوي" not in start,
            lens in r["lenses"],
            j not in recent,
        ]
        rank = sum(
            int(x) * w
            for x, w in zip(
                flags, (18, 3, 3, 2, 1, 2, 2, 3, 2, 1, 5, 2, 2, 3, 5), strict=True
            )
        )
        all_rows.append(
            {
                "code": j,
                "name": name,
                "mechanism": method,
                "family": family,
                "lens": lens,
                "support": [key for key, v in zip(CRITERIA, flags, strict=True) if v],
                "rank": rank,
                "start": start,
                "hold": hold,
                "close": end,
            }
        )
    all_rows.sort(key=lambda x: (x["code"] == selected, x["rank"]), reverse=True)
    chosen = next((x for x in all_rows if x["code"] == selected), None)
    family_target = b["approach"]
    if not chosen:
        chosen = (
            next(x for x in all_rows if x["family"] == family_target)
            if family_target != "adaptive"
            else all_rows[0]
        )
    # Retain an alternative for every visual family before taking more in the same family.
    pool = [chosen]
    for family in ("adaptive", "witness", "detail", "echo", "distance"):
        if not any(x["family"] == family for x in pool):
            pool.append(next(x for x in all_rows if x["family"] == family))
    pool.extend(x for x in all_rows if x not in pool)
    developed = []
    for x in pool[:k]:
        desc = METHODS[method]
        developed.append(
            {
                **x,
                "anchor": anchor,
                "hero": r["lead"],
                "object": focus,
                "obstacle": short(r["pressure"] or r["premise"], 75),
                "turn": short(r["turn"], 95),
                "conceal": desc.exclude,
                "question": r["question"],
                "goal": b["goal"],
                "viewer": r["feeling"],
                "timing": i["estimates"]["seconds"],
                "count": i["estimates"]["panels"],
                "host": p["host"],
                "voice": p["voice"],
                "format": p["frame"],
                "priority": "أولوية اختيار المالك"
                if selected == x["code"]
                else "ترجيح تخطيطي من قرائن الموجز",
            }
        )
    return {
        "mode": mode,
        "phases": PHASES,
        "criteria": list(CRITERIA),
        "candidates": pool[:n],
        "developed": developed,
        "finalists": developed[:m],
        "selected": chosen,
        "originality_check": bool(recent),
        "scope": "تقدير ملاءمة داخل الاستكشاف. لا يمثل درجة إبداعية.",
    }


def arcs(r, boards):
    # Explicit and interpretive layers never share a factual attribution.
    changes = []
    for j, p in enumerate(r["parts"]):
        text = fold(p["text"])
        leading = text.partition(" ")[0]
        relation = "بداية" if not j else "تعاقب"
        if leading in {"لان", "لانه", "لانها", "بسبب", "لذلك", "ولهذا"}:
            relation = "سبب مصرّح به"
        elif leading.startswith(("لكن", "ولكن", "غير", "رغم")):
            relation = "استدراك"
        elif j == r["pivot"]:
            relation = "تحوّل مقترح"
        changes.append(
            {
                "index": j + 1,
                "text": p["text"],
                "relation": relation,
                "previous": j or None,
                "shown": [c["id"] for c in boards if j + 1 in c["refs"]],
            }
        )
    behavior = [
        {
            "board": c["id"],
            "actor": c["cast"],
            "meaning": short(c["meaning"] or c["action"], 90),
            "emotion": c["state"],
            "body": c["body"],
            "viewer": "يبحث عن إجابة"
            if c["scene"] in ("S01", "S02")
            else "يختبر توقعه"
            if c["scene"] in ("S03", "S04", "S05")
            else "يراجع فهمه"
            if r["turn"]
            else "ينتظر إكمالًا",
        }
        for c in boards
    ]
    return {
        "events": changes,
        "experience": behavior,
        "limits": "ترتيب الأحداث من النص. السببية غير المصرّح بها والتعبيرات والمشاعر مقترحات إخراجية.",
    }
