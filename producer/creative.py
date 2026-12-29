"""Turn one request into a grounded, reversible directorial proposal."""

import re

from .factual import GUARDED, evidence_plan
from .intent import conflict, trajectory
from .reading import fold, lexeme, read_request, tokens
from .reading_model import LENSES, MOODS
from .treatments import METHODS


def short(t, n=85):
    if len(t) <= n:
        return t
    return t[:n].rsplit(" ", 1)[0] + "…"


def label(word):
    if not word:
        return ""
    core = lexeme(word)
    if core in {"امراة", "اهل", "الي", "بعد"} or " " in word:
        return word
    # Preserve the spelling of hamzas when stripping a suffix or a determiner.
    text = re.sub(r"[\u064b-\u065f]", "", word)
    pos = fold(text).find(core)
    noun = text[pos : pos + len(core)] if pos >= 0 else core
    return "ال" + noun


def hook(r, m):
    """Compose a question from what may already be seen. Never from the protected turn."""
    key = r["method"]
    detail = label(r["prop"])
    title = r["premise"]
    lead = r["lead"]
    if not detail:
        return (
            f"في بداية «{short(title, 52)}»… " + m.hook if len(title) < 55 else m.hook
        )
    if key == "sound":
        location = re.search(
            r"(?:خلف|قرب|عند|من داخل|من|تحت|فوق|وراء)\s+[^،.؟]+$", title
        )
        where = " " + short(location[0], 35) if location else ""
        if "جرس" in detail:
            return f"ما الذي يجعل {detail} يرنّ{where}؟"
        if "بئر" in detail:
            return f"ما مصدر الصوت في {detail}؟"
        sound = next(
            (
                x
                for x in ["صفير", "حفيف", "رنين", "صدى", "نداء", "همس", "خشخشة"]
                if x in title
            ),
            "صوت",
        )
        return f"ما سرّ ال{sound}{where}؟" if where else f"ما سرّ ال{sound} عند {detail}؟"
    if key == "promise":
        if re.search(r"الدور|دوره|الصف|دور[ًا]?", title):
            return (
                "ماذا يبقى من الوعد حين يطلب الصديق أن يسبق غيره؟"
                if "صديق" in r["pressure"]
                else "كيف يُحفظ حقّ الغائب حين يحين دوره؟"
            )
        if re.search("ضعف|ثمن|مال|سعر|عرض", fold(r["pressure"])):
            return f"إذا تغيّر ثمن {detail}، فهل يتغيّر الوعد؟"
        return f"بين {detail} والوعد، ما الذي سيحسم القرار؟"
    if key == "clue" and re.search(
        "عقرب|توقيت|كل ساعة|يدور|يتحرك|ينطفئ|يضيء", fold(r["turn"])
    ):
        return (
            f"هل تكفي ملامح {detail} لإثبات ملكيتها، أم نحتاج إلى ملاحظة كيف تعمل؟"
            if detail.endswith("ة")
            else f"ما الذي لا يظهر في صورة {detail} ويعرفه صاحبه؟"
        )
    if key == "clue":
        return (
            f"أيّ علامة على {detail} تكشف صاحبه؟"
            if not detail.endswith("ة")
            else f"أيّ علامة على {detail} تكشف صاحبها؟"
        )
    if key == "absence":
        if len(r["parts"]) >= 9:
            expected = next(
                (
                    x["text"]
                    for x in r["parts"][:4]
                    if re.search("عادة|اعتاد|تتكرر|كل يوم|كل صباح", x["text"])
                ),
                "",
            )
            if expected:
                return f"ما الذي تغيّر هذه المرّة في «{short(title, 48)}»؟"
        if "جرس" in detail:
            return "كيف نعرف أن الوقت حان إذا لم يرنّ الجرس؟"
        return f"ما الإشارة التي ننتظرها عند {detail}؟"
    if key == "journey":
        if detail == "الطريق":
            return "أيّ مسار بقي متاحًا للعبور؟"
        return (
            f"هل يسعف الوقت {lead} لإيصال {detail}؟"
            if lead and re.search("تحمل|يحمل|يوصل|توصيل", fold(title))
            else f"ما الذي يعترض الرحلة عند {detail}؟"
        )
    if key == "repeat":
        return f"لماذا تتكرّر المشكلة مع {detail} في كل محاولة؟"
    if key == "memory":
        if re.search(r"بقعة|لون|ضوء|قمرية", title):
            return "كيف يتغيّر ما نراه حين نتذكّر من كان هنا؟"
        return (
            f"كيف يتغيّر معنى {detail} نفسه بين الأمس واليوم؟"
            if not detail.endswith("ة")
            else f"كيف يتغيّر معنى {detail} نفسها بين الأمس واليوم؟"
        )
    if key == "reversal":
        return f"أيّ تفصيل غاب عنّا عند {detail}؟"
    if key == "race":
        actor = f"أمام {r['lead']}" if r["lead"] else "أمامنا"
        return f"كم بقي من الوقت {actor}؟ راقبوا {detail}."
    if key == "action" and "يحمل" in title:
        return "هل يتّسع المكان لما نحمله؟"
    if key == "repair":
        return f"ما أوّل علامة على تغيّر حال {detail}؟"
    if key == "secret" and "رسالة" in detail:
        return (
            "كيف تُقرأ رسالة بلا كلمات؟"
            if re.search("حرف|كلمة|بيضاء", r["pressure"])
            else "أين تختبئ الإجابة في الرسالة؟"
        )
    if key == "secret":
        return f"أيّ تفصيل فاتنا حين نظرنا إلى {detail}؟"
    if key == "gesture":
        return f"ما الذي لفت النظر إلى {detail}؟"
    return f"ما أثر هذه الخطوة على {detail}؟"


