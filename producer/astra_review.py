"""V6 integrity and alignment guards. Never invent or replace a creative choice."""
import re
from .astra import check
from .astra_contract import AXES
from .concepts import CRITERIA, RECIPES
from .reading import fold


def exploration(value, counts, requested):
    ideas, developed = value["ideas"], value["developed"]
    ids = {v["code"] for v in ideas}
    chosen = {v["code"] for v in developed}
    check(len(set(value["dimensions"])) == len(value["dimensions"]) == len(AXES), "تحتاج القراءة إلى 18 بُعدًا.")
    check(len(ids) == len(ideas) == counts[0] and ids <= set(range(1,len(RECIPES)+1))
          and len({v["idea"] for v in ideas}) == len({v["name"] for v in ideas}) == len(ideas),
          "يلزم عدد الأفكار المطلوب بأكواد وأفكار مختلفة.")
    check(len(chosen) == len(developed) == counts[1] and chosen <= ids
          and len({(v["opening"],v["middle"],v["ending"]) for v in developed}) == len(developed)
          and (not requested or requested in chosen), "راجع عدد المعالجات المطوّرة وأكوادها وتمايزها.")


def selection(value, context, read):
    finalists, beats = value["finalists"], value["beats"]
    codes = {v["code"] for v in finalists}
    check(len(codes) == len(finalists) == context["counts"][2]
          and codes <= {v["code"] for v in read["developed"]}
          and value["selected"] in codes
          and all(len(x["ratings"]) == len(CRITERIA) and all(1<=v<=5 for v in x["ratings"])
                  for x in finalists), "راجع النهائيين والمقارنة بمعاييرها الخمسة عشر.")
    b = context["brief"]
    check(not b["method_code"] or b["method_code"] == value["selected"], "غيّر النموذج اختيار المالك.")
    n = len(beats)
    check(1<=n<=240 and 0<=value["reveal"]<=n
          and (value["reveal"]>0) == (value["secret"]!="-"), "عدد اللوحات أو توقيت الكشف غير صالح.")
    check((b["panel_mode"]!="fixed" or n==b["panels"])
          and (b["panel_mode"]!="range" or b["panel_min"]<=n<=b["panel_max"])
          and (b["panel_mode"]!="density" or n==context["estimate"]["panels"]),
          "عدد اللوحات لا يطابق طلب المالك.")
    stages=[x["stage"] for x in beats]
    check(1<=min(stages) and max(stages)<=7 and stages==sorted(stages)
          and [ref for x in beats for ref in x["refs"]]==list(range(1,len(context["parts"])+1)),
          "يجب ترتيب المراحل وتغطية كل مقطع مرة واحدة.")


def line(shot):
    return " ".join(m["words"] for m in shot["moments"] if m["words"])


def duration(shot):
    return sum(m["ms"] for m in shot["moments"])


def contains(word,text):
    return bool(re.search(r"(?<!\w)(?:[وفبكل]?ال|[وفبكل])?"+re.escape(fold(word))+r"(?!\w)",fold(text)))


