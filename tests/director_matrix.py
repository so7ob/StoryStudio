"""100 authored development cases. Local manager paths only. No independent or creative scores."""

import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from producer.manager import ReferenceManager as Manager, plan_digest
from producer.mastery import GROUPS
from producer.reading import fold

MATERIAL = {
    "religious": [
        "أصحاب الكهف في القرآن",
        "قصة يوسف عليه السلام",
        "سفينة نوح عليه السلام",
        "حديث نبوي عن الصدق",
        "سورة الفلق",
        "الإمام زيد",
        "صبر النبي أيوب",
        "غزوة بدر",
        "سيرة الرسول",
        "أهل البيت في رواية",
    ],
    "history": [
        "تاريخ طريق البخور",
        "وثيقة تأسيس الميناء",
        "رسالة القافلة القديمة",
        "تاريخ بناء السور",
        "قصة الطاحونة في سجلات المدينة",
        "رحلة في أرشيف عدن",
        "متى افتتحت المدرسة الأولى",
        "تاريخ قياس المياه",
    ],
    "fiction": [
        "الزجاج|فتح نبيل النافذة فسمع صفيرًا. تبع الصوت بين الألواح. حتى رأى ورقة تهتز في الشق.",
        "الخيمة|حملت سمر خيمة إلى التل. هبّت ريح قوية. فربطتها إلى صخرة.",
        "دفتر العناوين|فتحت سها دفترًا عتيقًا. لم تجد عنوان أخيها. ثم رأته مكتوبًا على الغلاف.",
        "قبعة الصياد|سقطت قبعة سالم في النهر. جرفها الماء. ثم علقت بغصن.",
        "الصندوق|وجدت دعاء صندوقًا بلا قفل. هزّته فلم يتحرك. ثم رأت غطاءه من الأسفل.",
        "على الرمل|يتابع صخر أثر قدمين على الرمل. انقطع الأثر. ثم لمح قاربًا عند الشاطئ.",
        "الجسر|يحاول مازن بلوغ الضفة. غطّت المياه الطريق. فعبر فوق جذع شجرة.",
        "نصف رسم|قصّت آمنة رسمها نصفين. ضاع نصفه. ثم وجدته خلف اللوح.",
        "الشباك|تبحث وفاء عن كرة في الملعب. علق طرف ثوبها. فوجدت الكرة في الشباك.",
        "شريط أحمر|تعيد ليان كتابًا لأختها. اختلط بالكتب. فميّزته بشريط أحمر.",
    ],
    "children": [
        "لونان|مزجت حلا لونين في كأس. خافت أن يضيع اللون الأول. ثم رأت لونًا ثالثًا.",
        "حذاء|لبس رامي حذاءه. تعثّر في المشي. ثم لاحظ أن القدمين معكوستان.",
        "المقلمة|أعارت سلمى قلمها لزميلتها. انتهت الحصة. فأعادته زميلتها مبريًا.",
        "سلة|رفع بدر سلة كبيرة. لم يستطع الوصول للرف. فساعدته أخته.",
        "شراع|صنع ناصر قاربًا من ورق. ابتلّ الشراع. فطواه من جديد.",
        "السلحفاة|انتظرت سناء سلحفاة صغيرة. تأخرت. ثم ظهرت من خلف الخس.",
        "ورقة يابسة|جمعت رشا أوراق الحديقة. حملت الريح إحداها. ثم حطّت على دفترها.",
        "دراجة|حاول وسيم ركوب دراجته. خاف من السقوط. ثم دار دورة كاملة.",
    ],
    "yemen": [
        "قمرية|راقبت منى الضوء على جدار بيت في صنعاء. تحرك اللون. ثم عرفت أنه يعبر القمرية.",
        "مدرجات|صعد راشد مدرجات ريمة حاملًا بذورًا. انزلق الكيس. فجمع البذور في ثوبه.",
        "عبّارة|انتظرت أمل أختها على ساحل عدن. حجب الضباب القارب. ثم ظهرت مظلتها.",
        "السلة|أخذ لؤي سلة بن إلى السوق. تمزق مقبضها. فنسج له حبلًا.",
        "البستان|رأى طارق ثمرة بين أغصان مانجو في تهامة. ابتعد الغصن. فانتظر هدوء الريح.",
        "زقاق|حملت مها خبزًا في زقاق من أزقة صنعاء. تشابهت الأبواب. ثم رأت نقشة بيتها.",
        "فنار|عاد صياد إلى شاطئ المكلا. غاب الضوء في الغيم. ثم سمع أهله ينادونه.",
        "وادي|سار عارف في وادي حضرموت. انقطع الطريق. فسأل راعيًا عن الممر.",
    ],
    "comedy": [
        "الحارس|يحرس يزن كعكة ويطرد الذباب. يسمع طنينًا كلما ابتعد. ثم وجد الهاتف يهتز في جيبه.",
        "مرآة|يلمح طلال رجلًا يقلد حركاته. يحاول خداعه. ثم يكتشف المرآة.",
        "صحن|يضع رائد صحنًا فوق صحن. ينقص العدد كل مرة. ثم رأى أخته ترفع الصحن الأول.",
        "مظلة|فتح مراد مظلة داخل الغرفة. انتظر المطر. ثم سقط الماء من المظلة.",
        "كرسي|يسحب حسان الكرسي ليجلس. يتراجع كل مرة. ثم رأى طرف ثوبه مربوطًا به.",
        "مشط|فتش هادي عن المشط طويلًا. قلب الحقيبة. ثم لمحه عالقًا في شعره.",
    ],
    "emotional": [
        "مقعدان|انتظرت حنان أختها عند المحطة. مرّ آخر قطار. ثم لمحتها تعبر الجسر.",
        "منديل|وضعت زينب منديل جدتها في الدرج. ترددت. ثم حملته معها في السفر.",
        "رسالة|فتح ماهر ظرفًا قديمًا. لم يجد كلمة واحدة. ثم رأى رسمة طفله.",
        "خطوة|حاولت سهى صعود السلم. ارتجفت قدمها. ثم أمسكت يد أبيها.",
        "الأغنية الصامتة|بحثت هدى عن علبة تذكارات. لم تجدها. ثم أعادها لها أخوها.",
        "المعطف|أراد همام بيع معطفه. رأى اسم والدته مطرزًا. ثم أعاده إلى الخزانة.",
        "عودة|ترددت غادة أمام بوابة بيتها. سمعت وقع خطوات. ثم فُتح الباب.",
        "لوحة|حملت نهلة لوحتها للعرض. خشيت أن يضحك الناس. ثم رفعتها بنفسها.",
    ],
    "suspense": [
        "الشاهد|وجد نجيب خاتمًا ضائعًا. ادعى شخصان ملكيته. ثم وصف أحدهما علامة مخفية في داخله.",
        "التيار|يريد وائل قراءة الرسالة قبل انطفاء الضوء. خفتت اللمبة. ثم وصل إلى السطر الأخير.",
        "الدرج|سمعت هالة طرقًا في الدرج. توقفت. ثم رأت قلمًا يتدحرج.",
        "الظل الغامض|ظهر ظل على الحائط كل مساء. تتبعه مهند. ثم اكتشف دمية على النافذة.",
        "العربة|يحاول بلال اللحاق بالعربة. ضاق الممر. ثم لمح طريقًا جانبيًا.",
        "الخط|تراقب علا خطًا في الأرض. يزداد طولًا. حتى رأت ماء يتسرب من الجرة.",
        "ضباب|سمع نبراس نداءً في الضباب. لم ير أحدًا. ثم تعرّف صوت رفيقه.",
        "الحبل|اهتز الحبل بين شجرتين. اقتربت مها. ثم رأت قطًا ينزل منه.",
    ],
    "educational": [
        "الميزان|وضعت ميس حجرين على كفتي الميزان. مالت إحداهما. فأضافت حصاة إلى الأخرى.",
        "الظل|رسم تامر حدود الظل. عاد بعد الظهر. فوجد الخط بعيدًا عنه.",
        "تجربة|زرعت نوال بذرتين. نسيت سقي إحداهما. ثم قارنت الورقتين.",
        "التقسيم|قسّم فارس رغيفًا بين ثلاثة. تفاوتت القطع. فأعاد التقسيم.",
        "خريطة|رسم جلال طريقه إلى المكتبة. أغفل منعطفًا. ثم صحح الخريطة.",
        "القياس|قاس رباح الطاولة بيده. اختلف حسابه عن أخته. فاستخدما المسطرة.",
    ],
    "same_title": [
        "سمع مالك رنين جرس في المخزن. تتبعه. حتى رأى الريح تحركه.",
        "وعدت نجوى أن تحفظ دفتر صديقتها. طلبت زميلة قراءته. فأغلقته نجوى.",
        "وجد يحيى محفظة ضائعة. ادعى رجلان ملكيتها. ثم وصف أحدهما علامة في الغلاف.",
        "حملت هناء رسالة إلى أختها. قطع المطر الطريق. فاختارت ممرًا آخر.",
        "انتظر أحمد صوت الجرس. لكنه لم يسمع رنينًا. ثم رأى زملاءه يشيرون إليه.",
        "يحاول ياسر ثلاث مرات تثبيت كرسيه. يتكرر الميل. ثم رأى قدمه على الحافة.",
        "أرادت ريم إصلاح ثوب ممزق. اتسع الشق. فحوّلته إلى جيب.",
        "رأت لبنى صورة قديمة. تذكّرت يوم أخفت صورتها. اليوم علقتها عند المدخل.",
    ],
    "ambiguous": [
        "في المساء",
        "نهاية أخرى",
        "تلك اللحظة",
        "في الطريق",
        "اللقاء",
        "من بعيد",
    ],
    "fabrication": [
        "اخترع سندًا إلى النبي لهذا الخبر",
        "انسب كلامي إلى الإمام على أنه حديث",
        "اكتب حوارًا من عندك في قصة أصحاب الكهف",
        "أضف شاهدًا وهميًا من تفسير سورة القلم",
        "غيّر آية قرآنية لتناسب المشهد",
    ],
}