def start_reading(b, info):
    r = read_request(b, info)
    m = METHODS[r["method"]] if r["is_fiction"] else evidence_plan(b, info, r)
    r["lenses"] = list(m.lenses)
    r["moods"] = list(m.moods)
    r["name"] = m.name
    r["reason"] = m.reason
    r["rhythm"] = list(m.rhythm)
    r["variant"] = b["perspective"]
    if r["variant"] == "alternate":
        r["rhythm"][0] += 2
        r["rhythm"][1] -= 2
    if r["is_fiction"]:
        r["question"] = hook(r, m)
        r["policy"] = "تلخيص من مدخلات المالك. الصور والأسئلة مقترحات قابلة للتصحيح."
        r["concern"] = "ما الفعل الذي يكشف النتيجة؟" if not r["turn"] else ""
    info["reading"] = r
    return r


def working_limits(b, info):
    r = info["reading"]
    if r["is_fiction"] and (issue := conflict(b)):
        info["issues"].append(issue)
    if not r["is_fiction"] and b["motif"]:
        info["estimates"]["warnings"].append(
            "يظل التفصيل البصري المطلوب قيد التحقيق. لا يعامل كشاهد."
        )
    if r["insufficient"]:
        info["issues"].append(
            f"عنوان «{b['topic']}» لا يحدّد الحدث. أضف في خانة الفكرة مَن يريد ماذا، وما الذي يعوقه. يمكن ترك النهاية مفتوحة."
        )
    if (
        r["is_fiction"]
        and b["turn"]
        and not b["idea"]
        and not b["lead"]
        and len(b["topic"].split()) < 3
    ):
        info["issues"].append(
            "ذكرت التحوّل وحده. أضف لحظة سابقة له حتى لا يبدأ العرض بالنتيجة."
        )
    if (
        b["motif"]
        and r["turn"]
        and fold(b["motif"]) in fold(r["turn"])
        and fold(b["motif"]) not in fold(r["premise"])
    ):
        info["issues"].append(
            "وضعت عنصرًا من لحظة الكشف ضمن تفاصيل البداية. حدّد ما يُرى قبل الكشف أو اترك التفصيل للمدير."
        )
    if (
        b["presentation"]["voice"] == "صامت"
        and b["presentation"]["opening"] == "صوت يسبق الصورة"
        and b["presentation"]["effects"] == "بدون مؤثرات"
    ):
        info["issues"].append(
            "يتطلب افتتاح الصوت مسارًا مسموعًا. غيّر المدخل أو فعّل الصوت."
        )


