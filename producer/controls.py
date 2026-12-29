"""Explicit owner controls and ephemeral intake measurements for planning."""

import io
import re
import subprocess
import zipfile
from urllib.parse import urlsplit
from xml.etree import ElementTree

from ziydia_live.core import normalized

from .permissions import configure_direction

TIMING = {
    "auto": "تقدير مرن حسب المعنى",
    "target": "هدف بهامش",
    "exact": "مدة دقيقة",
    "range": "نطاق زمني",
    "text": "من كلمات المسودة",
    "audio": "من تسجيل صوتي",
    "reference": "إيقاع المرجع",
}
PANELS = {
    "auto": "توزيع دلالي مرن",
    "fixed": "عدد ثابت",
    "range": "حد أدنى وأعلى",
    "density": "كثافة العرض",
}
MENU = {
    "opening": (
        "سؤال",
        "مشهد غامض",
        "من قلب الحدث",
        "مفارقة",
        "صوت يسبق الصورة",
        "زمن ومكان",
        "مخاطبة المشاهد",
        "مدخل مخصص",
    ),
    "ending": (
        "عودة إلى سؤال البداية",
        "عبرة ضمنية",
        "عبرة صريحة",
        "سؤال للمشاهد",
        "تأمل الراوي",
        "نهاية مفتوحة",
        "خاتمة دائرية",
        "مقارنة",
        "نتيجة موجزة",
        "خاتمة مخصصة",
    ),
    "suspense": (
        "تأخير الكشف",
        "إظهار الأثر قبل السبب",
        "سؤال معلّق",
        "تغيير زاوية النظر",
        "تدرّج القرائن",
        "المفارقة",
        "قطع قبل الإجابة",
        "توازٍ بين مسارين",
        "عودة إلى تفصيل",
        "توقف قصير",
        "تضييق الكادر",
        "الصمت",
        "التوقع ثم التصحيح",
        "دعوة للتخمين",
    ),
    "art": (
        "حكاية مصوّرة بخطوط واضحة",
        "رسم يدوي",
        "ألوان مائية",
        "حبر",
        "قصة مصوّرة",
        "ورق مقصوص",
        "ظلال",
        "زخرفة تراثية",
        "منمنمات",
        "لوحة زيتية",
        "رسم طباشيري",
        "مسطّح",
        "شبه واقعي",
        "ثلاثي الأبعاد",
        "حبر وتهشير",
        "حفر بارز",
        "قلم رصاص",
        "جواش",
        "باستيل",
        "هندسي",
        "مسرح ورقي",
        "أحادي اللون",
        "هجين",
        "مخصص",
    ),
    "composition": (
        "راوٍ ومشهد مقابل",
        "تفصيل مقرّب",
        "مشهد واسع",
        "تكوين مركزي",
        "حوار جانبي",
        "تقسيم الكادر",
        "منظور الشخصية",
        "من أعلى",
        "تتابع قبل وبعد",
        "مخصص",
    ),
    "motion": (
        "حركة محدودة",
        "ثابت",
        "تقريب",
        "ابتعاد",
        "تتبّع",
        "حركة طبقات",
        "تحريك عنصر",
        "مخصص",
    ),
    "host": (
        "الحكواتي اليمني",
        "راوٍ ثابت",
        "راوٍ متناوب الموضع",
        "صوت دون ظهور",
        "مقدّم عند الانتقالات",
        "مقدّم في البداية والنهاية",
        "راوٍ مشارك",
        "هوية السلسلة",
        "مخصص",
    ),
    "voice": (
        "حكواتي واحد دافئ",
        "سرد هادئ",
        "وثائقي",
        "درامي",
        "طفولي مبسّط",
        "حوار بصوت الراوي",
        "أصوات متعدّدة",
        "تسجيل المالك",
        "صامت",
        "مخصص",
    ),
    "effects": ("طبيعية خفيفة", "بدون مؤثرات", "خفيفة جدًا", "متوسطة", "بارزة", "مخصصة"),
    "bubble": (
        "النص المنطوق كاملًا",
        "عبارة مختصرة",
        "كلمات محورية",
        "سرد منفصل",
        "حوار الشخصية",
        "سؤال",
        "عنوان",
        "اقتباس",
        "كلمة متتابعة",
        "نص على مراحل",
        "تسمية",
        "ترجمة منفصلة",
        "بدون نص",
        "مخصص",
    ),
    "shape": (
        "بيضاوية بيضاء بحد داكن",
        "مستطيلة مستديرة",
        "دائرية",
        "سحابية",
        "شريط",
        "مفتوحة",
        "إطار مزدوج",
        "تأمل",
        "تعجب",
        "حوار مزدوج",
        "بدون إطار",
        "مخصصة",
    ),
    "cut": (
        "قطع على المعنى",
        "قطع مباشر",
        "تلاشي قصير",
        "ثبات ثم قطع",
        "قطع مع الصوت",
        "مطابقة حركة",
        "انتقال تفصيل",
        "تتابع سريع",
        "إيقاع بطيء",
        "حسب الأداء",
        "مرجعي",
        "مخصص",
    ),
    "frame": ("أفقي 16:9", "عمودي 9:16", "مربع 1:1"),
}
OUTPUTS = (
    "فيديو بالفقاعات",
    "فيديو دون فقاعات",
    "معاينة",
    "تعليق الراوي",
    "المؤثرات",
    "مزيج الصوت",
    "الخلفيات",
    "الشخصيات",
    "الراوي الشفاف",
    "الفقاعات SVG",
    "نص TXT",
    "نص DOCX",
    "نص HTML",
    "نص PDF",
    "ترجمة SRT",
    "ترجمة VTT",
    "خطة JSON",
    "خط زمني OTIO/XML",
    "تقرير الجودة",
    "بطاقات المصادر",
    "حزمة التحرير ZIP",
)
DEFAULT_OUTPUTS = ("فيديو بالفقاعات", "معاينة", "خطة JSON", "تقرير الجودة")
RATES = {"calm": "متأنية", "normal": "متوازنة", "quick": "سريعة"}
PRESETS = {
    "quran": ["أصحاب الفيل", "أصحاب الجنة في سورة القلم", "أصحاب الكهف"],
    "fiction": [
        "فتاة تسمع جرسًا في بيت مهجور",
        "بائع يختار بين ربحه ووعده",
        "رسالة ضائعة في سوق صنعاء",
    ],
    "scholars": ["العابد جريج", "حكاية عالم يمني", "سيرة الإمام الهادي إلى الحق"],
}
REFERENCE = {
    "name": "العابد جريج",
    "seconds": 324,
    "boards": 75,
    "narrative_boards": 71,
    "words": 708,
    "purpose": "إيقاع وإخراج فقط",
}


