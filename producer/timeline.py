"""Millisecond timeline, lossless Arabic cues, and optional measured boundaries."""

import itertools
import re

from . import lettering
from .planning import allocate

STYLES = {
    "still": (3, 5, 4, 5, 5, 4, 6),
    "breath": (3, 3, 3, 4, 4, 4, 3),
    "fast": (6, 5, 4, 3, 2, 2, 1),
    "slow": (1, 2, 3, 4, 5, 6, 7),
    "children": (3, 5, 4, 5, 4, 5, 5),
    "comic": (2, 2, 2, 3, 5, 2, 5),
    "suspense": (2, 3, 3, 4, 6, 4, 2),
    "memory": (3, 5, 3, 6, 4, 4, 5),
    "dialogue": (3, 3, 4, 4, 4, 4, 3),
    "climax": (1, 2, 2, 4, 7, 4, 3),
    "reveal": (2, 3, 2, 3, 5, 7, 3),
    "contrast": (5, 1, 4, 1, 5, 2, 5),
    "step": (2, 3, 3, 4, 5, 5, 4),
    "pause": (2, 3, 2, 2, 7, 2, 6),
    "equal": (1,) * 7,
    "adaptive": (2, 2, 3, 4, 4, 3, 2),
}
CUTS = (
    "قطع مباشر",
    "قطع على المعنى",
    "قطع على الفعل",
    "مطابقة بصرية",
    "مطابقة نظرة",
    "عودة للتكوين",
    "إخفاء وإظهار",
    "ثبات قبل الكشف",
    "زمن متتابع",
    "تقابل",
    "انتقال هادئ",
    "سؤال وجواب",
    "تفصيل ثم الكل",
    "التقاط نظرة",
    "مسافة",
    "استرجاع",
    "انطفاء",
    "تركيز",
    "خروج الراوي",
    "تسليم الكلام",
    "لقطة استجابة",
    "تعاقب حركة",
    "ختام",
    "وقفة",
)
CAMERA = (
    "ثبات",
    "تقريب",
    "ابتعاد",
    "تتبّع أفقي",
    "تتبّع عمودي",
    "نقل البؤرة",
    "حركة أمامية",
    "تدرج عمق",
    "تأطير",
    "اتساع جانبي",
    "ميل خفيف",
    "دوران بصري",
    "قوس قصير",
    "تثبيت هدف",
    "متابعة يد",
    "نظرة علوية",
)
CONFLICTS = {
    "quality": "أطِل المدة بما يحفظ النص والوقفات.",
    "time": "اعرض النص لاختصار المالك قبل الالتزام.",
    "split": "قسّم القصة عند آخر جملة مكتملة قبل نفاد الزمن.",
    "hold": "أوقف التخطيط حتى يُرفع التعارض.",
    "count": "خفّض عدد لوحات الوقف وراجع كثافة الكلام.",
    "compress": "اختُبرت وقفات أقصر مع إبقاء الكلمات كاملة.",
}


def timing5(lines, slots, e, b):
    base = 700 if b["conflict_policy"] == "compress" else 1200
    floors = [
        max(base, round(60000 * len(x.split()) / (e["words_per_minute"] or 132)))
        for x in lines
    ]
    total = e["seconds"] * 1000
    remain = total - sum(floors)
    weights = [STYLES[b["rhythm_mode"]][stage] for stage in slots]
    if remain < 0:
        return allocate(total, floors), False
    return [a + b for a, b in zip(floors, allocate(remain, weights), strict=True)], True


def groups(text, limit=9):
    # Prefer pauses. Keep attached Arabic marks and fragments intact.
    chunks = []
    current = []
    for word in text.split():
        if current and len(current) >= limit:
            chunks.append(" ".join(current))
            current = []
        current.append(word)
        if word.endswith(("؟", ".", "!", "،", "؛", "…")) and len(current) >= 3:
            chunks.append(" ".join(current))
            current = []
    if current:
        chunks.append(" ".join(current))
    return chunks


def phrase_cues(c, style):
    line = c["text"]
    if style == "بدون نص" or not line or style in ("ترجمة منفصلة", "سرد منفصل"):
        return []
    if style == "عبارة مختصرة":
        line = " ".join(line.split()[:7])
    if style == "كلمات محورية":
        line = " ".join(c["keywords"])
    if style == "سؤال" and not line.endswith("؟"):
        return []
    if style in ("اقتباس", "حوار الشخصية"):
        line = " ".join(re.findall("«([^»]+)»", line))
    if style == "عنوان" and c["order"] > 1:
        return []
    chunks = groups(
        line, 1 if style == "كلمة متتابعة" else 6 if style == "نص على مراحل" else 9
    )
    if not chunks:
        return []
    widths = allocate(c["duration"], [len(k.split()) for k in chunks])
    now = c["clock"][0]
    items = []
    for seg, width in zip(chunks, widths, strict=True):
        items.append(
            {
                "from": now,
                "to": now + width,
                "text": seg,
                "board": c["id"],
                "dir": "rtl",
            }
        )
        now += width
    return items