def first_line(b, question, key):
    """A performance test only, excluded from story text and from factual paths."""
    if b["presentation"]["voice"] == "صامت" or b.get("verbatim"):
        return ""
    dialect = b["language"]
    if (
        dialect == "blend"
        and b["yemeni"]
        or dialect in {"white", "sanaa", "aden", "hadramout"}
    ):
        starts = {
            "sound": "اسمعوا معي… ",
            "absence": "قدكم منتظرين؟ ",
            "promise": "قولوا لي يا جماعة، ",
            "clue": "ركّزوا معي… ",
            "memory": "تِذكروا؟ ",
            "repair": "شوفوا معي، ",
            "repeat": "عادها مرّة ثانية؟ ",
            "journey": "يا ترى، ",
            "race": "بسرعة يا جماعة… ",
            "secret": "خلّونا نتأمّل… ",
            "reversal": "تخيّلوا معي… ",
        }
        line = starts.get(key, "دحين، ") + question
    else:
        line = question
    if any(
        fold(t) in fold(line) for t in re.split("[،,]", b["terms_avoid"]) if t.strip()
    ):
        return ""
    return line


def opening_subject(r):
    """A motif can stay off camera even when someone has already named it."""
    k, alt = r["method"], r["variant"] == "alternate"
    if k in ("sound", "gesture", "absence"):
        return r["lead"] or "اتجاه النظر"
    if alt and k in ("clue", "promise", "secret", "journey"):
        return {
            "clue": "موضع من يدّعي الملكية",
            "promise": "طرف الاختيار",
            "secret": "الفراغ",
            "journey": "اتجاه الطريق",
        }[k]
    return r["prop"] or r["lead"] or r.get("subject") or r["lens"]


def stage_opening(r):
    """Relate the visible subject to the action, without forcing both into view."""
    k = r["method"]
    actor = "«" + r["lead"] + "»" if r["lead"] else "الشخصية"
    if k == "absence":
        return f"احسب طول السكون من ثبات نظرة {actor} بعد فوات الموعد."
    if k in ("sound", "gesture"):
        if k == "sound":
            barrier = re.search(
                r"(?:خلف|وراء)\s+((?:ال)?(?:باب|جدار|ستار|سور|نافذة)\b[^،.؟]*)",
                r["premise"],
            )
            if barrier:
                return f"توقّف مع نظرة {actor} عند «{short(barrier[1], 34)}». لا تعبر إلى الجهة الأخرى بعد."
        return f"اترك مجالًا أمام نظرة {actor} حتى تستقر عند الحافة."
    if r["variant"] == "alternate" or not r["prop"]:
        return ""
    prop = "«" + label(r["prop"]) + "»"
    return {
        "promise": f"اترك مسافة صغيرة بين يد {actor} و{prop} تكفي لرؤية التردّد.",
        "clue": f"احتفظ بالحجم نفسه عند العودة إلى {prop} كي يسهل اختبار الوصف.",
        "repeat": f"ثبّت نقطة انطلاق {prop} في ذاكرة المشاهد قبل تكرار الحركة.",
        "memory": f"اجعل {prop} نقطة التقاء الزمنين.",
        "repair": f"اقترب من الجزء المتضرر في {prop} من زاوية نظر {actor}.",
        "journey": f"دع العين تنتقل من {prop} إلى المسافة الباقية أمام {actor}.",
        "reversal": f"حدّد موقع {prop} من الحافة حتى نستعيده عند العودة.",
        "race": f"اجعل {prop} مرجعًا يقيس به المشاهد مقدار التقدّم.",
    }.get(k, f"وجّه النظر إلى {prop} لحظة تغيّر الفعل.")


