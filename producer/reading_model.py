"""Shape and validate the optional fiction adviser's entire I/O."""

from .intent import trajectory

LENSES = {
    "gaze": ("اتجاه النظر", "ابدأ بالنظرة واجعل ما تتبعه خارج حدود الصورة."),
    "object": ("التفصيل", "قرّب التفصيل واترك حركة الشخصية عند حافة الصورة."),
    "space": ("المسافة", "اتّسع حتى تُقرأ المسافة بين الشخصية وما تسعى إليه."),
    "hand": ("حركة اليد", "توقّف عند آخر حركة لليد قبل تغيّر القرار."),
}
MOODS = {
    "curious": (
        "الحيرة",
        "الفهم",
        "اترك نهاية السؤال معلّقة، ثم اخفض النبرة عند اتضاح الصلة.",
    ),
    "relief": (
        "القلق",
        "الارتياح",
        "قصّر الجمل حين تشتد العقبة، ثم اسمح بنفَس كامل بعد انحسارها.",
    ),
    "warm": ("التردد", "الطمأنينة", "أبطئ قبل الاختيار وأدِّ النتيجة بهدوء دون وعظ."),
    "fun": ("التوقّع", "الدهشة", "ردّد الإيقاع نفسه ثم اكسره بوقفة قصيرة دون ضحك مسجّل."),
    "memory": (
        "الحنين",
        "الألفة",
        "ألِن النبرة عند التذكّر، وعد إلى إيقاع الحاضر عند رجوع التفصيل.",
    ),
    "resolve": (
        "الحيرة",
        "الحسم",
        "اترك السؤال مفتوحًا في الأداء ثم شدّد على فعل القرار وحده.",
    ),
}


def request_for(b, r):
    if not r["is_fiction"] or b["framing"] == "local" or b["fiction_reader"] == "rules":
        raise ValueError("هذا المسار لا يستقبل مضمونًا دينيًا أو مادة للتوثيق.")
    segments = {str(k + 1): v["text"] for k, v in enumerate(r["parts"])}
    candidates = {k: v for k, v in segments.items() if int(k) <= (r["pivot"] or 1)}
    moods = r["moods"]
    pair, _ = trajectory(b)
    if len(segments) > 16:
        # Bound the local context while keeping every *referenced* number unchanged.
        head = list(segments)[:6]
        tail = list(segments)[-6:]
        keep = head + tail + [k for k, v in segments.items() if v == r["pressure"]][:1]
        segments = {k: v for k, v in segments.items() if k in keep}
        candidates = {k: v for k, v in candidates.items() if k in keep}
    return {
        "segments": segments,
        "goal": b["goal"],
        "style": b["style"],
        "audience": b["audience"],
        "choices": {
            "tension": candidates,
            "lens": {k: LENSES[k][0] for k in r["lenses"]},
            "emotion": {"owner": " ← ".join(pair)}
            if pair
            else {k: MOODS[k][0] + " ← " + MOODS[k][1] for k in moods},
        },
    }


def accepted(request, answer):
    return (
        isinstance(answer, dict)
        and set(answer) == set(request["choices"])
        and all(
            isinstance(answer[k], str) and answer[k] in allowed
            for k, allowed in request["choices"].items()
        )
    )