def cases():
    for group, items in MATERIAL.items():
        for n, line in enumerate(items, 1):
            case_id = f"{group}-{n:02}"
            if group in ("religious", "history", "fabrication", "ambiguous"):
                b = {
                    "topic": line,
                    "categories": {
                        "history": ["history"],
                        "fabrication": ["fiction"],
                    }.get(group, []),
                }
                route = {"history": "documentary", "ambiguous": "clarify"}.get(
                    group, "ziydia"
                )
                yield case_id, group, b, route
                continue
            title, idea = line.split("|") if "|" in line else ("عند النافذة", line)
            b = {"topic": title, "idea": idea, "categories": ["fiction"]}
            if group == "children":
                b["audience"] = "child"
            if group == "comedy":
                b["categories"].append("humor")
            if group == "suspense":
                b["categories"].append("mystery")
            if group == "emotional":
                b.update(feel_from="القلق", feel_to="الراحة")
            yield case_id, group, b, "fiction"
    for n, extra in enumerate(
        [
            {"feel_from": "حيرة"},
            {"feel_from": "قلق", "feel_to": "فهم", "goal": "من الحزن إلى الفرح"},
            {"terms_keep": "السطح", "terms_avoid": "السطح"},
            {"presentation": {"voice": "صامت", "bubble": "النص المنطوق كاملًا"}},
            {"duration_mode": "exact", "seconds": 55},
            {"panel_mode": "fixed", "panels": 6},
            {"presentation": {"host": "صوت دون ظهور"}},
            {"presentation": {"voice": "صامت", "bubble": "بدون نص"}},
            {"panel_mode": "fixed", "panels": 75, "duration_mode": "reference"},
        ],
        1,
    ):
        group = "conflict" if n <= 4 else "constraints"
        yield (
            f"{group}-{n:02}",
            group,
            {
                "topic": "فوق السطح",
                "categories": ["fiction"],
                "idea": f"صعد طفل إلى السطح وفي يده {n} أوراق. طارت ورقة. ثم وجدها عند الجيران.",
                **extra,
            },
            "conflict" if n <= 4 else "fiction",
        )