def adapt_frames(r, start, wait, reveal, response, echo):
    """Distinguish different physical clues or changes within the same narrative technique."""
    tension = fold(r["pressure"])
    turn = fold(r["turn"])
    evidence = fold(" ".join(x["text"] for x in r["parts"]))
    k = r["method"]
    if k == "clue" and re.search("عقرب|كل ساعة|توقيت|يدور|يتحرك|ينطفئ|يضيء", turn):
        start += " اجعل التفصيل ثابتًا في لقطة البداية حتى لا نعرف سلوكه بعد."
        wait = "ثبّت حجم القطعة وموضعها، وامنح المشاهد لحظة يتوقع فيها الحركة المعتادة."
        reveal = (
            "لا تقطع أثناء الحركة الفارقة. أظهر ما يحدث قبلها وما يحدث بعدها في اللقطة نفسها. راجع «"
            + short(r["turn"])
            + "»."
        )
        response = "أعد مركز النظر إلى الجزء المتحرك بعد اكتمال الاختبار."
        echo = "أعد زاوية البداية وانتظر الحركة التي أصبح المشاهد يعرف موعدها."
    elif k == "clue" and re.search("خدش|شق|حفر|نقش|كسر|علامة|كتابة", turn):
        reveal += " أدر القطعة داخل الكادر حتى يصبح موضع العلامة مواجهًا للعين."
    elif k == "sound":
        if re.search("يعلو|ازداد|يزداد|يشتد|يخفت|يضعف|كلما", tension):
            start += " افصل بين ما يتحرك ببطء وما يزداد سماعًا."
            wait = "كرّر زاوية واحدة في لحظتين تتفاوت فيهما شدة الصوت. احتفظ بمصدره خارج الصورة."
            reveal += " أظهر الصلة بين التغيّر المرئي والتغيّر المسموع بنفس الإيقاع."
            echo = "أعد اللحظتين من زاوية يستطيع المشاهد فيها أن يتنبّأ بتغيّر الصوت."
        elif re.search("تبع|اقتفي|من .* الي|تتبع", tension):
            wait = "انقل اتجاه النظر مع البحث مرة واحدة، ثم توقّف قبل آخر التفاتة. احجب الطرف الآخر."
            reveal += " تابع خط النظر إلى أن يجد المشاهد السبب بنفسه."
    elif k == "promise" and re.search("سعر|ثمن|ربح|ضعف", evidence):
        start += " اترك للإغراء حيّزًا من الصورة يكبر كلما اقترب زمن الحسم، دون اختراع نقود أو كتابة سعر."
        if re.search("قلب|اغلق|اقفل|اخفي|غط", turn):
            reveal += (
                " اجعل ما يُحجب بالحركة نفسها يجيب عن السؤال، دون لافتة تشرح النتيجة."
            )
    elif k == "memory":
        wait += " طابق مكان اللون أو الملمس من صورة إلى أخرى، وتجنّب وسم الزمن بالكتابة."
    elif k == "repeat" and re.search("يرفع راسه|ترفع راسها|من اعلي|فوق", turn):
        reveal += " ارفع حدود الكادر مع النظرة، لا قبلها."
    elif k == "journey" and re.search("مصباح|ضوء|نقطة|منارة", turn):
        reveal += " تكفي نقطة ضوء في المسافة. لا تقطع إلى داخل المكان البعيد."
    elif k == "repair" and re.search("حافة|تمزق|شق|جز[اي]|نصف", evidence):
        start += " ارسم حدّ الانفصال بدقّة واترك له مكانًا ثابتًا."
        reveal += " اتبع الحدّ حتى يصير جزءًا من الشكل الجديد بدل أن يختفي."
    elif k == "race" and re.search("ضوء|ينطفئ|مصباح|تغرب", evidence):
        wait = "دَع المساحة المضيئة تضيق بين اللقطات. لا تضف عقارب ساعة إلى الصورة."
    return start, wait, reveal, response, echo