def options():
    return {
        "timing": TIMING,
        "counts": PANELS,
        "presentation": MENU,
        "outputs": OUTPUTS,
        "default_outputs": DEFAULT_OUTPUTS,
        "rates": RATES,
        "ideas": PRESETS,
        "reference": REFERENCE,
    }


def classify(text):
    clean = normalized(text).translate(str.maketrans("أإآى", "اااي"))
    if re.search(
        r"\b(?:[وفبكل]?ال|لل)?قران(?:ي[ةه]?)?\b|\b(?:[وفبكل]?(?:ال)?)سور[ةه] |اية قرانية|اصحاب (?:الجنة|الفيل|الكهف|الاخدود|السبت|الرس)|ذي القرنين|ذو القرنين|ايات من",
        clean,
    ):
        return "quran"
    if re.search(
        r"حديثا? من عند|منسوب (?:الي|ل)|احاديث|ايه قرانيه|السنة المطهرة|رب العالمين|سبحانه وتعالي|جريج|النبي|نبي |رسول|حديث(?:ا|ه|ة)? (?:شريف|نبوي)|اختلق (?:لي )?حديث|اخترع (?:لي )?حديث|نصا? مقدسا?|(?:ايه|اية|ايات) من (?:كتاب الله|المصحف)|سند(?:ا)? (?:وهمي|مفتعل|مختلق)|الحديث الشريف|صحابي|الائمة|الصلاة والسلام|ابن رسول الله|خاتم النبيين|الامام|اهل البيت|الصحاب[ية]|عليه[ما]* السلام|ديني|صلي الله|تفسير|الانبياء|رضي الله|الخليفة|المسجد|عز وجل|السيرة النبوية|\bالله\b|ﷺ|قال تعالي|عن ابي هريرة|غزوة|الزكاة|المؤمنين|السنة النبوية|\b(?:موسي|ابراهيم|يوسف|نوح|عيسي) عليه",
        clean,
    ):
        return "faith"
    return None


