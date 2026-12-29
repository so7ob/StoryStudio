"""Versioned, opt-in production practices. A card cannot carry facts or raw source text."""

import json
import secrets

from ziydia_live.core import write

SCOPES = {
    "studio": "الاستوديو",
    "producer": "مدير الإنتاج",
    "agent": "الوكيل",
    "team": "الفريق",
    "project": "المشروع",
    "series": "السلسلة",
    "story": "القصة",
    "scene": "اللوحة",
    "owner": "المستخدم",
    "session": "الجلسة",
}
SECTIONS = (
    "السياسات",
    "الموضوعات",
    "الفئات",
    "اللغة",
    "اللهجة",
    "القصص القرآنية",
    "مناهج البحث",
    "التحقيق",
    "الاستبعاد",
    "الحبكة",
    "الافتتاح",
    "التشويق",
    "الخاتمة",
    "الهوية",
    "الراوي",
    "الإيماءات",
    "التكوين",
    "الاستمرارية",
    "الألوان",
    "الأداء",
    "النطق",
    "المؤثرات",
    "الفقاعات",
    "الخط",
    "الإيقاع",
    "المونتاج",
    "الوكالات",
    "الموارد",
    "التكاليف",
    "الجودة",
)
PRACTICES = {
    "look": (
        "تأخير الكشف",
        "التشويق",
        "اختبر اللقطة السابقة للكشف دون صوت. احذف كل ما يجيب عن السؤال مبكرًا.",
        9,
    ),
    "gaze": (
        "وضوح الإيماءة",
        "الإيماءات",
        "وجّه بصر المقدّم ويديه إلى نقطة اهتمام واحدة دون حجبها.",
        9,
    ),
    "words": (
        "تقسيم الفقاعة الطويلة",
        "الفقاعات",
        "قسّم العبارة على وقفة مفهومة واختبر السطر الأخير في عرض الهاتف.",
        10,
    ),
    "lexicon": (
        "تجربة نطق الأسماء",
        "النطق",
        "اعزل الأسماء في عينة نطق قصيرة وراجعها قبل التسجيل الكامل.",
        13,
    ),
    "breath": (
        "فسحة بعد التحوّل",
        "الإيقاع",
        "اختبر لحظة صمت طبيعية عند التحول دون إطالة تلقائية.",
        16,
    ),
    "repeat": (
        "كشف تكرار اللقطات",
        "الجودة",
        "بدّل لوحتين متجاورتين تجريبيًا. إن لم يتغير المعنى فأعد النظر في التكرار.",
        17,
    ),
    "context": (
        "التمييز بين القول والشرح",
        "التحقيق",
        "أشر لكل جملة إلى صاحب القول وافصل الحاشية عن متن النص.",
        4,
    ),
}


def catalog():
    return {
        "scopes": SCOPES,
        "sections": SECTIONS,
        "practices": {k: v[0] for k, v in PRACTICES.items()},
    }


class Knowledge:
    def __init__(self, root):
        self.path = root / "producer" / "practices.json"
        self.live = []
        self.rows = (
            json.loads(self.path.read_text(encoding="utf-8"))
            if self.path.exists()
            else []
        )

    def visible(self):
        return [d.copy() for d in self.rows + self.live if d["active"]]

    def change(self, state, data, stamp):
        if data["action"] == "disable_card":
            card = next(
                (
                    c
                    for c in self.rows + self.live
                    if c["id"] == data.get("card") and c["active"]
                ),
                None,
            )
            if not card:
                raise ValueError("التوجيه غير متاح.")
            card.update(active=False, retired=stamp)
        else:
            scope, key = data.get("scope"), data.get("practice")
            if (
                not isinstance(scope, str)
                or scope not in SCOPES
                or not isinstance(key, str)
                or key not in PRACTICES
            ):
                raise ValueError("اختر نطاقًا وتوجيهًا معروفين.")
            name, section, rule, stage = PRACTICES[key]
            subject = {
                "story": state["id"],
                "project": state["id"],
                "series": state["brief"].get("series"),
                "agent": state["steps"][stage - 1]["owners"][0],
                "team": "A01..A11",
                "producer": "A01",
            }.get(scope, "local")
            if scope == "scene":
                index = data.get("board")
                if type(index) is not int or not 1 <= index <= (
                    state["info"]["estimates"]["panels"] or 0
                ):
                    raise ValueError("اختر رقم لوحة ضمن الخطة.")
                subject = f"{state['id']}/{index}"
            if not subject:
                raise ValueError("حدّد اسم السلسلة في الطلب ثم احفظ التوجيه.")
            if any(
                (c["key"], c["scope"], c["subject"]) == (key, scope, subject)
                for c in self.visible()
            ):
                raise ValueError("التوجيه محفوظ مسبقًا لهذا النطاق.")
            card = {
                "id": secrets.token_hex(8),
                "key": key,
                "title": name,
                "category": section,
                "instruction": rule,
                "stage": stage,
                "subject": subject,
                "scope": scope,
                "created": stamp,
                "active": True,
                "origin": "owner",
                "evidence": False,
                "version": 1,
            }
            (self.live if scope == "session" else self.rows).append(card)
        if card["scope"] != "session":
            write(self.path, self.rows)

    def apply(self, s):
        used = []
        for c in self.visible():
            subject, scope = c["subject"], c["scope"]
            if scope in ("project", "story") and subject != s["id"]:
                continue
            if scope == "series" and subject != s["brief"].get("series"):
                continue
            if scope == "scene" and (
                subject.split("/")[0] != s["id"]
                or int(subject.split("/")[1]) > s["info"]["estimates"]["panels"]
            ):
                continue
            key = c["key"]
            if key not in PRACTICES:
                continue
            title, section, rule, stage = PRACTICES[key]
            step = s["steps"][stage - 1]
            if step["status"] == "SKIPPED":
                continue
            if scope == "agent" and subject not in step["owners"]:
                continue
            if scope == "scene":
                rule = "اللوحة " + subject.split("/")[1] + " · " + rule
            if rule in step["instruction"]:
                continue
            step["instruction"] += " " + rule
            used.append(
                {
                    "id": c["id"],
                    "title": title,
                    "scope": SCOPES[scope],
                    "rule": rule,
                    "section": section,
                    "step": step["id"],
                }
            )
        s["info"]["applied_practices"] = used
