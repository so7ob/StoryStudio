"""Local fiction storyboards. No retrieval, drawing, audio synthesis or agent dispatch."""

import re
from copy import deepcopy

from .concepts import arcs, pitch
from .creative import short
from .direction import GESTURES
from .exploration import dimensions, explore
from .performance import bible, stage_cast
from .permissions import authority_report
from .planning import allocate
from .reading import fold, tokens
from .sequence import actors, shot
from .timeline import timing5, tracks
from .treatments import METHODS

# Stable interchange keys. Labels are returned once in /api/options.
FIELDS = dict(
    zip(
        [
            "id",
            "scene",
            "order",
            "role",
            "why",
            "text",
            "keywords",
            "meaning",
            "purpose",
            "relation",
            "cast",
            "location",
            "prop",
            "action",
            "hide",
            "size",
            "angle",
            "composition",
            "focus",
            "light",
            "state",
            "face",
            "body",
            "gaze",
            "viewer",
            "host",
            "position",
            "gesture",
            "bubble",
            "entry",
            "clock",
            "duration",
            "delivery",
            "effect",
            "sync",
            "link",
            "cut",
            "refs",
            "drawing",
            "test",
        ],
        [
            "اللوحة",
            "المشهد",
            "الترتيب",
            "الدور",
            "سبب الانتقال",
            "المنطوق المقترح",
            "الكلمات المحورية",
            "المعنى",
            "هدف المعالجة",
            "وظيفة الصورة",
            "محور المتابعة",
            "المكان",
            "التفصيل",
            "الفعل المرئي",
            "المحجوب",
            "حجم اللقطة",
            "الزاوية",
            "التكوين",
            "البؤرة",
            "الإضاءة",
            "الحالة",
            "التعبير",
            "الجسد",
            "النظرة",
            "إحساس المشاهد",
            "الحكواتي",
            "موضعه",
            "الإيماءة",
            "الفقاعة",
            "ظهور النص",
            "المدى بالمللي ثانية",
            "المدة بالمللي ثانية",
            "الأداء",
            "الأثر الطبيعي",
            "مرساة التزامن",
            "الربط",
            "القطع",
            "مقاطع الموجز",
            "توجيه الرسم",
            "اختبار اللوحة",
        ],
        strict=True,
    )
)
ROLES = ("سؤال البداية", "تأسيس", "عقبة", "تتبّع", "قبل الكشف", "كشف", "خاتمة")
TESTS = (
    "هل يثير الافتتاح سؤالًا دون إفشاء الجواب؟",
    "هل نعرف ما الذي نتابعه؟",
    "هل تتضح العقبة بلا تعليق إضافي؟",
    "إلى أين ينتقل الانتباه ولماذا؟",
    "هل ظل الجواب محجوبًا حتى نهاية الوقفة؟",
    "هل نرى سبب تغيّر فهمنا؟",
    "ما الذي تغيّر في قراءتنا للبداية؟",
)
POSES = ("ask", "attention", "tension", "weigh", "wait", "reveal", "close")
SHOTS = {
    "context": ("عامة", "بمستوى العين", "المسافة بين طرفي الحدث"),
    "face": ("قريبة", "ثلاثة أرباع", "النظرة قبل الحركة"),
    "action": ("متوسطة", "جانبية", "الفعل وعلاقته بما حوله"),
    "insert": ("تفصيل", "مائلة قليلًا من أعلى", "التفصيل الدال وحده"),
}
DEFAULT = ("context", "action", "face", "action", "face", "insert", "context")
# Only express the physical arc. These are proposed directions, never attributed events.
BODY = {
    "خوف": ("حاجبان مشدودان", "توقّف قصير وميل إلى الخلف", "نحو حافة الكادر"),
    "فضول": ("تخفّ قبضة الحاجبين", "ميل خفيف إلى الأمام", "تتقدّم النظرة قبل الجسد"),
    "تردد": ("تتأخر الاستجابة", "تتوقف اليد بين خيارين", "تنتقل بين الجهتين"),
    "حسم": ("يستقر التعبير", "تكتمل الحركة دون انقطاع", "إلى موضع الفعل"),
    "حيرة": ("انقباض طفيف بين الحاجبين", "تريّث", "بين نقطتي الاهتمام"),
    "فهم": ("يرتخي الجبين", "ثبات بعد الترقب", "تستقر على الدليل"),
}
MIDDLE = {
    "sound": (
        "أبقِ مصدر الصوت خارج الصورة. التقط توقّف الحركة مع أول أثر مسموع.",
        "اترك فراغًا في جهة الصوت. تتحوّل الوقفة إلى بحث بالنظر.",
        "انقل مركز الصورة مع كل تغيّر في موضع الإصغاء.",
        "تسبق العين حركة الجسد إلى الحافة التالية. اقطع قبل أن نرى السبب.",
    ),
    "absence": (
        "حضّر الكادر كما لو أن الإشارة ستأتي.",
        "اترك زمن الإشارة يمرّ في سكون. لا تضف صوتًا.",
        "انتقل من الانتظار إلى اتجاه نظر المجموعة.",
        "أبقِ الحدّ الفاصل مرئيًا وأخّر الحركة الجماعية.",
    ),
    "promise": (
        "ثبّت موضع ما يشمله الوعد حتى نستعيده عند الاختبار.",
        "أظهر ثقل العرض في المسافة إلى الشيء الموعود. لا تحسم القرار.",
        "اجمع طرفي الاختيار في لقطة واحدة دون إتمام الفعل.",
        "أوقف حركة اليد عند آخر تردد، قبل اتضاح جوابها.",
    ),
    "clue": (
        "اعرض الشيء من الجهة التي لا تكشف علامة تمييزه.",
        "ساوِ بين المطالبين به في الحجم والموقع.",
        "أعِد الانتباه من المتكلمين إلى الشيء موضع الخلاف.",
        "ابقَ على الوجه المحايد للشيء. لا توحِ بمن يستحقّه بعد.",
    ),
}