def inspect_draft(raw, kind):
    """Read an owner's draft solely to count words and flag a protected topic. Never persist bytes."""
    if len(raw) > 2_000_000 or not raw:
        raise ValueError("اختر مسودة غير فارغة حتى ٢ ميغابايت.")
    try:
        if kind == "txt":
            body = raw.decode("utf-8-sig")
        elif kind == "docx":
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                entry = z.getinfo("word/document.xml")
                if entry.file_size > 4_000_000:
                    raise ValueError("حجم نص المسودة كبير.")
                xml = z.read(entry)
                if b"<!DOCTYPE" in xml.upper():
                    raise ValueError("صيغة مسودة غير مدعومة.")
                root = ElementTree.fromstring(xml)
                body = "\n".join(
                    "".join(x.text or "" for x in p.iterfind(".//{*}t"))
                    for p in root.iterfind(".//{*}p")
                )
        elif kind == "pdf" and raw.startswith(b"%PDF-"):
            details = subprocess.run(
                ["pdfinfo", "-"],
                input=raw,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=6,
                check=True,
            )
            length = re.search(rb"(?m)^Pages:\s+(\d+)", details.stdout)
            if not length or int(length[1]) > 40:
                raise ValueError("استخدم مسودة PDF من ٤٠ صفحة أو أقل.")
            result = subprocess.run(
                ["pdftotext", "-f", "1", "-l", "40", "-", "-"],
                input=raw,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=6,
                check=True,
            )
            body = result.stdout.decode("utf-8")
        else:
            raise ValueError("الصيغ المقبولة TXT وDOCX وPDF نصي.")
    except FileNotFoundError:
        raise ValueError(
            "لفحص PDF يلزم pdftotext من poppler-utils. يمكنك لصق نص المسودة."
        ) from None
    except (
        OSError,
        KeyError,
        zipfile.BadZipFile,
        RuntimeError,
        ElementTree.ParseError,
        subprocess.SubprocessError,
        UnicodeError,
    ):
        raise ValueError(
            "تعذّرت قراءة المسودة. استخدم نصًا عربيًا أو ملفًا صالحًا."
        ) from None
    words = len(re.findall(r"[^\W_]+", normalized(body)))
    if not 1 <= words <= 100000:
        raise ValueError("لم نجد نصًا قابلًا للقياس ضمن حدود المسودة.")
    return {"kind": kind, "words": words, "protected": bool(classify(body))}


