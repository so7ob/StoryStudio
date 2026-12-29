"""Grounded visual alternatives. The rankings are editing heuristics, never mastery grades."""

from .creative import short
from .reading_model import LENSES
from .treatments import METHODS

# Each approach keeps the same order of events. The knowledge of the viewer changes.
APPROACHES = {
    "adaptive": (
        "حسب الحدث",
        "تظل الصورة مرتبطة بإيقاع الحدث، وقد تحتاج البداية إلى توضيح المكان.",
    ),
    "detail": ("التفصيل أولًا", "يسهل تذكّر التفصيل. قد يتأخر التعرف إلى المكان."),
    "witness": (
        "عين الشخصية",
        "يقربنا من الشخصية. لا نرى ما لا تراه حتى لو أفاد السياق.",
    ),
    "distance": (
        "المكان والمسافة",
        "يوضح مسار الحركة. قد يخفّ أثر تعبير الوجه في البداية.",
    ),
    "echo": ("صدى البداية", "نقارن صورتين من الموضع نفسه. يتطلب ذلك ثبات التكوين."),
}


def explore(s):
    b, i = s["brief"], s["info"]
    r = i["reading"]
    m = METHODS[r["method"]]
    first = short(r["premise"], 90)
    detail = r["prop"] or "أول تفصيل من الموجز"
    lead = r["lead"] or "الشخصية المحورية"
    starts = {
        "adaptive": r["opening"],
        "detail": f"اقتطع من «{first}» ما يدل على {detail}. أرجئ اتساع الكادر.",
        "witness": f"ابدأ بردّ فعل {lead} تجاه «{first}». اكشف المجال باتجاه النظرة.",
        "distance": f"ثبّت حدود المكان من «{first}». اترك فراغًا أمام {lead} ولا تُظهر ما بعده.",
        "echo": f"احفظ موضع {lead} في «{first}» للمقارنة في آخر لقطة.",
    }
    waits = {
        "adaptive": m.wait,
        "detail": f"اقترب خطوة من أثر {detail} فقط. اترك سببه خارج حدود الصورة.",
        "witness": f"اتبع ما يلفت {lead}. اقطع قبل أن يصل البصر إلى الجواب.",
        "distance": "استبق التحوّل بمسافة فارغة، ودَع حركة العين تقطعها.",
        "echo": "كرّر موضع الافتتاح مع التغيّر الوحيد الذي أدخله الموجز.",
    }
    ends = {
        "adaptive": m.echo,
        "detail": f"أعِد {detail} إلى صورته الكاملة بعد اتضاح علاقته بالنتيجة.",
        "witness": f"عُد إلى زاوية نظر {lead} وقد اتضحت الصلة.",
        "distance": "استعد الاتساع واترك المشاهد يقرأ علاقة الموضعين.",
        "echo": "عُد إلى حدود الكادر الأول من دون تكرار السؤال.",
    }
    # Twenty combinations. Develop two per family and retain a distinct finalist per family.
    preferred = {
        "detail": "object",
        "witness": "gaze",
        "distance": "space",
        "echo": "hand",
        "adaptive": r["lens_key"],
    }
    seeds = []
    developed = []
    finalists = []
    for key, (name, tradeoff) in APPROACHES.items():
        family = []
        for lens, (label, cue) in LENSES.items():
            seed = {
                "key": key,
                "lens": lens,
                "label": label,
                "id": key + "-" + lens,
                "fit": [],
            }
            if lens == preferred[key]:
                seed["fit"].append("يخدم زاوية المعالجة")
            if lens in r["lenses"]:
                seed["fit"].append("يناسب آلية الحدث")
            if lens == r["lens_key"]:
                seed["fit"].append("يوافق مركز النظر المختار")
            if (lens == "object" and r["prop"] and r["method"] != "sound") or (
                lens == "gaze" and r["lead"]
            ):
                seed["fit"].append("له مرساة في الموجز")
            family.append(seed)
        seeds.extend(family)
        family.sort(
            key=lambda c: (c["lens"] == preferred[key], len(c["fit"])), reverse=True
        )
        for seed in family[:2]:
            developed.append(
                {
                    "seed": seed["id"],
                    "start": starts[key],
                    "hold": waits[key] + " " + LENSES[seed["lens"]][1],
                }
            )
        finalists.append(
            {
                **family[0],
                "name": name,
                "start": starts[key],
                "hold": developed[-2]["hold"],
                "close": ends[key],
                "tradeoff": tradeoff,
                "selection": key == b["approach"],
            }
        )
    return {
        "mode": "professional",
        "seeds": seeds,
        "developed": developed,
        "choices": finalists,
        "chosen": next(v for v in finalists if v["selection"]),
        "basis": "مقارنة زوايا محلية من نفس الموجز. الأفضلية داخل كل عائلة لمركز النظر الملائم لها، ثم لعدد القرائن. لا تحمل المفاضلة درجة إتقان.",
    }


def dimensions(s):
    b, i = s["brief"], s["info"]
    r = i["reading"]
    p = b["presentation"]
    fiction = r["is_fiction"]

    def row(axis, value, kind="من المدخل"):
        return {
            "axis": axis,
            "value": value or "غير محسوم",
            "basis": kind if value else "مفتوح",
        }

    return [
        row("اللغة", i["language"], "إعداد"),
        row("الدلالة", r["premise"] if fiction else None),
        row("الموضوع", b["topic"]),
        row("السرد", r["name"], "اقتراح"),
        row("الدراما", r["pressure"] if fiction else None),
        row(
            "السبب والنتيجة",
            r["turn"] if fiction else None,
            "موضع تحوّل محتمل، يلزم فحص السببية",
        ),
        row(
            "النفسية",
            r["lead"] and "نختبر ردّ فعل " + r["lead"] + " دون افتراض نية."
            if fiction
            else None,
            "اقتراح",
        ),
        row(
            "الشعور",
            " ثم ".join(r["feeling"]) if fiction else None,
            r["feeling_origin"],
        ),
        row("الفكرة", b["goal"]),
        row("التربية", r["question"] if fiction else None, "سؤال للمشاهد"),
        row(
            "الدين",
            "البحث الحي في المكتبة الزيدية مطلوب ولم يُنفذ."
            if i["route"] == "ziydia"
            else "لم يُطلب تحقيق ديني.",
            "مسار",
        ),
        row("التاريخ", "الوقائع قيد التوثيق" if not fiction else "خيال", "مسار"),
        row("الثقافة", p["host"], "إعداد"),
        row("الرمز", r["prop"] if fiction else None, "تفصيل قابل للتأويل"),
        row("الصورة", r["opening"] if fiction else None, "اقتراح"),
        row("السمع", r["delivery"] if fiction else None, "توجيه أداء"),
        row("الجمهور", "، ".join(i["audiences"]), "إعداد"),
        row(
            "النقد",
            r["concern"] or "هل تقود تفاصيل البداية إلى الفعل الأخير دون تفسير زائد؟",
            "سؤال مراجعة",
        ),
    ]
