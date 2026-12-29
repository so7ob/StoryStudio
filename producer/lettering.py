"""Arabic overlay contract. Geometry stays distinct from picture instructions."""

import re


def layer(line, actor, display, presentation, timed=False):
    """Bind each cue to its painting region and to the original sequence of characters."""
    style = presentation["bubble"]
    full = style == "النص المنطوق كاملًا"
    separate = style in ("ترجمة منفصلة", "سرد منفصل")
    if separate and not timed:
        from .timeline import phrase_cues

        display = phrase_cues(line, "النص المنطوق كاملًا")
    if not display:
        return []
    direction = (
        "يسار"
        if actor["side"] == "يمين"
        else "يمين"
        if actor["side"] == "يسار"
        else "وسط"
    )
    shape = presentation["shape"]
    result = []
    cursor = 0
    for j, c in enumerate(display, 1):
        text = c["text"]
        start = c.get("source_start", line["text"].find(text, cursor))
        if start >= 0:
            cursor = start + len(text)
        zone = "أسفل" if separate else "أعلى"
        if style == "تسمية":
            zone = "تسمية"
        elif style in ("عنوان", "سؤال"):
            zone = "محور"
        elif shape == "شريط":
            zone = "شريط"
        area = f"{zone} {direction}" if zone != "شريط" else "شريط بعرض الصورة"
        result.append(
            {
                "id": line["id"] + "-" + str(j),
                "board": line["id"],
                "text": text,
                "order": j,
                **{k:c[k] for k in ("caption","bold","break_before") if k in c},
                "mode": style,
                "shape": shape,
                "region": area,
                "from": c["from"],
                "to": c["to"],
                "source_start": start,
                "source_end": cursor if start >= 0 else None,
                "dir": "rtl",
                "locale": "ar",
                "font": "Story",
                "size": 37 if len(text) < 46 else 32,
                "weight": 700,
                "align": "center",
                "ink": "#132f32",
                "paper": "#fffaf0",
                "safe_margin": 18,
                "leading": 1.65,
                "max_lines": 3,
                "narrator_side": actor["side"],
                "separate": separate,
                "tail": actor["shown"] and not separate,
                "protected": full or separate or style == "اقتباس",
                "matched": start >= 0,
                "punctuation": bool(re.search("[؟!،؛.…]$", text)),
            }
        )
    return result


def validate(layer, cards):
    problems = []
    ordered = {x["id"]: x for x in cards}
    for row in layer:
        source = ordered[row["board"]]
        if not source["clock"][0] <= row["from"] < row["to"] <= source["clock"][1]:
            problems.append(row["id"] + " زمن الطبقة")
        if row["protected"] and (
            not row["matched"]
            or source["text"][row["source_start"] : row["source_end"]] != row["text"]
        ):
            problems.append(row["id"] + " تعديل عبارة محمية")
    return problems
