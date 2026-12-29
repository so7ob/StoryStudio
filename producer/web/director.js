"use strict";
function showRegister() {
  show("progress");
  const { register, conditions } = opts.director;
  $("progress").innerHTML = `
 <div class="banner"><div class="eyebrow">A01　/　المخرج الإبداعي التنفيذي</div>
 <h1>قرارات الوكيل الأول</h1><p>١٦ قرارًا تأسيسيًا و١٦ قرارًا إضافيًا. الاعتماد المشترك معلّق.</p></div>
 <section class="card">
 <div class="drow"><h2>دليل التنفيذ</h2><b id="registerCount"></b></div>
 <p>ابحث عن قرار لعرض ما يفعله البرنامج والباقي للاختبار. ربط القرار بملف اختبار لا يعني نجاح جميع متطلباته.</p>
 <div class="dfilter"><input id="searchDecisions" type="search" placeholder="اسم القرار أو رقمه أو وظيفته" aria-label="ابحث في القرارات"><select id="scopeDecisions" aria-label="مجموعة القرارات"><option value="">الكل</option><option value="D">التأسيسية</option><option value="A01-R">الإضافية</option></select></div>
 <div id="hits"></div>
 </section>
 <section class="card"><h2>شروط اعتماد الوكيل</h2><p>تحتاج كل نتيجة إلى دليل مستقل. لا تُجيز موافقة خطة واحدة الانتقال للوكيل الثاني.</p><ol>${Object.values(
   conditions,
 )
   .map((x) => `<li>${txt(x)}</li>`)
   .join("")}</ol>
 </section>`;
  function fill() {
    const query = $("searchDecisions").value.trim().toLowerCase();
    const rows = register.filter(
      (r) =>
        r.id.startsWith($("scopeDecisions").value) &&
        [r.id, r.title, r.target, r.implemented, r.gap, r.module].join(" ").toLowerCase().includes(query),
    );
    $("registerCount").textContent = num(rows.length) + " من " + num(register.length);
    $("hits").innerHTML =
      rows
        .map(
          (
            row,
          ) => `<details class="decision"><summary><bdi>${txt(row.id)}</bdi> ${txt(row.title)}</summary><p>${txt(row.target)}</p>
   <b>في النسخة الحالية</b><p>${txt(row.implemented)}</p><b>يتبقّى</b><p>${txt(row.gap)}</p>
   <small><bdi>${txt(row.module)}</bdi> · <bdi>${txt(row.suite)}</bdi></small>
  </details>`,
        )
        .join("") || "<p>جرّب عبارة أقصر أو أزل مرشّح المجموعة.</p>";
  }
  $("searchDecisions").oninput = fill;
  $("scopeDecisions").onchange = fill;
  fill();
}
const dtime = (ms) => num(Math.round(ms / 10) / 100);
function directorCard(s, active) {
  const d = s.info.director;
  if (!d) return "";
  const r = s.info.reading,
    cfg = opts.director,
    choices = d.exploration;
  const status = {
    REVIEW: "للمراجعة",
    NEEDS_FIX: "تحتاج تصحيحًا",
    WAITING_EVIDENCE: "بانتظار الدليل",
    NEEDS_MATERIAL: "بحاجة إلى مادة إضافية",
  };
  const summary = `<div class="drow"><b>${txt(status[d.status])}</b><small>${num(d.boards.length)} / ${num(d.expected)} لوحة</small></div>
 <p>${txt(d.reason)}</p><details class="group daxes"><summary>كيف فُهمت القصة في ١٨ بُعدًا؟</summary>
 <dl class="dfacts">${d.axes.map((a) => `<div><dt>${txt(a.axis)} · ${txt(a.basis)}</dt><dd>${txt(a.value)}</dd></div>`).join("")}</dl></details>`;
  let body = summary;
  if (choices) {
    body += `<details class="group dangles"><summary>قارن خمس زوايا إخراجية</summary><p>${txt(choices.basis)}</p>
  <small>٢٠ تركيبًا أوليًا · ١٠ اختيارات مفصّلة · ٥ زوايا للمقارنة</small>
  ${choices.choices
    .map(
      (x) => `<article class="doption"><b>${txt(x.name)} · ${txt(x.label)}</b>
  <p>${txt(x.start)}</p><p>${txt(x.hold)}</p><p>${txt(x.close)}</p>
  <small>${txt(x.tradeoff)}</small>
  ${x.selection ? '<b class="dtag">الزاوية الحالية</b>' : active ? `<button type="button" data-approach="${txt(x.key)}">إعداد نسخة بهذا الاختيار</button>` : ""}</article>`,
    )
    .join("")}</details>`;
  }
  const model = d.model_pass;
  if (d.boards.length) {
    if (s.info.creative) body += auditTrail6(s);
    body += `<div class="dintro"><b>${txt(r.feeling.join(" ثم "))}</b><small>${txt(r.feeling_origin)} · ${txt(choices?.chosen.name ?? d.concepts.selected.name)}</small>
  ${ s.info.astra ? `<p>كتب Astra 6.3 Max توجيهات الأفعال والأداء لكل لوحة. ${s.info.creative ? "اختار التوقيت أيضًا، وتجمع الشيفرة مدد اللحظات وتفحص التطابق." : "هذه خطة بالإصدار السابق."}</p>
  <div class="group"><b>كيف قرأها Astra؟</b><p>${txt(r.why)}</p><b>رابط الصورة</b><p>${txt(s.info.astra.motif)}</p><b>نقطة للمراجعة</b><p>${txt(s.info.astra.caution)}</p></div>` : '<p>خطة سابقة أو برمجية. راجع سجلها لمعرفة طريقة إعدادها.</p>'}
  <small>المقاطع المرقّمة من موجزك. سؤال الافتتاح مقترح. الأوقات للقراءة وليست قياس تسجيل.</small>
  ${model ? `<details><summary>سجل اختيار الكادرات</summary><div dir="ltr">${txt(model.started)} — ${txt(model.finished)}<br>${txt(JSON.stringify(model.choices))}<br>${txt(JSON.stringify(model.usage))}</div></details>` : ""}
  </div>
  <div class="drow"><h3>من النص إلى اللوحة</h3><bdi>A01　/　${num(s.version)}</bdi></div>
  <div class="dreel" role="group" aria-label="التنقل بين اللوحات">
  ${d.boards.map((c) => `<button type="button" data-goto="${c.id}">${num(c.order)}<small>${txt(c.role)}</small></button>`).join("")}</div>
  <div class="dstrip">
  ${d.boards
    .map(
      (c) => `<article class="dboard" id="row${c.id}">
   <div class="drow"><strong><bdi>${txt(c.id)}</bdi>　${txt(c.role)}</strong><small>من ${dtime(c.clock[0])} إلى ${dtime(c.clock[1])} ث</small></div>
   <p class="dspeech">${c.text ? txt(c.text) : "وقفة بصرية دون نطق"}</p>
   <div class="dsource">${c.refs.length ? c.refs.map((k) => `<span>المقطع ${num(k)} · ${txt(c.text === r.parts[k - 1].text ? "النص من الموجز" : r.parts[k - 1].text)}</span>`).join("") : "توجيه إخراجي"}</div>
   <p class="dvisual">${txt(c.action.startsWith(c.text + " — ") && c.text ? c.action.slice(c.text.length + 3) : c.action)}</p>
   <small>${[c.size, c.state, c.body, c.gaze].map(txt).join(" · ")}</small>
   ${s.info.creative ? momentList6(c, d.moments[c.id]) : ""}
   <details class="group dticket"><summary>البطاقة الإخراجية · ٤٠ حقلًا</summary>
    <dl class="dfacts">${Object.entries(cfg.fields)
      .map(
        ([key, label]) =>
          `<div><dt>${txt(label)}</dt><dd>${txt(Array.isArray(c[key]) ? c[key].join("، ") || "—" : c[key] || "—")}</dd></div>`,
      )
      .join("")}</dl></details>
   ${
     active
       ? `<details class="group dmodify"><summary>تصحيح الفعل المرئي</summary>
    <form class="dsave" data-id="${c.id}"><label>ما الذي ينبغي أن نراه؟<textarea name="description" required rows="3" minlength="2" maxlength="600">${txt(c.action)}</textarea></label>
    <label>ما سبب التصحيح؟<input name="reason" required minlength="2" maxlength="250"></label><button type="submit" class="main">حفظ التصحيح لمراجعته</button></form></details>`
       : ""
   }
  </article>`,
    )
    .join("")}
  </div>
  ${
    Object.keys(d.issues.ambiguity || {}).length
      ? `<div class="inset">راجع إن كان التعبير الإخراجي يكشف تفصيلًا من الحلّ مبكرًا. ${Object.entries(
          d.issues.ambiguity,
        )
          .map(([key, words]) => txt(key) + " · " + txt(words.join("، ")))
          .join(" / ")}</div>`
      : ""
  }
  <details class="group dcheck"><summary>فحوص اللوحات · ${num(d.checks.filter((c) => c.ok).length)} من ${num(d.checks.length)}</summary>
   <p>تقيس الفحوص التغطية والتوقيت واتساق البيانات. راجع الصلة بين النص والصورة واحتمال الإيحاء المبكر.</p>
   ${d.checks.map((c) => `<p><b>${c.ok ? "اجتاز" : "معلّق"}</b>　${txt(c.title)} <bdi>${txt(d.issues[c.key]?.join(" · "))}</bdi></p>`).join("")}</details>`;
  }
  if (d.edits.length)
    body += `<details class="group"><summary>تصحيحات الفعل المرئي</summary>${d.edits.map((e) => `<p>${txt(e.id)} · ${txt(e.why)}</p><s>${txt(e.previous)}</s><p>${txt(e.new)}</p>`).join("")}</details>`;
  body += reviewPanel(s, active);
  return card("المعالجة المشهدية", `<div id="director">${body}</div>`);
}
function reviewPanel(s, active) {
  const d = s.info.director,
    cfg = opts.director;
  let out = `<div id="feedback"><h3>مراجعتك لهذه النسخة</h3><small>تُحفظ الملاحظة هنا. يظل اعتماد الوكيل منفصلًا عن الخطة ودرجاتها.</small>`;
  const names = { amend: "يحتاج تصحيحًا", comment: "تعليق", ready: "مرشّحة لمراجعة مستقلة" };
  for (const item of s.reviews || []) {
    out += `<article class="doption"><b>${txt(names[item.decision])}</b><p>${txt(item.note)}</p>
 <small>${txt(item.boards.join(" · "))}　${item.weighted == null ? "دون تقييم" : num(item.weighted) + " / ١٠٠"}</small>
 ${item.blockers.map((k) => `<p>${txt(cfg.blockers[k - 1])}</p>`).join("")}
 ${
   item.scores
     ? `<details><summary>توزيع التقييم</summary>${Object.entries(item.scores)
         .map(([name, v]) => `<p>${txt(name)} · ${num(v)}</p>`)
         .join("")}</details>`
     : ""
 }
 </article>`;
  }
  if (active)
    out += `<details class="group" id="reviewForm"><summary>سجّل مراجعة أو اطلب تعديلًا</summary>
 <form id="recordReview">
 <label>ملاحظتك<textarea required minlength="3" maxlength="800" name="note" rows="3"></textarea></label>
 ${d.boards.length ? `<fieldset class="dlist"><legend>اللوحات التي راجعتها</legend>${d.boards.map((c) => `<label><input type="checkbox" name="seen" value="${c.id}"> ${txt(c.id)}</label>`).join("")}</fieldset>` : ""}
 <details class="group"><summary>موانع الاعتماد العشرون</summary><div class="dlist">${cfg.blockers.map((a, j) => `<label><input name="flag" type="checkbox" value="${j + 1}">${txt(a)}</label>`).join("")}</div></details>
 ${
   d.boards.length
     ? `<details class="group" id="rubric"><summary>قيّم المحاور الخمسة عشر من مئة · اختياري</summary>
 <small>أدخل كل محور من ٠ إلى ١٠٠. الرقم بين قوسين وزنه.</small>
 <div class="dfacts">${Object.entries(cfg.weights)
   .map(
     ([name, w]) =>
       `<label>${txt(name)} (${num(w)})<input type="number" min="0" max="100" step="1" name="grade"></label>`,
   )
   .join("")}</div><output id="totalGrade">لا توجد درجة بعد</output></details>`
     : ""
 }
 <label>نتيجة المراجعة<select name="decision"><option value="comment">تعليق</option><option value="amend">يتطلب تعديلًا</option>${d.status === "REVIEW" ? '<option value="ready">ترشيح لمراجعة مستقلة</option>' : ""}</select></label>
 <button type="submit" class="main">حفظ المراجعة</button></form></details>`;
  return out + "</div>";
}
function readGrades(formData) {
  const grades = formData.getAll("grade");
  if (!grades.length || !grades.some(Boolean)) return null;
  if (!grades.every(Boolean)) return false;
  return Object.fromEntries(Object.keys(opts.director.weights).map((k, j) => [k, Number(grades[j])]));
}
function focusRow(id) {
  const dest = $(id);
  if (dest) {
    dest.scrollIntoView({ block: "start" });
    if (dest.classList.contains("dboard")) {
      dest.setAttribute("tabindex", "-1");
      dest.focus({ preventScroll: true });
    }
  }
}
document.addEventListener("click", async (ev) => {
  const el = ev.target.closest("#director button");
  if (!el) return;
  if (el.dataset.goto) focusRow("row" + el.dataset.goto);
  if (el.dataset.approach && (await command("approach", { approach: el.dataset.approach })))
    focusRow("director");
});
document.addEventListener("input", (ev) => {
  if (!ev.target.matches('#recordReview [name="grade"]')) return;
  const grades = readGrades(new FormData($("recordReview")));
  $("totalGrade").textContent = grades
    ? "النتيجة الموزونة " +
      num(Object.entries(grades).reduce((a, [k, x]) => a + x * opts.director.weights[k], 0) / 100)
    : "لم يكتمل التقييم";
});
document.addEventListener("submit", async (ev) => {
  if (!ev.target.matches("#recordReview,.dsave")) return;
  ev.preventDefault();
  const f = new FormData(ev.target);
  if (ev.target.id === "recordReview") {
    const scores = readGrades(f);
    if (scores === false) return alertText("أكمل محاور التقييم أو اتركها جميعًا فارغة.");
    if (
      await command("review", {
        decision: f.get("decision"),
        note: f.get("note"),
        boards: f.getAll("seen"),
        blockers: f.getAll("flag").map(Number),
        scores,
      })
    )
      focusRow("feedback");
  } else {
    const board = ev.target.dataset.id;
    if (await command("board_edit", { board, action_text: f.get("description"), why: f.get("reason") }))
      focusRow("row" + board);
  }
});

