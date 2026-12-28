"""Build a portable RTL proof for the silent R00 layout. Run after tools/verify.py."""

import base64
import json
import re
from html import escape

from preview import inputs

from references import BOOKS, KINDS

args, d, folder = inputs(__doc__)
base = folder / "draft"
rows = json.loads((base / "timeline.json").read_text(encoding="utf-8"))
report = json.loads((base / "report.json").read_text(encoding="utf-8"))
if (
    report.get("approved") is not False
    or report.get("draft") is not True
    or len(rows) != len(d["scenes"])
    or any(
        any(row.get(k) != v for k, v in scene.items())
        for scene, row in zip(d["scenes"], rows)
    )
):
    raise ValueError("Rebuild the silent proof before creating the reader")
movie = (base / "review.mp4").read_bytes()


def stamp(secs):
    return f"{int(secs // 60):02}:{int(secs % 60):02}"


def link(url, label):
    return f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">{escape(label)}</a>'


def evidence(c):
    claim = d["sources"][c]
    ref_label = escape(claim["ref"]).replace("–", " إلى ")
    details = ""
    for item in claim["evidence"]:
        ref = link(
            item["url"],
            KINDS[item["type"]]
            + " · "
            + BOOKS[item["book_id"]]["title"]
            + " · ج"
            + str(item["volume"])
            + " ص"
            + str(item["page"]),
        )
        details += f"<li>{ref} <span>{escape(item['note'])}</span></li>"
    return f"<details><summary>{ref_label} <bdi>{c}</bdi></summary><p>{escape(claim['claim'])}</p><ul>{details}</ul></details>"


def button(i, r):
    return f'<button type="button" aria-label="اللقطة {i + 1}، {escape(r["bubble"])}" aria-pressed="{str(i == 0).lower()}" data-start="{r["start"]}"><bdi>{r["id"]}</bdi><span>{stamp(r["start"])}</span></button>'


def pane(i, r):
    parts = r.get("parts", [])
    caption = escape(r["narration"])
    if len(parts) > 1 and " ".join(p["text"] for p in parts) == r["narration"]:
        caption = "<br>".join(escape(p["text"]) for p in parts)
    extra = (
        '<p class="note">تتضمن هذه اللقطة تأمّلًا من الراوي.</p>'
        if r["kind"] == "reflection"
        else ""
    )
    side = "يسار" if r["side"] == "L" else "يمين"
    return f'''<section class="pane"{" hidden" if i else ""}>
<div class="tag"><bdi>{r["id"]}　{stamp(r["start"])} – {stamp(r["end"])}</bdi> <span>الراوي {side} الشاشة</span></div>
<h2>{escape(r["bubble"])}</h2><p class="speech">{caption}</p>{extra}
<h3>وصف اللوحة</h3><p class="desc">{escape(r["art"])}</p>
<h3>إحالات اللقطة</h3>{"".join(evidence(c) for c in r["refs"])}
</section>'''


