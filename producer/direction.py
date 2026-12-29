"""Direct the host, not historical characters. No scene describes an unverified event."""

from .controls import MENU

# These are pose instructions, never motions attributed to a person in a source.
GESTURES = {
    "ask": (
        "كف مفتوحة إلى أعلى",
        "ميل خفيف بالرأس نحو السؤال",
        "رفع الكفين بقدر متساوٍ",
        "الاقتراب قليلًا من المشاهد",
        "ضم الأصابع ثم فتحها",
    ),
    "attention": (
        "التفاتة نحو جانب الكادر",
        "إمالة الأذن نحو مصدر خارج الكادر",
        "رفع إصبع إلى مستوى الكتف",
        "توجيه الكف إلى مساحة الدلالة",
        "تثبيت النظر على نقطة واحدة",
    ),
    "weigh": (
        "موازنة كفّين على ارتفاعين",
        "تبادل النظر بين الجانبين",
        "تقريب أطراف الأصابع للتدبر",
        "إسناد الذقن برفق",
        "رسم مسارين متباعدين باليدين",
    ),
    "tension": (
        "توقف اليد في منتصف الإشارة",
        "تقريب اليدين من الصدغين",
        "قبض اليد وإرخاؤها",
        "انكماش الكتفين قليلًا",
        "تراجع نصف خطوة",
    ),
    "wait": (
        "سكون اليدين عند الخصر",
        "تثبيت الكف قبل اكتمال الإشارة",
        "إبطاء حركة الرأس ثم السكون",
        "ضم الكفين في انتظار",
        "كف أفقية تطلب التمهّل",
    ),
    "reveal": (
        "إشارة واحدة تزامن اللفظ",
        "فتح الكف نحو مركز الدلالة",
        "التنحّي عن موضع الكشف",
        "توسيع المسافة بين اليدين",
        "الانتقال من المشاهد إلى موضع الجواب بالنظر",
    ),
    "response": (
        "إيماءة قصيرة بالرأس",
        "ارتفاع الكتفين تعجّبًا",
        "خفض اليدين بعد إشارة",
        "إرجاع الرأس قليلًا",
        "وضع اليد على الصدر",
    ),
    "close": (
        "إعادة الكف إلى الصدر",
        "استعادة وضع البداية بهدوء",
        "إيماءة ختامية واحدة",
        "إراحة الكفين إلى الجانبين",
        "العودة بالنظر إلى المشاهد",
    ),
}
OPENINGS = dict(
    zip(
        MENU["opening"],
        [
            "اترك مساحة للسؤال بجوار الحكواتي. لا تعرض الجواب أو ما يكشفه في الخلفية.",
            "ابدأ بجزء من تفصيل مأذون، ثم اتسع بعد أن تتضح علاقته بالسؤال.",
            "ابدأ بالفعل المجاز واترك سببه خارج الإطار. ارجع إلى التمهيد عند أول وقفة.",
            "قابل بين احتمالين بصريين مع وسمهما كتخمين. لا تقدّم أيهما كخبر.",
            "ابدأ باستجابة السامع ثم اكشف مصدر الصوت عند ذكره فقط.",
            "استخدم بطاقة مكان وزمان فقط عند وجود سند لكل تسمية. احذف ما لم يثبت.",
            "ابدأ من مستوى عين المشاهد واترك مهلة قصيرة لتوقعه قبل الانتقال.",
            "طبّق تعليمات المالك في المدخل بقدر ما تسمح به حدود التوثيق.",
        ],
        strict=True,
    )
)
VISUAL_TESTS = (
    "شاهد اللوحة صامتة وبلا فقاعة وصف الفعل والإحساس.",
    "طابق الوصف المستقل مع العبارة ثم تحقق من أن الإيماءة تخدم الكلمة المحورية.",
    "بدّل لوحتين متشابهتين. هل يفقد السياق معناه؟",
    "قارن كل إضافة في الصورة بحدود الخبر أو بالمرجع الفني المأذون.",
    "راجع اتجاه النظر والموضع والملابس مع اللوحتين المجاورتين.",
    "افحص آخر إطار قبل الكشف وأول إطار بعده مع الصوت.",
    "صغّر العرض للهاتف وتأكد أن الفقاعة لا تحجب اليد أو الدلالة.",
    "اقرأ المنطوق والفقاعة بالتزامن وتحقق من الوقفة وحدود الجملة.",
)
ANGLES = {
    "question": (
        "السؤال ثم الدليل",
        "اعزل موضع السؤال عن الجواب وارجع إليه عند الخاتمة.",
    ),
    "detail": (
        "التفصيل ثم السياق",
        "انقل الانتباه من عنصر واحد مأذون إلى سياقه بعد ورود العبارة.",
    ),
    "compare": (
        "مقارنة المعنيين",
        "حافظ على تكوين متقارب وغيّر الإيماءة وحدها ليظهر اختلاف المعنى.",
    ),
}


