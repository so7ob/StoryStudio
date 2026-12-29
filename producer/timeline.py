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


LEADS = frozenset(
    [
        "حين",
        "حتى",
        "ثم",
        "عند",
        "عندما",
        "بينما",
        "لكن",
        "فاذا",
        "فإذا",
        "كي",
        "لأن",
        "قبل",
        "بعد",
        "فلم",
        "على",
        "إلى",
        "فوق",
        "تحت",
        "أمام",
        "خلف",
        "منذ",
    ]
)
ATTACHED = frozenset(
    [
        "من",
        "لا",
        "لم",
        "أن",
        "إن",
        "حين",
        "ثم",
        "عند",
        "قبل",
        "بعد",
        "في",
        "على",
        "إلى",
        "فوق",
        "مع",
        "كل",
        "بين",
        "يا",
        "كيف",
        "ما",
        "كان",
        "قد",
        "سوف",
        "هل",
        "لن",
        "حتى",
        "أو",
    ]
)


def groups(text, limit=9):
    """Split on pauses or a balanced clause boundary, never leave a forced one-word tail."""
    if limit < 1:
        raise ValueError("حدّ العبارات غير صالح.")
    words = text.split()
    if limit == 1:
        return words
    chunks = []
    start = 0
    while start < len(words):
        left = len(words) - start
        take = min(limit, left)
        # Keep audible punctuation together. Short last words stay in their clause.
        pause = next(
            (
                k
                for k in range(3, take + 1)
                if words[start + k - 1].endswith(("؟", ".", "!", "،", "؛", "…"))
                and left - k >= 2
            ),
            None,
        )
        if pause:
            take = pause
        elif left > limit:
            minimum = min(3, limit // 2)
            maximum = min(limit, left - minimum)
            target = left / ((left + limit - 1) // limit)

            def cost(k, start=start, target=target):
                before = words[start + k - 1]
                after = words[start + k]
                return (
                    (6 if before in ATTACHED else 0)
                    - (4 if after in LEADS else 0)
                    + abs(k - target)
                )

            take = min(range(max(1, minimum), maximum + 1), key=cost)
        chunks.append(" ".join(words[start : start + take]))
        start += take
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
        moments = d.get("moments", {}).get(c["id"])
        cumulative = d.get("revision") == 7 and p["bubble"] in (
            "النص المنطوق كاملًا", "ترجمة منفصلة", "سرد منفصل")
        if cumulative:
            from .v7_timing import screen
            units = [dict(state, board=c["id"], dir="rtl", **{"from":m["from"], "to":m["to"]})
                     for m,state in zip(moments,screen(moments),strict=True) if state["text"]]
        elif moments is None:
            units = phrase_cues(c, p["bubble"])
        else:
            units = []
            for m in moments:
                fragment = dict(c, text=m["text"], clock=[m["from"],m["to"]],
                                duration=m["to"]-m["from"])
                mode = p["bubble"]
                if mode in ("ترجمة منفصلة","سرد منفصل"):
                    mode = "النص المنطوق كاملًا"
                if mode == "كلمات محورية" and c["sync"] not in m["text"]:
                    continue
                if mode == "النص المنطوق كاملًا" and m["text"]:
                    # A timed phrase is already a semantic unit selected by the director.
                    units.append({"board": c["id"], "dir": "rtl", "text": m["text"],
                                  "from": m["from"], "to": m["to"]})
                else:
                    units.extend(phrase_cues(fragment,mode))
        cues.extend(units)
        if (
            p["bubble"] == "النص المنطوق كاملًا"
            and " ".join(x["text"] for x in (moments if cumulative else units) if x["text"]) != c["text"]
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
        if moments is not None:
            direction=s["info"]["creative"]["result"]["shots"][j]["camera"]
            talk_ms = sum(m["to"] - m["from"] for m in moments if m["text"])
            audio[-1].update(breath=c["delivery"], moments=moments,
                             rate=round(60000 * len(c["text"].split()) / max(1, talk_ms)))
        elif (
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
        if d.get("revision") == 7:
            from .boards import SHOTS
            events = []
            for m in moments:
                start = m["from"]
                events.append(dict(at=start, until=m["to"], visual=m["visual"],
                                   size=SHOTS[m["size"]][0], transition=m["transition"],
                                   motion_ms=start+m["motion_at"],
                                   fx_ms=start+m["fx_at"] if m["fx_at"]>=0 else None))
            cuts[-1]["subshots"] = events
            audio[-1]["fx_ms"] = next((v["fx_ms"] for v in events if v["fx_ms"] is not None), None)
    layers = []
    for line, actor in zip(boards, d["cast"], strict=True):
        layers.extend(
            lettering.layer(
                line, actor, [u for u in cues if u["board"] == line["id"]], p, timed="moments" in d
            )
        )
    checks.extend(lettering.validate(layers, boards))
    silence = sum(c["duration"] for c in boards if not c["text"])
    if "moments" in d:
        silence = sum(m["to"] - m["from"] for row in d["moments"].values() for m in row if not m["text"])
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
        or edges[-1] != round(s["info"]["estimates"]["seconds"] * 1000)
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