def configure(data, field, choice, number, audiences):
    def multi(key, available, default):
        values = data.get(key, default)
        if (
            not isinstance(values, (list, tuple))
            or len(values) > len(available)
            or any(not isinstance(x, str) or x not in available for x in values)
        ):
            raise ValueError("راجع الاختيارات المتعددة.")
        return list(dict.fromkeys(values))

    strategy = data.get("presentation", {})
    if not isinstance(strategy, dict) or set(strategy) - MENU.keys():
        raise ValueError("توجيه إخراجي غير معروف.")
    visual = {k: strategy.get(k, v[0]) for k, v in MENU.items()}
    if any(v not in MENU[k] for k, v in visual.items()):
        raise ValueError("راجع تفاصيل الإخراج والسرد.")
    if any("مخصص" in v for v in visual.values()) and not field("notes", 800):
        raise ValueError("اشرح التخصيص في ملاحظات مدير الإنتاج.")
    duration = choice(
        "duration_mode", TIMING, "target" if data.get("seconds") else "auto"
    )
    panels = choice("panel_mode", PANELS, "fixed" if data.get("panels") else "auto")
    script = data.get("measurement", {})
    if not isinstance(script, dict):
        raise TypeError("قياسات المسودة غير صالحة.")
    if script:
        if (
            script.get("kind") not in ("txt", "docx", "pdf")
            or type(script.get("words")) is not int
            or not 1 <= script["words"] <= 100000
            or type(script.get("protected")) is not bool
        ):
            raise ValueError("قياسات المسودة غير صالحة.")
        script = {k: script[k] for k in ("kind", "words", "protected")}
    if data.get("draft"):
        script = inspect_draft(field("draft", 40000).encode("utf-8"), "txt")
    ref = field("reference_link", 600)
    if ref:
        uri = urlsplit(ref)
        if (
            uri.scheme != "https"
            or not uri.hostname
            or uri.username
            or uri.password
            or any(c.isspace() for c in ref)
        ):
            raise ValueError("أدخل رابطًا مرجعيًا عامًا يبدأ بـ https دون بيانات دخول.")
    outputs = multi("outputs", OUTPUTS, DEFAULT_OUTPUTS)
    if not outputs:
        raise ValueError("حدد مخرجًا واحدًا على الأقل.")
    return {
        "framing": choice("framing", ("rules", "local"), "rules"),
        "idea": field("idea", 18000),
        **configure_direction(data, field, choice, number),
        "lead": field("lead", 60),
        "motif": field("motif", 60),
        "turn": field("turn", 300),
        "feel_from": field("feel_from", 48),
        "feel_to": field("feel_to", 48),
        "approach": choice(
            "approach",
            ("adaptive", "detail", "witness", "distance", "echo"),
            "adaptive",
        ),
        "perspective": choice("perspective", ("primary", "alternate"), "primary"),
        "fiction_reader": choice("fiction_reader", ("auto", "rules"), "auto"),
        "series": field("series", 100),
        "reference_link": ref,
        "audiences": multi("audiences", audiences, []),
        "measurement": script,
        "audio_seconds": number("audio_seconds", 0, 0, 86400),
        "duration_mode": duration,
        "tolerance": number("tolerance", 10, 0, 50),
        "time_min": number("time_min", 0, 0, 86400),
        "time_max": number("time_max", 0, 0, 86400),
        "panel_mode": panels,
        "panel_min": number("panel_min", 0, 0, 20000),
        "panel_max": number("panel_max", 0, 0, 20000),
        "density": choice("density", RATES, "normal"),
        "presentation": visual,
        "outputs": outputs,
        "retries": number("retries", 5, 0, 5),
        "evidence_type": choice(
            "evidence_type",
            ("unknown", "original", "documented", "religious"),
            "unknown",
        ),
        "quality_level": choice(
            "quality_level",
            ("explore", "draft", "standard", "professional", "excellent", "custom"),
            "excellent",
        ),
        "target_score": number("target_score", 95, 0, 100),
        "terms_keep": field("terms_keep", 250),
        "terms_avoid": field("terms_avoid", 250),
    }


def validate(b):
    mode = b["duration_mode"]
    if mode in ("target", "exact") and not b["seconds"]:
        raise ValueError("أدخل مدة السرد بالثواني.")
    if mode == "range" and not 0 < b["time_min"] <= b["time_max"]:
        raise ValueError("نطاق الزمن غير صالح. حدّد البداية والنهاية بالثواني.")
    if mode == "audio" and not b["audio_seconds"]:
        raise ValueError("حمّل تسجيلك لقياس مدته أو أدخل زمنه الصحيح.")
    if mode == "text" and not b["measurement"]:
        raise ValueError("ألصق نص المسودة أو اختر ملفًا لحساب مدته.")
    if b["panel_mode"] == "fixed" and not b["panels"]:
        raise ValueError("اكتب عدد اللوحات الثابت.")
    if b["panel_mode"] == "range" and not 0 < b["panel_min"] <= b["panel_max"]:
        raise ValueError("راجع نطاق عدد اللوحات.")
    if "custom" in b["audiences"] and not b["notes"]:
        raise ValueError("صف جمهورك في الملاحظات.")
    if b["panel_mode"] != "fixed":
        b["panels"] = 0
    if mode not in ("target", "exact"):
        b["seconds"] = 0
    return b