def alignment(context, choice, shots):
    """Describe defects for Astra to repair. Semantic judgement requires the critic too."""
    b=context["brief"]
    p=b["presentation"]
    quiet=p["voice"]=="صامت"
    reveal,secret=choice["reveal"],choice["secret"]
    faults=[]
    seen=set()
    for j,(beat,x) in enumerate(zip(choice["beats"],shots,strict=True),1):
        def require(test,msg):
            if not test:
                faults.append(dict(index=j,problem=msg))
        speech=line(x)
        parts=[context["parts"][ref-1] for ref in beat["refs"]]
        expected=(" " if b["verbatim"] else "، ").join(parts)
        if quiet or parts or j>1 or b["verbatim"] or b["freedom"]<=1:
            require(speech==("" if quiet else expected),"أعد كلمات المقطع حرفيًا أو احفظ الوقفة بلا نطق.")
        require(x["visual"] not in seen,"تكرّر الوصف الحركي.")
        seen.add(x["visual"])
        require(1<=x["intensity"]<=5 and bool(x["moments"])
                and all(100<=m["ms"]<=86400000 for m in x["moments"])
                and duration(x)>=300,"راجع شدة الأداء ومدد اللحظات.")
        spoken_ms = sum(m["ms"] for m in x["moments"] if m["words"])
        require(not speech or len(speech.split())*60000<=spoken_ms*context["rate"]*1.15,
                "العبارة أطول من زمن النطق.")
        require((x["cadence"]=="صامت")== (not speech),"تعليمات النطق تخالف الصمت.")
        if "؟" not in speech and "?" not in speech:
            require(x["cadence"]!="متسائل" and "آخر السؤال" not in x["cue"]
                    and "نهاية السؤال" not in x["cue"],"نبرة استفهام مع جملة غير استفهامية.")
        shown=x["host"]!="غائب"
        require(bool(x["gesture"].strip())==shown,"وحّد ظهور الحكواتي وإيماءته.")
        if not shown:
            require(not re.search("الحكواتي|الراوي",x["visual"]),"لا تضع الحكواتي في وصف كادر يغيب عنه.")
        if b["hosting"]=="hidden" or p["host"]=="صوت دون ظهور":
            require(not shown,"طلب المالك إخفاء الحكواتي.")
        elif b["hosting"]=="reference" and p["host"]=="الحكواتي اليمني":
            require(shown,"حضور الحكواتي مطلوب في الوضع المرجعي.")
        elif b["hosting"]=="edges" or p["host"]=="مقدّم في البداية والنهاية":
            require(shown==(j in (1,len(shots))),"التزم بحضور الطرفين.")
        if b["motion_level"]==0 or p["motion"]=="ثابت" or b["authority"]["motion"]=="lock":
            require(x["camera"]=="still","الحركة مقفلة.")
        if b["motion_level"] == 1:
            require(x["camera"]!="pan","المستوى الأول يمنع الحركة الأفقية.")
        if b["motion_level"] == 2:
            require(x["camera"]!="out","المستوى الثاني يمنع الابتعاد.")
        if speech:
            require(contains(x["sync"],speech),"حدّد كلمة تزامن من المنطوق.")
            forbidden = [fold(t).strip() for t in re.split("[،,]", b["terms_avoid"])]
            require(not any(t and t in fold(speech) for t in forbidden), "تضمّن المنطوق تعبيرًا مستبعدًا.")
        if quiet or p["effects"]=="بدون مؤثرات":
            require(x["effect"]=="دون مؤثر","المؤثرات معطّلة.")
        require(not re.search("موسيق|موسيقي",x["effect"]),"الموسيقى معطلة.")
        if reveal and j<reveal:
            public=" ".join([speech,x["visual"],x["effect"],x["gesture"],x["cast"],x["prop"]]
                            +[m["visual"] for m in x["moments"]])
            require(not contains(secret,public),"تسرّب الجواب قبل لوحة الكشف.")
        if j==reveal:
            moments=x["moments"]
            k=next((i for i,m in enumerate(moments) if contains(secret,m["words"])),None)
            if not quiet:
                require(k is not None and contains(secret,moments[k]["words"].split()[0])
                        and contains(secret,moments[k]["visual"])
                        and not any(contains(secret,m["visual"]) for m in moments[:k]),
                        "ابدأ لحظة مستقلة بكلمة الكشف نفسها دون إظهارها قبلها.")
            require(contains(secret,x["visual"]) and any(contains(secret,m["visual"]) for m in moments),
                    "أظهر دليل الكشف في الفعل وفي لحظته، لا في الكلام وحده.")
    total=sum(duration(x) for x in shots)
    if b["duration_mode"]!="auto" or b["audio_seconds"]:
        lo,hi=context["estimate"]["seconds_range"]
        if not lo*1000<=total<=hi*1000:
            faults.append(dict(index=len(shots),problem=f"المدة {total}ms خارج المجال {lo}–{hi} ثانية. عدّل توزيع الوقت."))
    return faults


def review(result,shots,offset=0):
    rows=result["reviews"]
    check([x["index"] for x in rows]==list(range(offset+1,offset+len(shots)+1)),
          "يجب مراجعة كل لوحة مرة بالترتيب.")
    check(all(r["evidence"] in x["visual"] and len(r["evidence"].strip())>=2
              for r,x in zip(rows,shots)), "يلزم اقتباس دليل من الفعل البصري لكل لوحة.")
    changes=[r["index"] for r in rows if r["decision"]!="keep"]
    check(result["verdict"]==("revise" if changes else "pass"),"الحكم لا يطابق قرارات اللوحات.")
    return changes


def patched(response, shots, required):
    edits=response["changes"]
    check(len(edits)==len(required) and {v["index"]for v in edits}==set(required),
          "يجب تصحيح اللوحات المعلّمة وحدها دون تكرار.")
    result=shots.copy()
    for v in edits:
        k=v["index"]-1
        check(shots[k]!=v["board"],"لم يتغيّر محتوى اللوحة المطلوبة.")
        result[k]=v["board"]
    return result