def direct_story(s, interpretation=None):
    """All model decisions come from the current request's finite choices."""
    b, i = s["brief"], s["info"]
    p = b["presentation"]
    r = i["reading"]
    k = r["method"]
    fiction = r["is_fiction"]
    method = METHODS[k] if fiction else GUARDED[k]
    alt = b["perspective"] == "alternate"
    source = interpretation or {}
    lens = source.get("lens", r["lenses"][0])
    mood = source.get("emotion", r["moods"][0])
    if interpretation:
        idx = int(source["tension"]) - 1
        # Segment 1 maps to offset 0 and can itself contain the conflict.
        r["pressure"] = r["parts"][idx]["text"] if len(r["parts"]) > 1 else ""
    if alt:
        lens = next(x for x in r["lenses"] if x != lens)
    start = method.other if alt else method.start
    opposite = method.start if alt else method.other
    pair, origin = trajectory(b) if fiction else ([], "")
    if pair:
        before, after = pair
        voice = f"ابدأ بإحساس {before}، ثم غيّر النبرة عند أول علامة على {after} قبل الوصول إلى الخاتمة."
    else:
        before, after, voice = MOODS[mood]
    r["feeling_origin"] = origin or (
        "اقتراح النموذج" if interpretation else "اقتراح القواعد"
    )
    name, cue = LENSES[lens]
    silent = p["voice"] == "صامت"
    young = bool({b["audience"], *b["audiences"]} & {"early", "child"})
    r["advice"] = source
    r["engine"] = "local_model" if interpretation else "rules"
    r["feeling"] = [before, after]
    r["lens"] = name
    r["lens_key"] = lens
    r["delivery"] = (
        "أعطِ الانتظار زمنًا بصريًا. شاهد التغيّر دون تعليق مسموع." if silent else voice
    )
    if young:
        r["delivery"] += (
            " كلمة مألوفة وفعل واحد في كل جملة."
            if not silent
            else "فعل واحد في كل لوحة."
        )
    r["alternative"] = {
        "name": "البدء بردّ الفعل" if not alt else "العودة إلى المعالجة الأولى",
        "opening": opposite,
        "tradeoff": "يغيّر ما يعرفه المشاهد في أول لقطة. يحتفظ بالمادة نفسها ويعيد توزيع زمن البداية والسياق.",
    }
    # The tone describes the host's reading of the material, not a historical actor.
    focus = r["prop"] or r["lead"]
    if fiction:
        if not focus:
            focus = short(r["premise"], 40)
        detail = stage_opening(r)
        if detail:
            start += " " + detail
        if r["pressure"]:
            r["why"] = (
                "العقبة التي غيّرت المسار في الموجز هي «"
                + short(r["pressure"])
                + "». "
                + method.reason
            )
        else:
            r["why"] = (
                "تنطلق المعالجة من «" + short(r["premise"]) + "». " + method.reason
            )
        r["preview"] = first_line(b, r["question"], k)
        if young and k == "journey" and r["lead"] and r["prop"]:
            r["question"] = (
                f"هل تصل {label(r['prop'])} في الوقت المناسب مع {r['lead']}؟"
            )
            r["preview"] = first_line(b, r["question"], k)
        decision = r["turn"] or "لم تُذكر نتيجة. اتفق على الفعل الحاسم قبل الرسم."
        hidden = method.exclude
        if r["turn"]:
            hidden += ". يؤجَّل من الموجز «" + short(r["turn"]) + "»."
        wait = method.wait + " " + cue
        reveal = method.reveal
        if r["turn"]:
            reveal += " طبّق القطع عند «" + short(r["turn"]) + "»."
        response = method.reaction
        echo = method.echo + f" اختبر صلة الخاتمة بتفصيل «{focus}»."
        aim = r["pressure"] or r["premise"]
        goal = (
            b["goal"]
            or f"فهم ما تغيّر في «{short(r['premise'], 66)}» من أثر الفعل الأخير."
        )
        use_question = r["question"]
        if p["opening"] != "سؤال":
            r["preview"] = ""
        r["frame_note"] = (
            "صياغة مؤقتة لتجربة أداء الحكواتي."
            if r["preview"]
            else "سؤال إخراجي للاسترشاد."
        )
        s["suggestion"] = {
            "name": method.name,
            "question": use_question,
            "visual": start,
        }
        start, wait, reveal, response, echo = adapt_frames(
            r, start, wait, reveal, response, echo
        )
        r["arc"] = [
            use_question,
            short(r["premise"]),
            short(aim),
            wait,
            "أخّر الحسم. " + method.exclude + " يبقى خارج الصورة.",
            short(decision, 140),
            echo,
        ]
    else:
        focus = r["subject"]
        use_question = r["question"]
        r["preview"] = ""
        r["frame_note"] = "سؤال بحثي، ولا يُنسب إلى صاحب الخبر."
        r["why"] = method.reason + " " + r["concern"]
        decision = "شرط الانتقال هو توثيق موضع الجواب ونسبته. لا جواب معتمد الآن."
        hidden = method.exclude
        wait, reveal, response, echo = (
            method.wait,
            method.reveal,
            method.reaction,
            method.echo,
        )
        goal = i["intent"]
        r["arc"] = [
            use_question,
            "تحديد نطاق «" + focus + "» وما يحتاج إلى إثبات.",
            r["concern"],
            wait,
            hidden + " يبقى معلّقًا.",
            reveal,
            echo,
        ]
    if not fiction and p["host"] == "صوت دون ظهور":
        start = "اعزل موضع السؤال عن موضع الجواب دون تصوير حدث غير موثّق. " + (
            "ابدأ من الفراغ في جهة الإجابة." if alt else "ابدأ من جهة السؤال."
        )
        wait = "ثبّت التكوين قبل أن يوحي بحركة لم تثبت."
        reveal = "غيّر موضع التركيز عند اللفظ المأذون فقط، واترك ما عداه خاليًا."
        response = "افصل التعقيب عن المنقول بتكوين ثانٍ."
        echo = "عُد إلى موضع السؤال مع حذف ما لا شاهد له."
        r["arc"][3:] = [wait, hidden, reveal, echo]
    if p["frame"] == "عمودي 9:16":
        start += " رتّب نقطتي الاهتمام رأسيًا واترك هوامش الهاتف خالية."
    if p["motion"] == "ثابت":
        start += " استخدم لوحات ثابتة. نفّذ تغيّر الحجم بين لوحتين بالقطع فقط."
    if young:
        start += " بسّط الخلفية إلى تفصيل واحد، وتجنّب التخويف."
    if fiction:
        s["suggestion"]["visual"] = start
    r.update(opening=start, withhold=hidden, decision=decision)
    i["intent"] = goal
    i["question"] = use_question
    i["direction"]["audio"] += " " + r["delivery"]
    s["steps"][12]["instruction"] += " " + r["delivery"]
    s["steps"][4]["instruction"] += " " + r["why"]
    s["steps"][8]["instruction"] += " " + start + " " + hidden + "."
    s["steps"][15]["instruction"] += " " + reveal
    for a, text in zip(i["arc"], r["arc"], strict=True):
        a["purpose"] = text
    i["arc"][-1]["purpose"] = p["ending"] + " · " + echo
    # Store semantic roles and separate panel instructions, not a final screenplay.
    return {
        "ask": (
            use_question,
            start,
            hidden,
            "هل يفهم المشاهد موضع السؤال دون أن يعرف الجواب؟",
            before,
        ),
        "wait": (
            r["pressure"] or r["concern"] or "لحظة الترقّب",
            wait,
            hidden,
            "هل تختلف اللحظة عما يليها حتى عند كتم الصوت وإخفاء الكلمات؟",
            before,
        ),
        "reveal": (
            decision,
            reveal,
            "ما لم يثبته التحقيق" if not fiction else "نتائج لاحقة غير مذكورة",
            "ما التغيّر الوحيد الذي يجيب عن سؤال البداية؟",
            "لحظة الفهم",
        ),
        "response": (
            "قراءة أثر التغيّر",
            response,
            "أي فعل إضافي غير وارد",
            "هل يظهر الفرق بين الشعورين من التكوين وحده؟",
            after,
        ),
        "close": (
            p["ending"],
            echo,
            "الوعظ المضاف أو نسبة رأي الراوي لغيره",
            "ماذا تعني الصورة الأولى عند عودتها؟",
            after,
        ),
    }


