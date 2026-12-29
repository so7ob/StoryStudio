"""Read explicitly requested emotional movement without turning it into a story event."""

import re

from .reading import fold

# Retain the owner's spelling. A pair of manual fields also works for phrases or dialect.
CHANGE = re.compile(
    r"(?:^|\s)(?:من|يتحول|تتحول|تحول|نقل|انتقال|يتبدل|يتغير)\s+"
    r"(?:من\s+)?([ء-ي]+)\s+(?:الي|←)\s+([ء-ي]+)(?=$|[\s.،!؟])"
)


def trajectory(b):
    if b.get("feel_from") and b.get("feel_to"):
        return [b["feel_from"], b["feel_to"]], "اختيار المالك"
    goal = b["goal"]
    found = CHANGE.search(fold(goal))
    if not found or re.search(
        r"(?:لا|دون|لن|ليس|الا)\s+(?:ان\s+)?$",
        fold(goal)[: found.start()].rstrip() + " ",
    ):
        return [], ""
    pair = list(found.groups())

    def original(v):
        return next(
            (
                token
                for token in re.findall(r"[ء-ي\u064b-\u065f]+", goal)
                if fold(token) == v
            ),
            v,
        )

    if all(v in FEELINGS for v in [w.removeprefix("ال") for w in pair]):
        return [original(w) for w in pair], "من الهدف المكتوب"
    return [], ""


FEELINGS = {
    "خوف",
    "فضول",
    "حيرة",
    "فهم",
    "رهبة",
    "خوفا",
    "دهشة",
    "تردد",
    "حسم",
    "ثقة",
    "حنين",
    "امتنان",
    "ريبة",
    "سكينة",
    "طمانينة",
    "غضب",
    "رضا",
    "حزن",
    "فرح",
    "قلق",
    "ارتياح",
    "ملل",
    "اهتمام",
    "ياس",
    "امل",
    "احباط",
    "رغبة",
    "شجاعة",
    "ارتباك",
    "فخر",
    "استغراب",
    "يقين",
    "ندم",
    "توبة",
    "استياء",
    "راحة",
    "خجل",
    "جراة",
    "غيرة",
    "محبة",
    "قسوة",
    "رحمة",
    "تسرع",
    "صبر",
    "تاني",
}


def conflict(b):
    automatic, _ = trajectory({**b, "feel_from": "", "feel_to": ""})
    if bool(b.get("feel_from")) != bool(b.get("feel_to")):
        return "أكمل شعور البداية والنهاية معًا أو اترك الحقلين فارغين."
    if (
        automatic
        and b.get("feel_from")
        and [fold(x).removeprefix("ال") for x in automatic]
        != [fold(b[x]).removeprefix("ال") for x in ("feel_from", "feel_to")]
    ):
        return "المسار الشعوري المحدد يخالف الهدف المكتوب. صحّح الهدف أو الحقلين قبل التخطيط."
    return ""