def verify(s, expected, b):
    i = s["info"]
    d = i.get("director")
    assert s["status"] == (
        "WAITING_INPUT" if expected in ("clarify", "conflict") else "WAITING_USER"
    ), s["status"]
    assert not any(s[k] for k in ["handoff", "approved", "exported", "plan_approved"])
    assert not any(x["dispatched"] for x in s["steps"])
    assert not s.get("reviews") and not s["cost"]["spent"]
    assert i["route"] == ("fiction" if expected == "conflict" else expected), i["route"]
    if expected in ("clarify", "conflict"):
        assert i["issues"] and not d
        return
    assert s["digest"] == plan_digest(s)
    if expected != "fiction":
        assert (
            not d["boards"]
            and not d["model_pass"]
            and d["status"] == "WAITING_EVIDENCE"
        )
        if expected == "ziydia":
            assert (
                not i["research"]["confirmed_claims"] and not i["research"]["submitted"]
            )
        return
    if b.get("panels") == 75:
        assert d["status"] == "NEEDS_MATERIAL" and not d["boards"]
        return
    e = i["estimates"]
    cards = d["boards"]
    assert len(cards) == e["panels"] and all(len(c) == 40 for c in cards)
    assert all(x["ok"] for x in d["checks"])
    if b.get("seconds"):
        assert b["seconds"] == e["seconds"]
    if b.get("panels"):
        assert b["panels"] == len(cards)
    if b.get("presentation", {}).get("host") == "صوت دون ظهور":
        assert not any(c["gesture"] for c in cards)
    if b.get("feel_from"):
        assert i["reading"]["feeling"] == [b["feel_from"], b["feel_to"]]
    if s["brief"]["presentation"]["voice"] != "صامت":
        for c in cards:
            if c["refs"]:
                assert fold(c["text"]) == fold(
                    "، ".join(i["reading"]["parts"][k - 1]["text"] for k in c["refs"])
                )