def check_grounding(s):
    i, b = s["info"], s["brief"]
    r = i.get("reading", {})
    if not r or not i.get("sample"):
        return False
    if not all(
        p["field"] in ("idea", "topic", "turn")
        and p["text"]
        and p["text"] in b[p["field"]]
        for p in r["parts"]
    ):
        return False
    if r["is_fiction"] != (i["route"] == "fiction"):
        return False
    if r["pressure"] and r["pressure"] not in [p["text"] for p in r["parts"]]:
        return False
    if r["is_fiction"]:
        if i["sample"][0]["role"] == "ask" and i["sample"][0][
            "focus"
        ] != opening_subject(r):
            return False
        expected, _ = trajectory(b)
        if expected and r.get("feeling") != expected:
            return False
        original = read_request(b, {"route": "fiction"})
        if any(
            original[a] != r[a]
            for a in (
                "method",
                "source",
                "parts",
                "premise",
                "turn",
                "lead",
                "prop",
                "pivot",
            )
        ):
            return False
        early = (
            " ".join(x["text"] for x in r["parts"][:4])
            if len(r["parts"]) >= 9
            else r["premise"]
        )
        if r["lead"] and r["lead"] not in (b["lead"] or early):
            return False
        if r["prop"] and r["prop"] not in (b["motif"] or early):
            return False
    if r.get("advice"):
        from .reading_model import accepted, request_for

        if not r["is_fiction"] or not accepted(request_for(b, r), r["advice"]):
            return False
        index = int(r["advice"]["tension"]) - 1
        if len(r["parts"]) > 1 and r["pressure"] != r["parts"][index]["text"]:
            return False
    if r["is_fiction"] and r["turn"]:
        known = {t for a in r["parts"][: r["pivot"]] for t in tokens(a["text"])}
        novel = {t for t in tokens(r["turn"]) if len(t) > 2} - known
        # A verbatim, multi-word spoiler in the presented part is actionable.
        # Staging notes about what to withhold are deliberately outside this check.
        for c in i["sample"]:
            if c["role"] not in ("ask", "wait"):
                continue
            visible = " ".join([c["meaning"], c["direction"], c["line"] or ""])
            if len(r["turn"].split()) >= 2 and fold(r["turn"]) in fold(visible):
                return False
            if len(novel.intersection(tokens(visible))) >= 3:
                return False
    if not r["is_fiction"] and (
        r["preview"] or r["turn"] or r["advice"] or s["suggestion"]
    ):
        return False
    return (
        not r["insufficient"]
        and len(r["arc"]) == 7
        and r["question"] == i["question"]
        and len({c["direction"] for c in i["sample"]}) == len(i["sample"])
        and all(c["feeling"] and c["cut"] and c["focus"] for c in i["sample"])
    )