template = """<!doctype html><html dir="rtl" lang="ar"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>@@TITLE@@</title>
<style>
*{box-sizing:border-box}body{--ink:#102f36;--teal:#146456;--paper:#faf6ed;margin:0;color:var(--ink);background:var(--paper);font:16px/1.8 "Noto Sans Arabic",Tahoma,Arial,sans-serif}
main{max-width:1240px;width:94%;margin:auto;padding-bottom:24px}.mast,.tag,header,footer{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}.mast{border-bottom:1px solid #c8cebd;padding:18px 0 13px;font-size:15px;font-weight:700;color:var(--teal)}
.logo{display:flex;align-items:center;gap:11px}.logo:before{content:"";display:block;width:19px;height:19px;border:5px solid var(--teal);border-radius:55% 8% 55% 8%;box-shadow:inset 0 0 0 3px var(--paper);background:#cc8c35}.stamp{font-size:13px;border-radius:4px;background:#f5e6c9;color:#754719;padding:3px 11px}
header{margin:25px 0 20px}h1,h2,h3,p{margin:0}h1,h2{line-height:1.5}h1{font-size:clamp(23px,3vw,36px);letter-spacing:0}header p,.note,.desc,footer{color:#445d61}.time{direction:ltr;font:600 17px monospace;white-space:nowrap}
.grid{display:grid;grid-template-columns:minmax(0,1.87fr) minmax(330px,1fr);gap:24px;align-items:start}.screen{position:sticky;top:15px}video{width:100%;aspect-ratio:16/9;border-radius:14px;display:block;background:#102736}
nav{display:grid;grid-template-columns:repeat(10,minmax(0,1fr));gap:5px;margin:15px 0 7px;direction:ltr}
button{background:transparent;border:1px solid #bbc8c1;padding:10px 0;border-radius:7px;font:700 15px monospace;cursor:pointer;color:var(--ink)}
button span{display:block;font:12px monospace;margin-top:5px}button:hover{border-color:var(--teal);background:#e5eee4}button[aria-pressed=true]{background:var(--teal);color:white;border-color:var(--teal)}
button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid #bc7915;outline-offset:2px}.note{font-size:14px}
.pane{background:#fffefa;border-radius:14px;padding:20px 22px;border:1px solid #dce0d4;border-top:5px solid var(--teal)}
.tag{font-size:13px;color:var(--teal);font-weight:bold}.tag bdi,summary bdi{font:700 14px monospace;direction:ltr}
h2{font-size:26px;margin:14px 0 6px}.speech{font-size:21px;line-height:1.85}.desc{font-size:16px}h3{font-size:15px;color:var(--teal);margin:19px 0 3px}
details{border-top:1px solid #e1e2db}summary{cursor:pointer;font-weight:700;padding:8px 0}summary bdi{float:left;line-height:29px;color:#46726a}
ul{list-style:none;padding:0;margin:9px 0 16px}li{margin:9px 0;font-size:15px}li span{display:block}a{color:#065e54;text-underline-offset:4px}
footer{margin-top:26px;border-top:1px solid #c8cebd;padding-top:16px;font-size:14px;align-items:flex-start}footer span{max-width:780px}
@media(max-width:910px){.grid{grid-template-columns:1fr}.screen{position:static}.pane{padding:16px 18px}nav{grid-template-columns:repeat(5,minmax(0,1fr));gap:6px}button{padding:8px 0}header{margin:17px 0}.mast{font-size:13px;gap:7px}.stamp{font-size:12px}h2{font-size:23px}.time{display:none}header p{font-size:14px}.grid{gap:15px}.speech{font-size:19px}}
.controls:not([hidden]){background:#102736;display:flex;align-items:center;gap:13px;padding:6px 14px 12px;border-radius:0 0 14px 14px;color:white}
video:not([controls]){border-radius:14px 14px 0 0;cursor:pointer}
#toggle{font:700 14px/1.5 "Noto Sans Arabic",Tahoma,sans-serif;background:#edbd78;border:0;color:#102736;padding:6px 14px;min-width:77px}
#toggle:hover{background:#ffe4ac}#progress{width:100%;min-width:0;flex:1;cursor:pointer;accent-color:#edbd78}
#timecode{font:14px monospace;direction:ltr}.controls input:focus-visible{outline:3px solid #edbd78}
@media(max-width:490px){.controls:not([hidden]){padding:6px 8px;gap:7px}#timecode{font-size:12px}#toggle{min-width:64px;padding:5px}}
</style></head><body>
<main>
<div class="mast"><span class="logo">استوديو القصص</span><span class="stamp">نسخة مراجعة صامتة</span></div>
<header><div><h1>@@TITLE@@</h1><p>سرد بالمعنى · عشر لقطات في دقيقة · الإحالات للمراجعة</p></div><span class="time">00:00 / 01:00</span></header>
<div class="grid"><div class="screen">
<video controls playsinline muted preload="auto" aria-label="معاينة نصية لتوقيت القصة" src="data:video/mp4;base64,@@MOVIE@@"></video>
<div class="controls" dir="ltr" hidden><button type="button" id="toggle">تشغيل</button><input type="range" id="progress" min="0" max="60" step="0.04" value="0" aria-label="موضع التشغيل بالثواني"><span id="timecode">00:00 / 01:00</span></div>
<nav aria-label="الانتقال بين اللقطات">@@NAV@@</nav>
<p class="note">شغّل المعاينة أو اختر رقم اللقطة لقراءة سردها وإحالاتها. يصف النص مكان الرسم المقترح، وتبقى الرسوم والتسجيل للمراجعة لاحقًا.</p>
</div><div id="panes">@@PANES@@</div></div>
<footer><span>المراجع · @@BOOKS@@</span><span>تظل موافقة المالك معلّقة.</span></footer>
</main>
<script>
const video=document.querySelector("video"),buttons=[...document.querySelectorAll("nav button")],panes=[...document.querySelectorAll(".pane")],clock=document.querySelector(".time");
const toggle=document.querySelector("#toggle"),progress=document.querySelector("#progress");
let active=0;
function sync(t){
 const secs=Math.floor(t);
 clock.textContent=String(Math.floor(secs/60)).padStart(2,"0")+":"+String(secs%60).padStart(2,"0")+" / 01:00";
 document.querySelector("#timecode").textContent=clock.textContent;
 progress.value=t;
 let n=0;
 for(let i=1;i<buttons.length;i++) if(Number(buttons[i].dataset.start)<=t) n=i;
 if(n===active)return;
 panes[active].hidden=true;
 buttons[active].setAttribute("aria-pressed","false");
 panes[n].hidden=false;
 buttons[n].setAttribute("aria-pressed","true");
 active=n;
}
buttons.forEach((b,i)=>b.addEventListener("click",()=>{const t=Number(b.dataset.start); video.currentTime=t;sync(t)}));
["timeupdate","seeked","ended","loadedmetadata"].forEach(name=>video.addEventListener(name,()=>sync(video.currentTime)));
function togglePlay(){
 if(video.paused){if(video.ended) video.currentTime=0;video.play().catch(fallback)}else video.pause();
}
function fallback(){video.controls=true;document.querySelector(".controls").hidden=true}
toggle.addEventListener("click",togglePlay);
video.addEventListener("click",()=>{if(!video.controls)togglePlay()});
video.addEventListener("play",()=>{toggle.textContent="إيقاف"});
video.addEventListener("pause",()=>{toggle.textContent="تشغيل"});
progress.addEventListener("input",()=>{video.currentTime=Number(progress.value);sync(video.currentTime)});
video.controls=false;
document.querySelector(".controls").hidden=false;
</script></body></html>"""
used = dict.fromkeys(
    item["book_id"] for src in d["sources"].values() for item in src["evidence"]
)


def book_info(number):
    book = BOOKS[number]
    return "، ".join(
        (
            link(book["book_url"], book["title"]),
            link(book["author_url"], book["author"]),
            escape(book["edition"]),
        )
    )


values = dict(
    TITLE=escape(d["title"]),
    BOOKS="<br>".join(book_info(n) for n in used),
    MOVIE=base64.b64encode(movie).decode("ascii"),
    NAV="".join(button(i, r) for i, r in enumerate(rows)),
    PANES="".join(pane(i, r) for i, r in enumerate(rows)),
)
result = re.sub(r"@@([A-Z]+)@@", lambda m: values[m[1]], template)
(folder / "review.html").write_text(result, encoding="utf-8")
