"""Direct the host, not historical characters. No scene describes an unverified event."""

from .controls import MENU
from .creative import direct_story, opening_subject
from .factual import GUARDED
from .treatments import METHODS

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


def direct(s, selected=None, interpretation=None):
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
    beats = direct_story(s, interpretation)
    r = info["reading"]
    technique = (METHODS if r["is_fiction"] else GUARDED)[r["method"]]
    titles = {
        "ask": "افتتاح",
        "wait": "قبل الكشف",
        "reveal": "الكشف",
        "response": "أثر الكشف",
        "close": "الخاتمة",
    }
    names = {
        "ask": "focus",
        "wait": "pause",
        "reveal": "reveal",
        "response": "focus",
        "close": "contrast",
    }
    silent = p["voice"] == "صامت"
    empty = p["bubble"] == "بدون نص"
    cards = []
    for index, kind in picks:
        if index > n or cards and index <= cards[-1]["board"]:
            continue
        meaning, drawing, hidden, test, feeling = beats[kind]
        if kind == "ask" and p["opening"] != "سؤال":
            drawing = OPENINGS[p["opening"]] + " " + drawing
        if kind == "wait":
            drawing += " اختبر أسلوب «" + p["suspense"] + "»."
        visible = (
            p["host"] != "صوت دون ظهور"
            and (p["host"] != "مقدّم في البداية والنهاية" or kind in ("ask", "close"))
            and (p["host"] != "مقدّم عند الانتقالات" or kind in ("wait", "reveal"))
        )
        gesture = (
            GESTURES[technique.gesture if kind == "ask" else kind][
                1 if key == "compare" or r["variant"] == "alternate" else 0
            ]
            if visible
            else "خارج الكادر"
        )
        if kind == "ask" and visible and r["method"] == "sound":
            gesture = GESTURES["attention"][1]
        if visible and kind == "wait":
            gesture = GESTURES[
                {
                    "hand": "tension",
                    "gaze": "attention",
                    "object": "wait",
                    "space": "weigh",
                }[r["lens_key"]]
            ][2]
        phase, at = cells[index - 1]
        pace = {
            "ask": "مع أول إشارة",
            "wait": "قبل اكتمال الحركة",
            "reveal": "عند ظهور الفرق",
            "response": "بعد الوقفة",
            "close": "مع العودة إلى المدخل",
        }[kind]
        bubble = (
            "دون كتابة"
            if empty
            else p["bubble"]
            + " · "
            + (
                "لا تسبق لحظة الكشف"
                if kind in ("wait", "reveal")
                else "اترك مركز الانتباه ظاهرًا"
            )
        )
        line = r["preview"] if kind == "ask" and not silent else ""
        focus = r["lens"]
        if kind == "ask" and r["is_fiction"]:
            focus = opening_subject(r)
        elif kind in ("ask", "close"):
            focus = r["prop"] or r["lead"] or r.get("subject") or r["lens"]

        until = cells[index][1] if index < n else e["seconds"]
        cards.append(
            {
                "at": 0 if index == 1 else at,
                "until": until,
                "board": index,
                "beat": phase,
                "purpose": titles[kind],
                "role": kind,
                "focus": focus,
                "feeling": feeling,
                "line": line or None,
                "bubble": bubble,
                "cut": p["cut"] + " · " + pace,
                "delivery": r["delivery"]
                if kind in ("ask", "wait")
                else ("إيقاع بصري" if silent else "اترك فسحة للفهم"),
                "provenance": "owner_proposal" if r["is_fiction"] else "question_only",
                "meaning": meaning,
                "direction": drawing,
                "gesture": gesture,
                "withhold": hidden,
                "test": test,
                "method": names[kind],
                "phrase": None,
                "refs": [],
                "status": "BRIEF_ONLY",
            }
        )
    for panel in cards:
        attach_brief(panel, s)
    info["sample"] = cards
    info["workload"]["sample"] = len(cards)
    s["steps"][10]["output"] = f"عينة من {len(cards)} لوحة وفق عدد اللوحات المتاح"
    s["steps"][11]["input"] = s["steps"][10]["output"]


def attach_brief(card, s):
    """Populate all 18 fields. Rehearsal cues must never look like approved lines or evidence."""
    b = s["brief"]
    info = s["info"]
    p = b["presentation"]
    r = info["reading"]
    role = card["role"]
    original = r["is_fiction"]
    cue = (
        {
            "ask": r["premise"],
            "wait": r["pressure"] or r["premise"],
            "reveal": r["turn"],
            "response": r["turn"],
            "close": r["premise"],
        }[role]
        if original
        else ""
    )
    card["excerpt"] = cue or None
    card["excerpt_kind"] = "owner_input" if cue else "unavailable"
    frame = {
        "ask": "متوسطة",
        "wait": "قريبة",
        "reveal": "تفصيل",
        "response": "متوسطة",
        "close": "واسعة",
    }[role]
    if p["composition"] == "تفصيل مقرّب" and role == "ask":
        frame = "تفصيل"
    if role == "reveal" and r["lens"] == "المسافة":
        frame = "واسعة"
    person = r["lead"] or (
        "شخصية الفكرة" if original else "لا تُحدَّد شخصية من الخبر قبل توثيقه"
    )
    # Output is a design brief for a future director. Keep provenance distinct.
    card["sheet"] = {
        "العبارة": card["line"],
        "الدلالة": card["meaning"],
        "الإحساس": card["feeling"],
        "الفعل": card["direction"],
        "الشخصيات": person,
        "البيئة": "تُستمد من الموجز وحده" if original else "مساحة توضيح محايدة",
        "التكوين": p["frame"]
        + " · "
        + ("مشهد دون راوٍ" if p["host"] == "صوت دون ظهور" else p["composition"]),
        "الزاوية": r["lens"] if original else "مستوى عين المشاهد",
        "حجم اللقطة": frame,
        "الحكواتي": card["gesture"],
        "الفقاعة": card["bubble"],
        "الإضاءة": "احتفظ بضوء المشهد السابق داخل التتابع."
        if role != "ask"
        else "أوضح نقطة الانتباه دون تلميح للنهاية.",
        "الحركة": p["motion"],
        "الاستمرارية": card["cut"],
        "المحجوب": card["withhold"],
        "الإحالات": [],
        "وصف الرسم": p["art"] + " · " + card["direction"],
        "اختبار القبول": card["test"],
    }
    if card["line"]:
        needed = round(
            len(card["line"].split()) * 60 / info["estimates"]["words_per_minute"], 2
        )
        card["reading_seconds"] = needed
        card["split_after_pause"] = needed > card["until"] - card["at"]
