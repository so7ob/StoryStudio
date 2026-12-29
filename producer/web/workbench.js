"use strict";
const defaults5 = {
  freedom: 5,
  method_code: 0,
  exploration_mode: "professional",
  rhythm_mode: "adaptive",
  hosting: "adaptive",
  conflict_policy: "quality",
  model_policy: "require",
  motion_level: 3,
  max_local_calls: 12,
  voice_note: "",
  protected: "",
  location_note: "",
};
function initWorkbench() {
  const k = opts.studio5;
  if (opts.reference_mode) defaults5.model_policy = "auto";
  const select = (name, text, options = k[name]) =>
    `<label>${text}<select name="${name}">${choices(options)}</select></label>`;
  $("workControls").innerHTML = `<summary>خيارات المخرج · النص والحرية والإيقاع</summary>
 <p>يراجع المخرج قصة واحدة. يتوقّف رسم القصة الدينية أو التاريخية حتى توثيقها.</p>
 <div class="grid">
 <label>نص القصة من ملف UTF-8<input type="file" accept=".txt" id="fullStory"></label>
 <label class="incheck"><input type="checkbox" name="verbatim">حفظ النص حرفيًا دون افتتاح إضافي</label>
 <label>عبارات محمية يفصل بينها |<input name="protected" maxlength="600"></label>
 ${select("freedom", "الحرية الإبداعية", k.levels)}
 ${select("exploration_mode", "عدد البدائل وطريقة الاختيار")}
 ${select("method_code", "منهج محدّد عند الحاجة", ["بحسب الموجز", ...k.recipes])}
 ${select("rhythm_mode", "توزيع الوقت")}${select("hosting", "ظهور الحكواتي")}${select("conflict_policy", "إذا لم يكف الوقت")}
 <label>المكان واستمراريته<input name="location_note" maxlength="150"></label><label>ملحوظة أداء الحكواتي<input name="voice_note" maxlength="180"></label>
 <label>مقدار الحركة من ٠ إلى ٧<input type="number" min="0" max="7" name="motion_level"></label>
 ${select("model_policy", "مصدر المعالجة")}
 <label>سقف طلبات Astra<input type="number" name="max_local_calls" min="1" max="49"></label></div>
 <p>تحتاج القصة القصيرة عادةً إلى ثمانية طلبات مع التحسين. خصّص سقفًا أعلى للقصص الطويلة. عند بلوغ السقف يتوقف العمل دون اعتماد مسودة ناقصة.</p>
 <label class="incheck"><input type="checkbox" name="learn_patterns">استخدم تكرار المناهج في خططي المشاركة لتقليل التشابه وساهم بإحصاءات هذه القصة.</label>
 <details class="group"><summary>المحميّات وصلاحيات المعالجة · ٢٤ عنصرًا</summary>
 <p>تبقى الوقائع محمية في كل الحالات. يتطلب تغيير قيمة محمية موافقة صريحة عند الحفظ. يطلب وضع الاستشارة مراجعة المالك على النسخة الحالية.</p>
 <div class="grid">${Object.entries(k.aspects)
   .map(([id, v]) => `<label>${txt(v)}<select id="auth-${id}">${choices(k.authority)}</select></label>`)
   .join("")}</div></details>
 <p class="small">عند المطابقة اترك علامات الوقف في أماكنها. تنتهي الجملة عند نقطة أو علامة سؤال أو تعجّب تليها مسافة. يُوحّد تباعد الكلمات.</p>`;
  $("fullStory").onchange = async () => {
    const f = $("fullStory").files[0];
    if (!f) return;
    try {
      if (f.size > 75000 || !f.name.toLowerCase().endsWith(".txt"))
        throw Error("اختر نصًا من ١٨ ألف حرف على الأكثر.");
      const v = new TextDecoder("utf-8", { fatal: true }).decode(await f.arrayBuffer());
      if (v.length > 18000 || !v.trim()) throw Error("تحقق من طول النص. الحد ١٨ ألف حرف.");
      if (field("idea").value && !confirm("استبدال الفكرة بالنص المختار؟")) return;
      field("idea").value = v;
      field("verbatim").checked = true;
      preview();
      alertText("");
    } catch (e) {
      alertText(e.message);
    }
  };
}
function loadControls5(b) {
  for (const [k, fallback] of Object.entries(defaults5)) field(k).value = b[k] ?? fallback;
  for (const k of ["verbatim", "learn_patterns"]) field(k).checked = !!b[k];
  for (const k of Object.keys(opts.studio5.aspects))
    $("auth-" + k).value = b.authority?.[k] ?? (opts.studio5.locked.includes(k) ? "lock" : "enrich");
}
function readControls5(b) {
  const k = opts.studio5;
  b.authority = Object.fromEntries(Object.keys(k.aspects).map((id) => [id, $("auth-" + id).value]));
  for (const name of ["verbatim", "learn_patterns"]) b[name] = field(name).checked;
  for (const id of Object.keys(defaults5)) if (typeof defaults5[id] === "number") b[id] = Number(b[id]);
  const old = editing?.brief;
  if (!old?.authority || editing.status === "WAITING_INPUT") return [];
  const value = (obj, id) => obj.presentation?.[id] ?? obj[id];
  const unlock = Object.keys(k.aspects).filter(
    (id) =>
      old.authority[id] === "lock" &&
      (k.fields[id] || [id]).some(
        (x) =>
          value(old, x) != null &&
          value(old, x) !== "" &&
          JSON.stringify(value(old, x)) !== JSON.stringify(value(b, x)),
      ),
  );
  if (old.protected !== b.protected) unlock.push("protected");
  if (
    unlock.length &&
    !confirm(
      "تؤثر هذه النسخة في عناصر محمية. هل تأذن بتغيير " +
        unlock.map((x) => k.aspects[x] || "العبارات المحمية").join("، ") +
        " لهذه النسخة؟",
    )
  )
    return null;
  return unlock;
}
function studio5Card(s, active) {
  const i = s.info,
    d = i.director,
    p = i.editorial_policy;
  if (![5,6,7].includes(d.revision)) return "";
  if (!d.boards.length)
    return p?.rules
      ? card(
          "حدود الرواية والتصوير",
          `<p>${txt(p.gate)}</p><details><summary>قبل اعتماد المنقول</summary><ul>${[...p.needed, ...p.rules].map((x) => `<li>${txt(x)}</li>`).join("")}</ul></details>`,
        )
      : "";
  const h = d.concepts,
    ref = d.bible.reference,
    a = d.arcs,
    m = i.patterns;
  const fmt = (v) => txt(Array.isArray(v) ? v.join(" ← ") : v);
  const duo = (label, v) => `<div><small>${txt(label)}</small><strong>${fmt(v)}</strong></div>`;
  const warn = (x) => `<p class="wCall">${txt(x)}</p>`;
  return `<section class="card workbench" id="workbench"><div class="wTitle"><div><small>مائدة الإخراج · النسخة ${num(s.version)}</small><h3>${txt(h.selected.name)}</h3></div><a href="#director">بطاقات الإخراج ↓</a></div>
 ${d.critique.map((x) => warn([x.severity, x.cause, x.action].join(" · "))).join("")}
 ${d.consult.length ? warn("يلزم رأيك في " + d.consult.join("، ")) : ""}
 ${(i.corrections || []).map((x) => warn("طلب تعديل سابق · " + x.note + " · " + x.state)).join("")}
 ${previewMarkup(active && s.brief.authority.duration !== "lock")}
 <details class="wMore"><summary>بدائل الإخراج · ${num(h.candidates.length)} أوليًا، ${num(h.developed.length)} مطوّرًا، ${num(h.finalists.length)} للمقارنة</summary>
 <p>${txt(h.scope)}. القرائن لترتيب المقترحات ولا تمنح درجة إتقان.</p><div class="choices5">
 ${h.finalists
   .map(
     (v) => `<article><b>${txt(v.name)}</b><p>${[v.start, v.hold, v.close].map(txt).join(" ")}</p>
 ${v.advantage ? `<p>الميزة · ${txt(v.advantage)}</p><p>المخاطرة · ${txt(v.risk)}</p>` : ""}
 <details><summary>القرائن المستخدمة</summary>${txt(v.support.join(" · "))}</details>
 ${h.selected.code === v.code ? "<strong>المعالجة الحالية</strong>" : active && s.brief.authority.approach !== "lock" ? `<button type="button" data-method="${v.code}">جرّب في نسخة جديدة</button>` : ""}</article>`,
   )
   .join("")}</div></details>
 <details class="wMore"><summary>مسار الأحداث وتحول الشعور</summary><p>${txt(a.limits)}</p><div class="wGrid">${a.events.map((x) => duo(x.shown.join(" · "), x.text)).join("")}</div>
 <ol>${a.experience.map((x) => `<li>${txt([x.board, x.emotion, x.body, x.viewer].join(" · "))}</li>`).join("")}</ol></details>
 <details class="wMore"><summary>الحكواتي والمقارنة مع المرجع</summary>
 <p>في لوحات القصة المرجعية الإحدى والسبعين ظهر الحكواتي ٣٥ مرة يمينًا، و٣٥ يسارًا ومرة في الوسط. وسيط الزمن التقديري ٤٫٥١ ث. ${txt(ref.purpose)}</p>
 <div class="wGrid">${duo("يمين", num(ref.right)) + duo("يسار", num(ref.left)) + duo("وسط", num(ref.middle)) + duo("وسيط اللوحة", num(ref.median) + " ث")}</div>
 <p>${Object.entries(ref.distribution)
   .map(([k, v]) => txt(k) + " " + num(v))
   .join(" · ")}</p>
 <div class="wGrid">${Object.values(d.bible.identity)
   .map((v) => duo("من بطاقة الهوية", v))
   .join("")}</div></details>
 <details class="wMore"><summary>محضر التنفيذ والمقارنة والذاكرة</summary>
 <p>${i.inference.length ? num(i.inference.length) + " من سقف " + num(s.brief.max_local_calls) + " طلبات Astra" : "لم تصِل قراءة من Astra بعد."}</p>
 ${i.inference.map((x) => `<p>${txt(x.name + " · " + x.task + " · " + (x.accepted ? "قُبل" : "رُفض") + " · " + x.start + " ← " + x.finish)}</p>`).join("")}
 ${d.comparison ? `<h4>الاختلاف عن القواعد وحدها</h4><div class="wGrid">${d.comparison.rows.map((x) => duo("القواعد", x.rules) + duo("المقترح", x.selected)).join("")}</div><p>تغيّر حجم الكادر في ${num(d.comparison.size_changes.length)} لوحة.</p>` : ""}
 ${m ? `<p>شاركت ${num(m.total)} خطة سابقة. اكتملت ${num(m.periods.length)} مجموعات من عشر خطط.</p>${active ? '<button type="button" id="forgetPatterns">استبعد السجل والقصة الحالية من الإحصاءات اللاحقة</button>' : ""}` : "<p>المشاركة في إحصاءات المعالجات متوقفة.</p>"}
 ${i.receipts.map((x) => `<p>${txt(x.output)} · <code>${txt(x.digest)}</code></p>`).join("")}</details></section>`;
}
function wire5(s) {
  stopPreview();
  if (!$("workbench")) return;
  for (const el of document.querySelectorAll("[data-method]"))
    el.onclick = () => command("choose_method", { method_code: Number(el.dataset.method) });
  if ($("forgetPatterns"))
    $("forgetPatterns").onclick = () => {
      if (confirm("إيقاف استخدام إحصاءات الخطط السابقة والقصة الحالية؟ ستظل الخطط نفسها في الأرشيف."))
        command("forget_patterns");
    };
  mountPreview(s);
}