def tracks(s, d):
    b = s["brief"]
    p = b["presentation"]
    boards = d["boards"]
    cues = []
    audio = []
    cuts = []
    checks = []
    words = 0
    static = (
        p["motion"] == "ثابت"
        or b["motion_level"] == 0
        or b["authority"]["motion"] == "lock"
    )
    for j, c in enumerate(boards):
        start, end = c["clock"]
        units = phrase_cues(c, p["bubble"])
        cues.extend(units)
        if (
            p["bubble"] == "النص المنطوق كاملًا"
            and " ".join(x["text"] for x in units) != c["text"]
        ):
            checks.append(c["id"] + " اختلاف البالون")
        words += len(c["text"].split())
        audio.append(
            {
                "board": c["id"],
                "in": start,
                "out": end,
                "line": c["text"],
                "speaker": "حكواتي واحد" if c["text"] else "صمت",
                "direction": c["delivery"],
                "fx": c["effect"],
                "fx_allowed": c["effect"] != "دون مؤثر",
                "music": False,
                "sync": c["sync"],
                "overlap": 0,
                "ducking": bool(c["text"] and c["effect"] != "دون مؤثر"),
                "pan": "وسط",
                "quiet": not bool(c["text"]),
                "source": "مقطع المالك"
                if c["refs"]
                else "افتتاح مقترح"
                if c["text"]
                else "وقفة",
                "rate": round(60000 * len(c["text"].split()) / max(1, end - start)),
                "voice": p["voice"],
                "breath": "نهاية المعنى",
                "space": c["location"],
                "timing": d.get("timing_origin", "تقدير"),
                "cue_count": len(units),
                "review": c["test"],
                "recorded": False,
                "approved": False,
            }
        )
        stage = int(c["scene"][1:]) - 1
        direction = ("still", "in", "pan", "pan", "still", "in", "out")[stage]
        if (
            static
            or b["motion_level"] == 1
            and direction == "pan"
            or b["motion_level"] == 2
            and direction == "out"
        ):
            direction = "still"
        cuts.append(
            {
                "from": start,
                "to": end,
                "board": c["id"],
                "scene": c["scene"],
                "previous": boards[j - 1]["id"] if j else "",
                "next": boards[j + 1]["id"] if j + 1 < len(boards) else "",
                "type": c["cut"],
                "size": c["size"],
                "angle": c["angle"],
                "motion": direction,
                "level": 0 if static else b["motion_level"],
                "focus": c["focus"],
                "text": c["text"],
                "action": c["action"],
                "actor": c["cast"],
                "continuity": c["link"],
                "duration": end - start,
                "symbol": c["prop"],
                "host": c["host"],
                "relation": c["relation"],
                "frame": p["frame"],
                "anchor": c["sync"],
                "visible": c["refs"],
                "review": c["test"],
            }
        )
    layers = []
    for line, actor in zip(boards, d["cast"], strict=True):
        layers.extend(
            lettering.layer(
                line, actor, [u for u in cues if u["board"] == line["id"]], p
            )
        )
    checks.extend(lettering.validate(layers, boards))
    silence = sum(c["duration"] for c in boards if not c["text"])
    return {
        "lettering": layers,
        "captions": cues,
        "audio": audio,
        "cuts": cuts,
        "issues": checks,
        "music": False,
        "total_ms": boards[-1]["clock"][1],
        "pace": {
            "words": words,
            "pause_ms": silence,
            "read_ms": boards[-1]["clock"][1] - silence,
            "longest_ms": max(c["duration"] for c in boards),
            "mean_ms": round(boards[-1]["clock"][1] / len(boards)),
            "cues": len(cues),
        },
        "conflict": "" if d["time_feasible"] else CONFLICTS[b["conflict_policy"]],
        "source": d.get("timing_origin", "تقدير مبدئي"),
        "published": False,
    }


def reassign(s, d, raw):
    edges = raw.get("boundaries")
    cards = d["boards"]
    if (
        not cards
        or not isinstance(edges, list)
        or len(edges) != len(cards) + 1
        or any(type(t) is not int for t in edges)
        or edges[0] != 0
        or edges[-1] != s["info"]["estimates"]["seconds"] * 1000
        or any(end - start < 300 for start, end in itertools.pairwise(edges))
    ):
        raise ValueError(
            "تحتاج كل لوحة إلى ٣٠٠ مللي ثانية على الأقل وتتابع متصل يغطّي مدة الخطة."
        )
    source = raw.get("origin", "manual")
    if source not in ("manual", "audio"):
        raise ValueError("مصدر توقيت غير معروف.")
    if source == "audio" and (
        type(raw.get("audio_ms")) is not int or abs(raw["audio_ms"] - edges[-1]) > 500
    ):
        raise ValueError("مدة الصوت تختلف عن زمن الخطة. أعد تقدير المدة من التسجيل.")
    for j, c in enumerate(cards):
        c["clock"] = edges[j : j + 2]
        c["duration"] = edges[j + 1] - edges[j]
    d["timing_origin"] = (
        "علامات المالك على تسجيل محلي" if source == "audio" else "توقيت يدوي من المالك"
    )
    d["time_feasible"] = True
    return d