def angle_keys(b):
    if b["audience"] in {"child", "early"} or set(b["audiences"]) & {"child", "early"}:
        return ["question", "detail"]
    if b["presentation"]["composition"] == "تفصيل مقرّب":
        return ["detail", "question"]
    if b["presentation"]["suspense"] in {
        "المفارقة",
        "التوقع ثم التصحيح",
        "توازٍ بين مسارين",
    }:
        return ["compare", "question"]
    return ["question", "detail", "compare"]


def design_input(b):
    """The local framing adviser may only see enumerated controls. No topic, text or notes."""
    p = b["presentation"]
    return {
        "audience": b["audience"],
        "style": b["style"],
        "opening": p["opening"],
        "suspense": p["suspense"],
        "composition": p["composition"],
        "host": p["host"],
        "frame": p["frame"],
    }


def direct(s, selected=None):
    b, info = s["brief"], s["info"]
    opts = angle_keys(b)
    key = selected if selected in opts else opts[0]
    name, rule = ANGLES[key]
    info["angle"] = {
        "key": key,
        "name": name,
        "rule": rule,
        "origin": "local_model" if selected in opts else "rules",
    }
    s["steps"][8]["instruction"] += " " + rule
    s["quality"]["visual_tests"] = list(VISUAL_TESTS)
    if b["presentation"]["voice"] == "صامت":
        s["quality"]["visual_tests"][5] = (
            "افحص الإطارين على جانبي القطع ووضوح زمن الإشارة."
        )
    if b["presentation"]["bubble"] == "بدون نص":
        s["quality"]["visual_tests"][6:] = [
            "صغّر العرض للهاتف وتحقق من وضوح نقطة الانتباه.",
            "تحقق من خلو اللوحة من أي كتابة مدمجة.",
        ]
    elif b["presentation"]["voice"] == "صامت":
        s["quality"]["visual_tests"][7] = "اختبر وضوح التسميات وزمن ظهورها دون صوت."
    p = b["presentation"]
    info["host_spec"] = {
        "appearance": p["host"],
        "identity": "حكواتي يمني بملامح مبسّطة دون تفاصيل الوجه، خارج زمن الحكاية. ثبّت اللباس والنِّسب بين اللوحات."
        if p["host"] != "صوت دون ظهور"
        else "لا يُرسم الحكواتي.",
        "gesture_count": sum(len(x) for x in GESTURES.values()),
        "safe_area": "اترك مساحة الفقاعة منفصلة عن اليد ومركز الانتباه."
        if p["bubble"] != "بدون نص"
        else "وجّه الانتباه بالتكوين وحده.",
    }
    info["direction"]["host"] += " " + info["host_spec"]["identity"]
    s["steps"][7]["instruction"] += " " + info["host_spec"]["identity"]
    if p["host"] == "صوت دون ظهور" and p["composition"] == "راوٍ ومشهد مقابل":
        info["direction"]["visual"] = info["direction"]["visual"].replace(
            "راوٍ ومشهد مقابل", "مشهد دون مقدّم"
        )
        s["steps"][8]["instruction"] = s["steps"][8]["instruction"].replace(
            "راوٍ ومشهد مقابل", "مشهد دون مقدّم"
        )
    e = info["estimates"]
    n = e["panels"]
    cells = [
        (a["name"], round(a["start"] + (a["end"] - a["start"]) * k / a["panels"], 2))
        for a in info["arc"]
        for k in range(a["panels"])
    ]
    # Rehearse adjoining panels: the cut needs testing as much as the two drawings.
    reveal = info["arc"][5]["first"] or max(1, round(0.75 * n))
    if n >= 5:
        reveal = max(3, min(n - 1, reveal))
    elif n >= 3:
        reveal = 2
    # Small requests can use a single panel for several beats.
    picks = (
        [
            (1, "ask"),
            (reveal - 1, "wait"),
            (reveal, "reveal"),
            (reveal + 1, "response"),
            (n, "close"),
        ]
        if n >= 25
        else [(1, "ask"), (max(2, reveal - 1), "wait"), (max(3, reveal), "reveal")]
    )
    question = s["suggestion"]["question"] if s["suggestion"] else info["question"]
    info["question"] = question
    info["arc"][0]["purpose"] = question
    intro = OPENINGS[p["opening"]]
    if s["suggestion"]:
        intro += " " + s["suggestion"]["visual"]
    else:
        intro += " استخدم عنوان «" + b["topic"] + "» نقطة بداية، دون رسم حدث غير محقق."
    if p["host"] == "صوت دون ظهور":
        intro = intro.replace("بجوار الحكواتي", "في الكادر")
    factual = info["route"] != "fiction"
    pivot = "اللفظ الذي أجازه المدقّق" if factual else "اللفظ الذي يجيب عن السؤال"
    if key == "detail":
        pivot += "، مع إظهار التفصيل في سياقه"
    if key == "compare":
        pivot += "، مع استعادة التكوين السابق لبيان الفارق"
    beats = {
        "ask": (
            "افتتاح",
            question,
            intro,
            "الجواب وأي تفصيل لم يُجز",
            "هل تُفهم نبرة السؤال من التكوين؟",
            "focus",
        ),
        "wait": (
            "قبل الكشف",
            "آخر وقفة قبل الجواب",
            "احتفظ بالتكوين ولا تنقل التركيز إلى موضع الجواب بعد. "
            + p["suspense"]
            + ".",
            "الجواب ولو بالتلميح في الخلفية",
            "هل تبقى الإجابة مجهولة عند إخفاء اللوحة التالية؟",
            "pause",
        ),
        "reveal": (
            "الكشف",
            pivot,
            "غيّر نقطة التركيز عند اللفظ الدال. غيّر عنصرًا واحدًا كي يُقرأ الفرق عن اللوحة السابقة.",
            "التفاصيل التي لم يحن ذكرها",
            "هل يمكن تعيين الكلمة التي تستدعي هذا التغيير؟",
            "reveal",
        ),
        "response": (
            "أثر الكشف",
            "فسحة للفهم بعد الجواب",
            "احتفظ بمركز الدلالة وامنح المشاهد وقتًا للفهم دون إضافة حدث أو رد فعل منسوب إلى شخص في القصة.",
            "تفسير الراوي حتى يُميّزه من الخبر",
            "هل يختلف الأثر بوضوح عن الانتظار السابق؟",
            "focus",
        ),
        "close": (
            "الخاتمة",
            p["ending"],
            "استعد تكوين المدخل بما يناسب النهاية. افصل التأمل عن الخبر."
            if factual
            else "استعد تفصيل المدخل ليظهر أثر الاختيار.",
            "نسبة رأي الراوي لشخصية في الحكاية",
            "هل ترتبط الخاتمة بالسؤال الأول؟",
            "focus",
        ),
    }
    if p["voice"] == "صامت":
        beats["wait"] = (
            "قبل الكشف",
            "توقف قبل التحول",
            "ثبّت التكوين لحظة دون أن تكشف الجواب.",
            "المعلومة التالية",
            "هل يفهم المشاهد أن اللحظة لم تنتهِ؟",
            "pause",
        )
        beats["reveal"] = (
            "الكشف",
            "علامة بصرية مأذونة",
            "غيّر مركز الانتباه تدريجيًا في لحظة التحول.",
            "التفاصيل الزائدة",
            "هل تُفهم العلامة بلا صوت؟",
            "reveal",
        )
    cards = []
    for index, kind in picks:
        if index > n or cards and index <= cards[-1]["board"]:
            continue
        title, meaning, drawing, hidden, test, method = beats[kind]
        visible = (
            p["host"] != "صوت دون ظهور"
            and (p["host"] != "مقدّم في البداية والنهاية" or kind in ("ask", "close"))
            and (p["host"] != "مقدّم عند الانتقالات" or kind in ("wait", "reveal"))
        )
        gesture = (
            GESTURES[kind][1 if key == "compare" else 0] if visible else "خارج الكادر"
        )
        phase, at = cells[index - 1]
        until = cells[index][1] if index < n else e["seconds"]
        cards.append(
            {
                "at": 0 if index == 1 else at,
                "until": until,
                "board": index,
                "beat": phase,
                "purpose": title,
                "meaning": meaning,
                "direction": drawing,
                "gesture": gesture,
                "withhold": hidden,
                "test": test,
                "method": method,
                "phrase": None,
                "refs": [],
                "status": "BRIEF_ONLY",
            }
        )
    info["sample"] = cards
    info["workload"]["sample"] = len(cards)
    s["steps"][10]["output"] = f"عينة من {len(cards)} لوحة وفق عدد اللوحات المتاح"
    s["steps"][11]["input"] = s["steps"][10]["output"]