function momentList6(c,moments) {
  const time=v=>(v/1000).toFixed(3);
  const sizes={insert:"تفصيل",context:"سياق",face:"وجه",action:"فعل"};
  let display="";
  return '<div class="v6panel"><b>تتابع النطق والصورة</b>'+moments.map(m=>{
    if(m.caption==="replace") display=m.text;
    if(m.caption==="append") display+=" "+m.text;
    if(m.caption==="clear") display="";
    return `<div class="m6"><bdi>${time(m.from)} – ${time(m.to)}</bdi>
      <strong>${txt(m.text||"بلا نطق")}</strong><span>${txt(m.visual)}</span></div>
      ${m.caption?`<p class="marks7">${m.transition==="cut"?"قطع":"استمرار"} · ${sizes[m.size]} · حركة عند ${time(m.from+m.motion_at)} ث
      ${m.fx_at<0?"":" · مؤثر عند "+time(m.from+m.fx_at)+" ث"}
      <br>${txt({append:"تراكم",hold:"تثبيت",clear:"مسح",replace:"استبدال"}[m.caption])}
      ${display?" «"+txt(display)+"»":""}${m.bold?" · تثقيل «"+txt(m.bold)+"»":""}
      ${m.break_before?" · سطر ثانٍ من «"+txt(m.break_before)+"»":""}</p>`:""}`;
  }).join("")+`<p>الصوت · ${txt(c.effect)}　 |　 التزامن · ${txt(c.sync)}</p></div>`;
}