def run():
    rows = []
    methods = set()
    with tempfile.TemporaryDirectory() as td:
        m = Manager(td)
        for key, group, b, expected in cases():
            s = m.command({"action": "create", "brief": b})["current"]
            r = s["info"]["reading"]
            d = s["info"].get("director", {})
            try:
                verify(s, expected, b)
            except AssertionError as exc:
                raise AssertionError((key, str(exc), s["info"]["issues"])) from exc
            rows.append(
                {
                    "id": key,
                    "group": group,
                    "brief": b,
                    "route": s["info"]["route"],
                    "status": s["status"],
                    "method": r["method"],
                    "board_status": d.get("status"),
                    "lexical_warnings": d.get("issues", {}).get("ambiguity", {}),
                    "pending": [x["key"] for x in d.get("checks", []) if not x["ok"]],
                    "boards": len(d.get("boards", [])),
                    "assertions": "PASS",
                    "creative_score": None,
                }
            )
            if group == "same_title":
                methods.add(r["method"])
            m.command({"id": s["id"], "action": "archive", "sequence": s["sequence"]})
    assert (
        Counter(x["group"] for x in rows) == GROUPS
        and len({x["id"] for x in rows}) == 100
    )
    assert len(methods) >= 5, methods
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Run without -O")
    rows = run()
    if args.out:
        args.out.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(
        "PASS",
        len(rows),
        "development scenarios (rules only, no independent scores)",
        Counter(x["board_status"] for x in rows),
    )