def show_host(p, stage):
    mode = p["host"]
    if mode == "صوت دون ظهور":
        return False
    if mode == "مقدّم عند الانتقالات":
        return stage in (3, 4)
    if mode in ("راوٍ ثابت", "راوٍ مشارك"):
        return True
    return stage in (0, 6)


def mapped_layout(i, b):
    parts = i["reading"]["parts"]
    count = len(parts)
    n = i["estimates"]["panels"]
    opening = int(
        not b["verbatim"] and b["presentation"]["opening"] == "سؤال" and n > count
    )
    available = n - opening
    pivot = i["reading"]["pivot"]
    groups = [[] for _ in range(n)]
    if pivot and available > 1:
        pre = max(1, min(available - 1, round(available * pivot / count)))
        cut = opening + pre
        for index in range(count):
            if index < pivot:
                j = opening + (index * pre) // pivot
            else:
                j = cut + ((index - pivot) * (n - cut)) // (count - pivot)
            groups[j].append(index)
    else:
        cut = n - 1
        for index in range(count):
            groups[opening + (index * available) // count].append(index)
    slots = []
    for k in range(n):
        if k < opening:
            role = 0
        elif k < cut:
            role = 1 + min(3, 4 * (k - opening) // max(1, cut - opening))
        elif k == cut:
            role = 5
        else:
            role = 6
        slots.append(role)
    return slots, groups, cut


def layout(i):
    """Allocate an ordered set of source segments, never invent a filler event."""
    r = i["reading"]
    parts = r["parts"]
    slots = [j for j, section in enumerate(i["arc"]) for _ in range(section["panels"])]
    n = len(slots)
    if n < 7:
        slots = {
            1: [5],
            2: [1, 5],
            3: [0, 4, 5],
            4: [0, 1, 5, 6],
            5: [0, 1, 4, 5, 6],
            6: [0, 1, 2, 4, 5, 6],
        }[n]
    pivot = r["pivot"]
    indexed = [[] for _ in slots]

    def assign(start, stop, ids):
        if not ids:
            return
        end = max(start, stop - 1)
        if len(ids) == 1:
            indexed[start].append(ids[0])
            return
        for j, v in enumerate(ids):
            indexed[start + round((end - start) * j / (len(ids) - 1))].append(v)

    reveal = slots.index(5)
    start = 1 if n >= 4 else 0
    if pivot and reveal > 0:
        # Leave the last pre-reveal pose silent whenever the available material allows it.
        if pivot == 2 and reveal - start >= 3 and r["method"] == "sound":
            indexed[start].append(0)
            indexed[slots.index(3) if 3 in slots else reveal - 1].append(1)
        elif pivot == 2 and reveal - start >= 3 and r["method"] == "clue":
            indexed[start].append(0)
            indexed[slots.index(2) if 2 in slots else start + 1].append(1)
        elif pivot == 3 and all(j in slots for j in (1, 2, 3)):
            for j in (1, 2, 3):
                indexed[slots.index(j)].append(j - 1)
        else:
            assign(
                start,
                max(start + 1, reveal - int(reveal - start > pivot)),
                list(range(pivot)),
            )
        assign(reveal, n, list(range(pivot, len(parts))))
    else:
        assign(start, n, list(range(len(parts))))
    return slots, indexed, reveal


def timed(lines, slots, e):
    # Give longer phrases reading time. Keep the total duration exact to the millisecond.
    rate = e["words_per_minute"] or 132
    floors = [max(1200, round(60000 * len(x.split()) / rate)) for x in lines]
    total = 1000 * e["seconds"]
    surplus = total - sum(floors)
    weights = [(2, 2, 3, 4, 4, 3, 2)[j] for j in slots]
    if surplus < 0:
        return allocate(total, floors), False
    return [
        a + b for a, b in zip(floors, allocate(surplus, weights), strict=True)
    ], True


def spaces(text):
    m = re.search(
        r"(?:خلف |عند |في |من |فوق |إلى )((?:باب |بيت |سوق |فناء )?(?:الدكان|الحانوت|السوق|المدرسة|الوادي|البيت|الشارع|القرية|المدرجات|الطريق|الساحة|المجلس|المنزل|الفصل|السفينة|المطبخ|البحر|المزرعة|النافذة|الميناء|الحافلة|المرفأ|الدار|السطح|الطاحونة|الساقية|القناة|الشجرة|الجدار|المنعطف|الحوض))",
        text,
    )
    return m[1] if m else "لم يحدّد الموجز موضعًا واضحًا"


def show_action(r, opt, j, excerpt):
    m = METHODS[r["method"]]
    if j == 0:
        return opt["start"]
    if j == 6:
        echo = opt["close"]
        if opt["key"] == "adaptive" and r["pivot"]:
            if r["method"] == "sound":
                echo = "عُد إلى لحظة الإصغاء من الزاوية الأولى. هذه المرة نرى السبب واتجاه النظرة معًا."
            elif r["method"] == "promise" and "غط" in fold(r["turn"]):
                echo = "ثبّت موضع ما غُطّي في مركز الكادر نفسه. ليحمل الغطاء معنى الوفاء من دون تعليق."
            elif r["method"] == "clue":
                echo = "اتّسع من الدليل إلى نتيجة التحقق. لا تُظهر التسليم قبل اكتمال المطابقة."
        return (excerpt + " — " if excerpt else "") + echo
    if j == 5:
        if not r["pivot"]:
            return (
                excerpt + " — " if excerpt else ""
            ) + "ثبّت آخر صورة معلومة. النهاية مفتوحة ولا نفترض حلًا."
        cue = m.reveal
        if r["method"] == "sound" and "خيط" in fold(excerpt):
            cue = "ابدأ من الطرف المشدود للخيط واتبع امتداده لحظة الشدّ حتى يتضح من يحرّكه. أبقِ طرفيه في الصورة."
        elif (
            r["method"] == "promise"
            and "قلب" in fold(excerpt)
            and "غط" in fold(excerpt)
        ):
            cue = "تابع اليد وهي تقلب اللوحة، ثم انتقل معها إلى فعل التغطية. دَع الفعلين يجيبان عن سؤال الثمن."
        elif r["method"] == "clue" and "حلق" in fold(excerpt):
            cue = "اسمع الوصف كاملًا أولًا، ثم قرّب أسفل الحلقة لتختبر التطابق قبل حركة التسليم."
        return (excerpt + " — " if excerpt else "") + cue
    prompts = MIDDLE.get(
        r["method"], ("حافظ على محور الحركة.", m.start, m.wait, opt["hold"])
    )
    cue = prompts[j - 1]
    if j == 4 and opt["key"] != "adaptive":
        cue = opt["hold"]
    return (excerpt + " — " if excerpt else "") + cue


def enrich(s, d):
    if d.get("revision") in (6, 7):
        # Never let the V5 pose engine replace an Astra performance.
        from .astra_render import edited
        return edited(s,d)
    if not d.get("boards"):
        return d
    cast = stage_cast(s, d)
    d["cast"] = cast
    d["bible"] = bible(s, d, cast)
    d["arcs"] = arcs(s["info"]["reading"], d["boards"])
    d["timeline"] = tracks(s, d)
    if d["model_pass"] and d["model_pass"]["accepted"]:
        for cut, board in zip(d["timeline"]["cuts"], d["boards"], strict=True):
            cut["size"] = board["size"]
    return d


def build(s):
    i, b = s["info"], s["brief"]
    e, r, p = i["estimates"], i["reading"], b["presentation"]
    d = {
        "revision": 5,
        "authority": authority_report(s),
        "axes": dimensions(s),
        "boards": [],
        "checks": [],
        "status": "WAITING_EVIDENCE",
        "expected": e["panels"],
        "model_pass": None,
        "edits": [],
        "music": False,
    }
    if not r["is_fiction"]:
        d["reason"] = "تظل اللوحات فارغة حتى ثبوت الوقائع. العنوان سؤال للتحقيق."
        return d
    d["exploration"] = explore(s)
    d["concepts"] = pitch(s)
    opt = d["exploration"]["chosen"].copy()
    concept = d["concepts"]["selected"]
    if b["method_code"]:
        opt["start"] = concept["start"] + " " + short(r["premise"], 78)
        opt["hold"] = concept["hold"]
        opt["close"] = concept["close"]
    d["selected_name"] = concept["name"]
    n = e["panels"]
    parts = r["parts"]
    # Owners can plan very large budgets. Never fill an arbitrary target with cloned drawings.
    if n > min(240, max(18, len(parts) * 4 + 3)):
        d.update(
            status="NEEDS_MATERIAL",
            reason="عدد اللوحات يتجاوز ما تسمح به تفاصيل الموجز في هذا الإصدار. أضف أحداثًا أو جرّب التقدير المتكيّف. الحد التقني ٢٤٠ لوحة.",
        )
        return d
    long = len(parts) >= 9 or b["verbatim"]
    players = actors(parts) if long else []
    slots, groups, reveal = mapped_layout(i, b) if long else layout(i)
    d["ordered"] = long
    d["reveal"] = reveal + 1 if r["pivot"] else None
    silent = p["voice"] == "صامت"
    sep = " " if b["verbatim"] else "، "
    excerpts = [sep.join(parts[a]["text"] for a in g) for g in groups]
    lines = excerpts.copy()
    if slots[0] == 0 and not groups[0]:
        lines[0] = r["preview"]
    if silent:
        lines = [""] * n
    times, ok = timing5(lines, slots, e, b)
    d["time_feasible"] = ok
    now = 0
    for ix, (stage, g, line, excerpt, ms) in enumerate(
        zip(slots, groups, lines, excerpts, times, strict=True)
    ):
        pos = ix + 1
        lead = r["lead"] or "المحور المرئي"
        location = spaces(r["premise"])
        prop = r["prop"] or "لا تفصيل محدّد"
        host = show_host(p, stage)
        before, after = r["feeling"]
        threshold = 3 if r["method"] == "sound" else 5
        state = before if stage < threshold else after
        pose = BODY.get(
            fold(state).removeprefix("ال"),
            ("تعبير " + state, "حركة واحدة ثم ثبات", "نحو بؤرة الاهتمام"),
        )
        size, angle, focus = SHOTS[DEFAULT[stage]]
        if stage == 0:
            size, angle, focus = SHOTS[
                {
                    "detail": "insert",
                    "witness": "face",
                    "distance": "context",
                    "echo": "context",
                }.get(opt["key"], "context")
            ]
        if r["method"] == "sound" and stage == 6:
            pose = (
                "يسترخي الحاجبان",
                "يبقى الميل إلى الأمام خفيفًا",
                "تتنقّل بين موضع الصوت وسببه",
            )
        if stage == 5 and r["method"] == "clue":
            focus = "العلامة بعد وصفها"
        if stage == 5 and r["method"] == "promise":
            focus = "اكتمال حركة اليد"
        hidden = (
            r["withhold"] if r["pivot"] and ix < reveal else "أي حدث إضافي غير مذكور"
        )
        action = show_action(r, opt, stage, excerpt)
        if ix and stage == slots[ix - 1] and not excerpt:
            # A second image must do a different job in the same scene.
            prior = next((a for a in reversed(excerpts[:ix]) if a), r["premise"])
            beat = (
                "اعزل نقطة اهتمام واحدة من بداية المشهد، دون إظهار النتيجة.",
                "انتقل من التعريف بالمكان إلى موضع الشخصية فيه.",
                "اعزل أثر العائق على اتجاه الحركة.",
                "انتقل من الفعل إلى ما تتابعه العين دون إظهار الجواب.",
                "قرّب موضع التوقّف واحتفظ بسبب التغيّر خارج الصورة.",
                "انتقل من التفصيل إلى علاقته بالحدث الأول.",
                "اختم من زاوية الافتتاح بعد وضوح التغيّر.",
            )[stage]
            action = beat + " مرجع التكوين «" + short(prior, 70) + "»."
        if r["method"] == "sound" and "نافذ" in fold(excerpt) and stage in (2, 3, 4):
            action = (
                excerpt
                + " — "
                + "اجعل حافة النافذة الأولى تخرج من جهة وتدخل حافة النافذة التالية من الجهة المقابلة. تظلّ العين متجهة نحو الصوت."
            )
        if stage == 3 and r["method"] == "promise" and not excerpt:
            action = "تثبت الكاميرا على ما وُعد به. يتأخر الجواب لحظة كاملة."
        if long:
            base = excerpt or next(
                (x for x in reversed(excerpts[:ix]) if x), r["premise"]
            )
            # Use the current segment at each cut; don't repeat the climax in every closing scene.
            subject = short(base, 100)
            focus = subject if excerpt else "تلقّي أثر الحركة السابقة"
            lead = r["lead"] or "الشخصية الواردة في النص"
            treatment = shot(base, stage, concept, players)
            role_hint = treatment["direction"]
            if excerpt:
                focus = treatment["focus"]
                prop = treatment["prop"] or "لا تفصيل مستقل في السطر"
                lead = treatment["who"] or "وفق مرجع الضمير في المقطع"
            hidden = (
                "أي نتيجة تتجاوز السطر"
                if ix >= reveal
                else "سبب التحول المؤجل إلى لوحة الكشف"
            )

            if not excerpt:
                role_hint = (
                    opt["start"]
                    if stage == 0
                    else (
                        "انتظر استجابة العين إلى " + subject
                        if slots[ix - 1] != stage
                        else "استعد طرف الحركة في «" + subject + "» من زاوية مقابلة"
                    )
                )
            action = (excerpt + " — " if excerpt else "") + role_hint
            location = spaces(base)
            if location.startswith("لم يحد") and ix:
                location = d["boards"][-1]["location"]
        elif b["method_code"] and stage in (3, 4, 6):
            action = (excerpt + " — " if excerpt else "") + (
                concept["hold"]
                if stage == 4
                else concept["close"]
                if stage == 6
                else opt["hold"]
                + " راقب اتجاه «"
                + short(r["lead"] or r["prop"], 35)
                + "»."
            )
        sound = "دون مؤثر"
        if (
            not silent
            and p["effects"] != "بدون مؤثرات"
            and r["method"] == "sound"
            and stage in (1, 3)
        ):
            sound = "أثر مسموع خفيف من «" + short(r["premise"], 55) + "» دون كشف السبب"
        bubble = line if p["bubble"] == "النص المنطوق كاملًا" else ""
        keywords = list(dict.fromkeys(w for w in line.split() if len(w) > 2))[:4]
        gesture = GESTURES[POSES[stage]][ix % 5] if host else ""
        if host and r["method"] == "sound" and stage == 0:
            gesture = GESTURES["attention"][1]
        card = {
            "id": f"B{pos:03}",
            "scene": f"S{stage + 1:02}",
            "order": pos,
            "role": ROLES[stage] if stage != 5 or r["pivot"] else "آخر معلومة",
            "why": "ورود مقطع جديد من الموجز"
            if excerpt
            else ("تقديم السؤال" if stage == 0 else "إتاحة وقت لقراءة التغيّر"),
            "text": line,
            "keywords": keywords,
            "meaning": excerpt or (r["question"] if stage == 0 else action),
            "purpose": i["intent"],
            "relation": "إظهار الفعل"
            if g
            else ("إثارة سؤال" if stage == 0 else "استكمال المعنى بصريًا"),
            "cast": lead,
            "location": location,
            "prop": prop,
            "action": action,
            "hide": hidden,
            "size": size,
            "angle": angle,
            "composition": p["composition"] if host else "المشهد وحده",
            "focus": focus,
            "light": "توحيد مصدر الضوء مع اللوحة السابقة"
            if ix
            else "ضوء محايد ما لم يحدّد الموجز غيره",
            "state": state,
            "face": pose[0],
            "body": pose[1],
            "gaze": pose[2],
            "viewer": state,
            "host": p["host"] if host else ("صوت فقط" if line else "خارج اللوحة"),
            "position": (
                "يسار المشهد"
                if p["host"] == "راوٍ متناوب الموضع" and stage == 6
                else "يمين المشهد"
            )
            if host
            else "",
            "gesture": gesture,
            "bubble": bubble,
            "entry": "بداية النطق المقدّرة" if bubble else "لا نص متزامن",
            "clock": [now, now + ms],
            "duration": ms,
            "delivery": r["delivery"] if line else "وقفة بصرية دون نطق",
            "effect": sound,
            "sync": line.split()[-1] if line else "اكتمال الحركة",
            "link": [f"B{x:03}" for x in [pos - 1, pos + 1] if 1 <= x <= n],
            "cut": p["cut"] if pos < n else "نهاية المعالجة",
            "refs": [a + 1 for a in g],
            "drawing": p["art"]
            + " · "
            + p["frame"]
            + " · "
            + p["motion"]
            + " · دون كتابة داخل الرسم",
            "test": TESTS[stage]
            if stage != 5 or r["pivot"]
            else "هل تُركت النتيجة المجهولة مفتوحة؟",
        }
        d["boards"].append(card)
        now += ms
    enrich(s, d)
    inspect(s, d)
    return d


def inspect(s, d):
    if d.get("revision") in (6, 7):
        from .astra_render import inspect_creative
        return inspect_creative(s,d)
    r = s["info"]["reading"]
    p = s["brief"]["presentation"]
    boards = d["boards"]
    if not boards or not all(
        isinstance(c, dict) and set(c) == set(FIELDS) for c in boards
    ):
        d.update(
            status="NEEDS_FIX",
            reason="بطاقة ناقصة",
            checks=[{"key": "fields", "title": "بطاقة الأربعين حقلًا", "ok": False}],
        )
        return d
    known = [a for a in r["parts"][: r["pivot"]]]
    new = set(tokens(r["turn"])) - {x for a in known for x in tokens(a["text"])}
    early = []
    ambiguous = {}
    # These are also camera terms. Surface ambiguous occurrences for review, including
    # the exact token. An owner edit never gets this exception.
    technical = {"علامة", "وصف", "حافة"}
    edited = {e["id"] for e in d["edits"]}
    if d["reveal"]:
        for c in boards[: d["reveal"] - 1]:
            # Camera metadata is not part of the projected image. Scan the actual rendering proposal.
            public = " ".join(c[k] for k in ("text", "bubble", "action", "effect"))
            if c["id"] in edited:
                public += " " + c["focus"] + " " + c["gesture"]
            hit = {w for w in new & set(tokens(public)) if len(w) > 2}
            if (
                hit
                and hit <= technical
                and c["id"] not in edited
                and any(
                    x in public
                    for x in (
                        "حافة ثابتة",
                        "حافة الكادر",
                        "حافة الصورة",
                        "علامة على",
                        "العلامة التي",
                        "علامة تمييزه",
                        "الوصف",
                        "وصفه",
                    )
                )
            ):
                ambiguous[c["id"]] = sorted(hit)
            elif hit:
                early.append(c["id"])
    ids = [x for c in boards for x in c["refs"]]
    faithful = True
    if ids == list(range(1, len(r["parts"]) + 1)):
        for c in boards:
            if p["voice"] == "صامت":
                expected = ""
            elif c["refs"]:
                expected = (" " if s["brief"]["verbatim"] else "، ").join(
                    r["parts"][k - 1]["text"] for k in c["refs"]
                )
            else:
                expected = (
                    r["preview"] if c["order"] == 1 and c["scene"] == "S01" else ""
                )
            if c["text"] != expected:
                faithful = False
    readings = [
        c["id"]
        for c in boards
        if len(c["text"].split()) * 60000
        > c["duration"] * (s["info"]["estimates"]["words_per_minute"] or 132) * 1.1
    ]
    checks = [
        ("fields", "بطاقة الأربعين حقلًا", all(set(c) == set(FIELDS) for c in boards)),
        ("count", "تغطية العدد المطلوب", len(boards) == d["expected"]),
        (
            "source",
            "تطابق المقاطع وترتيبها",
            faithful and ids == list(range(1, len(r["parts"]) + 1)),
        ),
        (
            "time",
            "تسلسل الزمن حتى النهاية",
            all(
                c["clock"]
                == [
                    boards[j - 1]["clock"][1] if j else 0,
                    (boards[j - 1]["clock"][1] if j else 0) + c["duration"],
                ]
                and c["duration"] > 0
                for j, c in enumerate(boards)
            )
            and boards[-1]["clock"][1] == s["info"]["estimates"]["seconds"] * 1000,
        ),
        ("pace", "سعة القراءة والوقفات", d["time_feasible"] and not readings),
        (
            "reveal",
            "فحص ألفاظ الكشف المبكر",
            not early and not (r["pivot"] and len(boards) < 2),
        ),
        (
            "bubble",
            "تطابق النص الكامل عند طلبه",
            all(
                c["bubble"] == c["text"]
                if p["bubble"] == "النص المنطوق كاملًا"
                else not c["bubble"]
                for c in boards
            ),
        ),
        (
            "silence",
            "سلامة الصمت والمؤثرات",
            not d["music"]
            and all(
                (p["voice"] != "صامت" or not c["text"])
                and (
                    p["voice"] != "صامت"
                    and p["effects"] != "بدون مؤثرات"
                    or c["effect"] == "دون مؤثر"
                )
                for c in boards
            ),
        ),
        (
            "distinct",
            "اختلاف الأفعال المرئية",
            len({c["action"] for c in boards}) == len(boards),
        ),
        (
            "arc",
            "طرفا المسار الشعوري",
            len(boards) > 1
            and [boards[0]["state"], boards[-1]["state"]] == r["feeling"],
        ),
    ]
    d["issues"] = {"reveal": early, "pace": readings, "ambiguity": ambiguous}
    d["checks"] = [{"key": k, "title": t, "ok": bool(v)} for k, t, v in checks]
    d["status"] = "REVIEW" if all(x["ok"] for x in d["checks"]) else "NEEDS_FIX"
    d["reason"] = (
        "تنتظر اللوحات قراءة بشرية للفعل والدلالة. المدد تقديرية."
        if d["status"] == "REVIEW"
        else "راجع البنود المعلّقة قبل تقييم المعالجة."
    )
    return d


def amend(s, data):
    d = deepcopy(s["info"]["director"])
    c = next((x for x in d["boards"] if x["id"] == data.get("board")), None)
    if not c:
        raise ValueError("اللوحة غير موجودة.")
    from .controls import classify

    value = data.get("action_text")
    why = data.get("why")
    if not all(
        isinstance(x, str)
        and 2 <= len(x.strip()) <= limit
        and not re.search(r"[\x00-\x1f\ud800-\udfff]", x)
        for x, limit in [(value, 600), (why, 250)]
    ):
        raise ValueError("اكتب وصفًا وتفسيرًا للتعديل ضمن حدود الحقول.")
    if classify(value + " " + why):
        raise ValueError("ظهر مضمون يحتاج إلى تحقيق. عدّل الموجز لإعادة توجيه الطلب.")
    if value.strip() == c["action"]:
        raise ValueError("لم يتغيّر وصف اللوحة.")
    d["edits"].append(
        {
            "id": c["id"],
            "previous": c["action"],
            "new": value.strip(),
            "why": why.strip(),
            "version": s["version"] + 1,
        }
    )
    c["action"] = value.strip()
    c["why"] = "تصحيح المالك. " + why.strip()
    return inspect(s, enrich(s, d))


def shot_request(s):
    b = s["brief"]
    i = s["info"]
    d = i["director"]
    if (
        i["route"] != "fiction"
        or not i["reading"]["is_fiction"]
        or b["fiction_reader"] != "auto"
        or b["framing"] == "local"
        or b["model_policy"] == "rules"
        or b["max_local_calls"] < 2
        or b["authority"]["composition"] == "lock"
        or not d["boards"]
    ):
        return None
    panels = []
    for c in d["boards"]:
        options = ["action", "face", "context"]
        if c["scene"] == "S06":
            options = ["action", "insert"]
        elif c["scene"] == "S05":
            options = ["face", "action"]
        elif c["scene"] == "S01" and b["approach"] != "adaptive":
            options = [next(k for k, v in SHOTS.items() if c["size"] == v[0])]
        elif c["scene"] == "S07" and b["approach"] == "echo":
            options = ["context"]
        panels.append(
            {
                "id": c["id"],
                "phase": c["role"],
                "focus": short(c["action"], 75),
                "emotion": c["state"],
                "options": options,
            }
        )
    return {"goal": b["goal"], "panels": panels}


def apply_shots(s, request, result, started, finished):
    d = s["info"]["director"]
    allowed = {c["id"]: c["options"] for c in request["panels"]}
    valid = (
        isinstance(result, dict)
        and set(result) == {"choices", "usage"}
        and isinstance(result["choices"], dict)
        and isinstance(result["usage"], dict)
    )
    usage = {}
    if valid:
        choices = result["choices"]
        valid = set(choices) == set(allowed) and all(
            isinstance(v, str) and v in allowed[k] for k, v in choices.items()
        )
        usage = {
            k: n
            for k, n in result["usage"].items()
            if k in ("prompt_tokens", "completion_tokens", "total_tokens")
            and type(n) is int
            and n > 0
        }
        if valid and len(allowed) > 2 and len(set(choices.values())) == 1:
            valid = False
    d["model_pass"] = {
        "name": s["engine"],
        "started": started,
        "finished": finished,
        "accepted": valid,
        "choices": choices if valid else {},
        "usage": usage,
    }
    if valid:
        for c in d["boards"]:
            size, angle, focus = SHOTS[choices[c["id"]]]
            c.update(size=size, angle=angle)
            if c["scene"] != "S06":
                c["focus"] = focus
        inspect(s, enrich(s, d))
    return valid