function compare7(result) {
  if (!result.juries) return "";
  const name=v=>txt(result.read.ideas.find(a=>a.code===v)?.name);
  const votes=result.juries.map((v,j)=>`<section><h4>الاقتراع ${num(j+1)} · ${name(v.selected)}</h4>
    <p>${txt(v.reason)}</p><p>المخاطرة · ${txt(v.risk)}</p>
    ${v.finalists.map(item=>`<details><summary>${name(item.code)}</summary>
      <bdi>${item.ratings.join(" / ")}</bdi><p>${txt(item.advantage)} · ${txt(item.risk)}</p></details>`).join("")}</section>`).join("");
  const ab=result.snapshots.map((v,j)=>{
    const m=result.rounds[j].metrics;
    return `<section><h4>النسخة ${num(j+1)} · ${name(v.choice.selected)}</h4>
      <p>${num(v.shots.length)} لوحات · ${num(m.drawings)} تكوينات · ${dtime(m.ms)} ث · ${num(m.wpm)} كلمة بالدقيقة</p>
      <p>توقّف النطق ${num(m.pause_pct)}% · أطول وقفة ${dtime(m.longest_pause)} ث</p>
      ${v.shots.map((x,k)=>`<details><summary>${num(k+1)} · ${txt(x.role)} · ${dtime(x.moments.reduce((a,b)=>a+b.ms,0))} ث</summary>
      <p>${txt(x.visual)}</p><p>بلا كلام · ${txt(x.silent_read)}</p><p>موقع الحكواتي · ${txt(x.placement)}</p>
      <p>${txt(x.gesture)}</p><p>${x.moments.map(b=>txt(b.words||"⟡")).join(" / ")}</p></details>`).join("")}</section>`;
  }).join("");
  return `<details class="wMore"><summary>مقارنتان بترتيب معكوس وترجيح المخرج</summary>
    <div class="duo7">${votes}</div><p>${txt(result.choice.reason)}</p></details>
    <details class="wMore" open><summary>تغيّر التتابع والإيقاع عبر النسخ</summary><div class="duo7">${ab}</div></details>`;
}

function auditTrail6(s) {
  const {choice, rounds, read}=s.info.creative.result;
  const scenes=rounds.map(r=>`<details class="wMore"><summary>المراجعة ${num(r.pass_number)} ·
    ${r.strategy==="rebuild" ? "إعادة بناء التتابع" : r.changes.length ? "تحسين " + num(r.changes.length) + " من اللوحات" : "انتهى النقد وبقي قرار المالك"}</summary>
    ${r.findings.map(z=>`<p>${txt(z.explanation)}</p>${z.strategy?`<p>دون صوت أو نص · ${txt(z.silent_test)}</p>
      <p>الإيقاع · ${txt(z.rhythm_test)}</p><p>التموضع · ${txt(z.blocking_test)}</p><p>البديل · ${txt(z.alternative)}</p>`:""}${z.reviews.map(v=>
      `<p><b>لوحة ${num(v.index)} · ${txt({keep:"احتفاظ",improve:"تحسين",fix:"تصحيح"}[v.decision])}</b>
      «${txt(v.evidence)}»　${txt(v.note)}</p>`).join("")}`).join("")}
    ${r.issues.map(x=>`<p>فحص اللوحة ${num(x.index)} · ${txt(x.problem)}</p>`).join("")}
    ${r.changes.map(x=>`<p>ما تغيّر في ${num(x.index)} · ${txt(x.reason)}</p>`).join("")}
    </details>`).join("");
  return `<div class="v6panel"><h3>من الفكرة إلى المراجعة</h3>
    ${s.info.director.status==="NEEDS_FIX"?'<p class="wCall">تغيّرت الخطة بعد النقد. السجل السابق محفوظ. أعد التخطيط لمراجعة التصحيح.</p>':""}
    <p>${txt(choice.originality)}</p><p>الخاتمة · ${txt(choice.closing)}</p>
    <details class="wMore"><summary>مسار الأفكار · ${num(read.ideas.length)} فكرة</summary>
    ${read.ideas.map(x=>`<p><b>${txt(x.name)}</b>　${txt(x.idea)}</p>`).join("")}
    ${read.developed.map(x=>`<p><b>${txt(read.ideas.find(v=>v.code===x.code).name)}</b>　${[x.opening,x.middle,x.ending].map(txt).join(" ← ")}</p>`).join("")}</details>
    ${compare7(s.info.creative.result)}${scenes}</div>`;
}

function progress6(s) {
  const content = s.info.inference.filter(x=>x.reply && x.accepted).map(row=>{
    const r=row.reply;
    const lines = row.phase==="discover" ? [r.understanding] :
      ["compare","rebuild","jury","counter"].includes(row.phase) ? [r.reason] :
      row.phase==="direct" ? r.boards.map(x=>x.visual) :
      row.phase==="critic" ? [r.explanation,...r.reviews.filter(x=>x.decision!=="keep").map(x=>x.note)] :
      r.changes.map(x=>x.reason);
    return `<div class="v6panel"><b>${txt(row.task)}</b>${lines.map(x=>`<p>${txt(x)}</p>`).join("")}</div>`;
  });
  return card("نتائج المراحل المستلمة · مسودة", content.reverse().join(""));
}
