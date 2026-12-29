"use strict";
// New planning fields are optional. Old exports contain only the original brief.
let measurement = {};
const fieldLabels = {
  opening: "الافتتاح",
  ending: "النهاية",
  suspense: "التشويق",
  art: "الرسم",
  composition: "التكوين",
  motion: "الحركة",
  host: "ظهور الحكواتي",
  voice: "الأداء",
  effects: "المؤثرات",
  bubble: "الفقاعة",
  shape: "شكل الكتابة",
  cut: "المونتاج",
  frame: "أبعاد الصورة",
};
const extendedNumbers = [
  "audio_seconds",
  "time_min",
  "time_max",
  "panel_min",
  "panel_max",
  "tolerance",
  "target_score",
  "retries",
];
const extendedFields = [
  "series",
  "lead",
  "motif",
  "turn",
  "feel_from",
  "feel_to",
  "approach",
  "perspective",
  "fiction_reader",
  "reference_link",
  "idea",
  "framing",
  "evidence_type",
  "density",
  "quality_level",
  "terms_keep",
  "terms_avoid",
  ...extendedNumbers,
];
const selectField = (id, label, items) =>
  "<label>" + label + '<select id="' + id + '" name="' + id + '">' + choices(items) + "</select></label>";
const numberField = (id, label, max, value = "") =>
  "<label>" +
  label +
  '<input type="number" id="' +
  id +
  '" name="' +
  id +
  '" min="0" max="' +
  max +
  '" value="' +
  value +
  '"></label>';
function addSections() {
  const qualityLevels = {
    excellent: "ممتاز · ٩٥",
    professional: "احترافي · ٩٠",
    standard: "قياسي · ٨٥",
    draft: "مسودة · ٧٥",
    explore: "استكشافي · ٦٥",
    custom: "مستوى مخصص",
  };
  $("format").innerHTML =
    '<details class="group" id="material"><summary>الفكرة والمسودة والمراجع</summary>' +
    '<div class="grid">' +
    selectField("evidence_type", "طبيعة المادة", {
      unknown: "حسب الطلب",
      original: "خيالية أصلية",
      documented: "وقائع تتطلب توثيقًا",
      religious: "دينية أو مختلطة",
    }) +
    '<label>اسم السلسلة<input name="series" maxlength="100"></label><label>رابط فني مرجعي<input type="url" dir="ltr" name="reference_link" maxlength="600" placeholder="https://"></label></div>' +
    '<div class="examples" id="ideas"></div>' +
    '<label>نص مسودتك لحساب الكلمات<textarea name="draft" rows="2" maxlength="40000" placeholder="ألصق مسودتك هنا أو اختر ملفًا"></textarea></label>' +
    '<div class="grid"><label>مسودة شخصية<input id="draftFile" type="file" accept=".txt,.docx,.pdf"></label><label>تسجيل صوتي<input type="file" id="audioFile" accept="audio/*"></label>' +
    numberField("audio_seconds", "زمن الصوت بالثواني", 86400) +
    "</div><small>تُقاس مسودتك دون حفظ نص الملف، ويُقاس الصوت في المتصفح. رابط الأسلوب لا يُفتح ولا يُستعمل للتوثيق الديني. لا ترفع كتبًا.</small>" +
    '<div class="actions"><span id="measured"></span><button type="button" id="eraseMeasure">إزالة قياس المسودة</button></div></details>' +
    '<details class="group" id="limits"><summary>ضبط المدة واللوحات</summary><div class="grid">' +
    selectField("duration_mode", "تحديد المدة", opts.timing) +
    numberField("tolerance", "هامش الهدف ٪", 50, 10) +
    numberField("time_min", "المدة الدنيا بالثواني", 86400) +
    numberField("time_max", "المدة العليا بالثواني", 86400) +
    selectField("panel_mode", "التحكم باللوحات", opts.counts) +
    selectField("density", "كثافة اللوحات", opts.rates) +
    numberField("panel_min", "أقل عدد", 20000) +
    numberField("panel_max", "أقصى عدد", 20000) +
    '</div><p id="hint"></p></details>' +
    '<details class="group" id="look"><summary>الأسلوب والصوت والفقاعات</summary><div class="grid">' +
    selectField("framing", "اختيار المعالجة البصرية", {
      rules: "المعالجة الكاملة عبر Astra",

    }) +
    Object.entries(opts.presentation)
      .map(([key, values]) =>
        selectField(key, fieldLabels[key], Object.fromEntries(values.map((x) => [x, x]))),
      )
      .join("") +
    '<label>تعبيرات مفضلة<input name="terms_keep" maxlength="250"></label><label>تعبيرات مستبعدة<input name="terms_avoid" maxlength="250"></label></div></details>' +
    '<details class="group" id="delivery"><summary>الجودة والمخرجات المطلوبة</summary><div class="grid">' +
    selectField("quality_level", "هدف المراجعة", qualityLevels) +
    numberField("target_score", "الدرجة المخصصة", 100, 95) +
    numberField("retries", "أقصى جولات التحسين", 5, 5) +
    '</div><p>لا إنفاق خارجي. هذه طلبات للمراحل التالية.</p><div class="checkgrid">' +
    opts.outputs
      .map((v, i) => '<label><input type="checkbox" name="deliver" value="' + i + '">' + txt(v) + "</label>")
      .join("") +
    "</div></details>";
  $("more").insertAdjacentHTML(
    "beforeend",
    '<p>جمهور إضافي</p><div class="checkgrid">' +
      Object.entries(opts.audiences)
        .map(([k, v]) => '<label><input type="checkbox" name="also" value="' + k + '">' + txt(v) + "</label>")
        .join("") +
      "</div>",
  );
  $("duration").insertAdjacentHTML("beforeend", '<option value="advanced">من إعدادات المدة</option>');
  $("draftFile").onchange = measureFile;
  field("draft").oninput = () => {
    if (field("draft").value && measurement.words) {
      measurement = {};
      $("draftFile").value = "";
      showMeasure();
    }
  };
  $("audioFile").onchange = measureAudio;
  $("eraseMeasure").onclick = () => {
    measurement = {};
    $("draftFile").value = "";
    field("draft").value = "";
    showMeasure();
  };
  $("import").onchange = loadBrief;
  $("category").onchange = ideas;
  $("duration").onchange = () => {
    $("duration_mode").value =
      $("duration").value === "0"
        ? "auto"
        : $("duration").value === "advanced"
          ? "range"
          : $("duration_mode").value === "exact"
            ? "exact"
            : "target";
    if ($("duration").value === "advanced") $("limits").open = true;
    syncFields();
  };
  $("duration_mode").onchange = () => {
    const kind = $("duration_mode").value;
    if (["exact", "target"].includes(kind)) {
      if (["0", "advanced"].includes($("duration").value)) $("duration").value = "custom";
    } else $("duration").value = kind === "auto" ? "0" : "advanced";
    if (["text", "audio"].includes(kind)) $("material").open = true;
    preview();
  };
  field("panels").oninput = () => {
    $("panel_mode").value = field("panels").value ? "fixed" : "auto";
    syncFields();
  };
  $("panel_mode").onchange = () => {
    if ($("panel_mode").value === "fixed") {
      $("more").open = true;
      field("panels").focus();
    } else field("panels").value = "";
    syncFields();
  };
  form.addEventListener(
    "invalid",
    (ev) => {
      const d = ev.target.closest("details");
      if (d) d.open = true;
    },
    true,
  );
}
function ideas() {
  const cat = field("category").value || "fiction";
  if (!opts.ideas[cat]) {
    $("ideas").replaceChildren();
    return;
  }
  $("ideas").innerHTML =
    "<small>اختر فكرة واحدة</small>" +
    opts.ideas[cat].map((t, i) => '<button type="button" value="' + i + '">' + txt(t) + "</button>").join("");
  $("ideas").onclick = (ev) => {
    if (ev.target.tagName === "BUTTON") example(opts.ideas[cat][ev.target.value], cat);
  };
}
function syncFields() {
  const dm = $("duration_mode").value,
    pm = $("panel_mode").value;
  for (const [key, showIt] of Object.entries({
    tolerance: dm === "target",
    time_min: dm === "range",
    time_max: dm === "range",
    panel_min: pm === "range",
    panel_max: pm === "range",
    density: pm === "density",
    target_score: $("quality_level").value === "custom",
  })) {
    const input = field(key);
    input.parentElement.hidden = !showIt;
    input.disabled = !showIt;
  }
  $("hint").textContent =
    dm === "reference"
      ? "المرجع ٥ دقائق و٢٤ ثانية. اضبط عدد اللوحات على ٧٥ يدويًا إذا أردت العدد نفسه."
      : dm === "exact" || dm === "target"
        ? "اختر عدد الثواني من خانة مدة السرد أعلى الطلب."
        : dm === "auto"
          ? "سيوضّح المدير افتراضات التقدير قبل الموافقة."
          : "سيتحقق المدير من توفير قياس صالح.";
}
function restoreExtras(b) {
  for (const k of extendedFields)
    if (b[k] !== undefined)
      field(k).value = b[k] || (k === "retries" || k === "tolerance" || k === "target_score" ? 0 : "");
  $("duration_mode").value = b.duration_mode || (b.seconds ? "target" : "auto");
  if (!["target", "exact", "auto"].includes($("duration_mode").value)) $("duration").value = "advanced";
  $("panel_mode").value = b.panel_mode || (b.panels ? "fixed" : "auto");
  for (const k of Object.keys(opts.presentation)) if (b.presentation?.[k]) field(k).value = b.presentation[k];
  for (const el of form.querySelectorAll('[name="deliver"]'))
    el.checked = (b.outputs || opts.default_outputs).includes(opts.outputs[el.value]);
  for (const el of form.querySelectorAll('[name="also"]'))
    el.checked = (b.audiences || []).includes(el.value);
  measurement = b.measurement || {};
  showMeasure();
  ideas();
  syncFields();
}
function showMeasure() {
  $("measured").textContent = measurement.words ? num(measurement.words) + " كلمة في المسودة" : "";
  $("eraseMeasure").hidden = !measurement.words;
}
async function measureFile() {
  const f = $("draftFile").files[0];
  if (!f) return;
  measurement = {};
  showMeasure();
  $("start").disabled = true;
  try {
    const ext = f.name.split(".").at(-1).toLowerCase();
    if (!["txt", "docx", "pdf"].includes(ext) || f.size > 2000000)
      throw Error("اختر TXT أو DOCX أو PDF حتى ٢ ميغابايت.");
    const r = await fetch("/api/measure/" + ext, {
      method: "POST",
      headers: {
        "X-Studio": document.querySelector('meta[name="token"]').content,
        "Content-Type": "application/octet-stream",
      },
      body: f,
    });
    const m = await r.json();
    if (!r.ok) throw Error(m.error);
    measurement = m;
    field("draft").value = "";
    showMeasure();
    alertText("");
  } catch (err) {
    alertText(err.message);
    $("draftFile").value = "";
  } finally {
    $("start").disabled = false;
  }
}
function measureAudio() {
  const f = $("audioFile").files[0];
  $("audio_seconds").value = "";
  if (!f) return;
  const audio = new Audio(),
    address = URL.createObjectURL(f);
  audio.onloadedmetadata = () => {
    if ($("audioFile").files[0] !== f) {
      URL.revokeObjectURL(address);
      return;
    }
    if (Number.isFinite(audio.duration)) $("audio_seconds").value = Math.max(1, Math.round(audio.duration));
    else alertText("أدخل زمن التسجيل بالثواني.");
    URL.revokeObjectURL(address);
  };
  audio.onerror = () => {
    URL.revokeObjectURL(address);
    alertText("تعذّر قياس الملف. أدخل المدة يدويًا.");
  };
  audio.src = address;
}
function gather(b) {
  for (const key of extendedNumbers) if (key in b) b[key] = Number(b[key]);
  b.outputs = [...form.querySelectorAll('[name="deliver"]:checked')].map((el) => opts.outputs[el.value]);
  b.audiences = [...form.querySelectorAll('[name="also"]:checked')].map((el) => el.value);
  b.measurement = measurement;
  b.presentation = Object.fromEntries(Object.keys(opts.presentation).map((k) => [k, field(k).value]));
  if (b.duration === "advanced") b.seconds = 0;
  if (b.duration === "custom" && b.duration_mode === "auto") b.duration_mode = "target";
}
async function loadBrief() {
  try {
    const file = $("import").files[0];
    if (!file) return;
    if (file.size > 16000000) throw Error("حجم الملف أكبر من الحد المسموح.");
    const { brief } = JSON.parse(await file.text());
    if (!brief || typeof brief.topic !== "string" || !Array.isArray(brief.categories))
      throw Error("اختر ملف خطة A01.");
    // Trust only intake controls. Never restore an approval.
    editor({ brief }, true);
    $("title").textContent = "راجع الطلب المستورد";
    $("import").value = "";
    $("more").open = true;
  } catch {
    alertText("تعذّر استيراد مدخلات الخطة. اختر ملف JSON من الاستوديو.");
  }
}
function extras(s) {
  const i = s.info,
    e = i.estimates,
    b = s.brief;
  if (!i.planning_revision) return "";
  let html = "";
  if (i.comparison) {
    const c = i.comparison;
    const delta = Object.entries({ seconds: "الثواني", words: "الكلمات", panels: "اللوحات" })
      .map(
        ([k, n]) =>
          "<div><b>" +
          n +
          "</b><span>" +
          (c.previous[k] === null ? "غير مقدّر" : num(c.previous[k])) +
          "</span><span>" +
          num(e[k]) +
          "</span></div>",
      )
      .join("");
    html += card(
      "مقارنة بالنسخة السابقة",
      "<small>" +
        (c.same_input ? "بقيت اختياراتك كما هي." : "تغيّرت مدخلات الطلب.") +
        ' حُفظ الأصل ولا ينتقل اعتماده.</small><div class="alloc"><div><b>البند</b><b>نسخة ' +
        num(c.version) +
        "</b><b>الحالية</b></div>" +
        delta +
        "</div>",
    );
  }
  if (i.issues?.length)
    html += '<div class="inset amber">' + i.issues.map((x) => "<p>" + txt(x) + "</p>").join("") + "</div>";
  html += card(
    "لماذا هذه الخطة؟",
    "<strong>" +
      txt(i.intent) +
      "</strong><small> · " +
      txt(i.intent_origin) +
      "</small><p>" +
      txt(i.narration.audience_note) +
      "</p><p>" +
      txt(i.narration.dialect) +
      "</p>" +
      '<div class="inset"><strong>' +
      txt(i.question) +
      "</strong><p>" +
      [b.presentation.opening, b.presentation.suspense, b.presentation.ending].map(txt).join(" ← ") +
      "</p></div>" +
      "<p>نطاق الزمن　" +
      e.seconds_range.map(num).join(" إلى ") +
      " ثانية · " +
      num(e.seconds_per_panel) +
      " ثانية لكل لوحة في المتوسط</p>" +
      e.basis.map((v) => '<small class="block">' + txt(v) + "</small>").join("") +
      e.warnings.map((v) => '<div class="inset amber">' + txt(v) + "</div>").join(""),
  );
  if (i.research)
    html += card(
      "أسئلة الباحث قبل الكتابة",
      "<ol>" +
        i.research.questions.map((q) => "<li>" + txt(q) + "</li>").join("") +
        "</ol><small>لم تُثبَت واقعة. لا تُملأ بطاقات المشاهد بالتفاصيل قبل القراءة المستقلة.</small>",
    );
  return html;
}
function planDetail(i, quality) {
  if (!i.planning_revision) return "";
  let html = card(
    "توزيع الكلمات واللوحات",
    '<div class="alloc"><div><b>المقطع</b><b>الكلمات</b><b>اللوحات</b></div>' +
      i.arc
        .map(
          (a) =>
            "<div><b>" +
            txt(a.name) +
            "</b><span>" +
            num(a.words) +
            "</span><span>" +
            (a.first ? num(a.first) + (a.last !== a.first ? " – " + num(a.last) : "") : "مشتركة") +
            "</span><small>" +
            txt(a.purpose) +
            "</small></div>",
        )
        .join("") +
      "</div>",
  );
  if (i.angle)
    html += card(
      "المعالجة البصرية",
      "<strong>" +
        txt(i.angle.name) +
        "</strong><p>" +
        txt(i.angle.rule) +
        "</p><small>" +
        (i.angle.origin === "astra"
          ? "اختارها Astra"
          : "اختارتها قواعد مدير الإنتاج") +
        '</small><details class="group"><summary>اختبارات المشاهدة المطلوبة</summary><ol>' +
        quality.visual_tests.map((t) => "<li>" + txt(t) + "</li>").join("") +
        "</ol></details>",
    );
  if (i.sample)
    html += card(
      "اختبار انسجام الصورة مع العبارة",
      (i.creative ? "<small>العينة من بطاقات الإخراج نفسها، والتوقيت تقديري إلى حين التسجيل.</small>" : "<small>عيّنة أولية من التوزيع الزمني العام قبل ضبط وقفات المعالجة. اعتمد أوقات المعالجة المشهدية عند المراجعة. لم تُنتج صور أو رواية معتمدة.</small>") +
        i.sample
          .map(
            (c, n) =>
              '<details class="group rehearsal" ' +
              (n === 0 ? "open" : "") +
              "><summary>" +
              txt(c.purpose) +
              " · لوحة " +
              num(c.board) +
              "</summary><small><bdi>" +
              num(c.at) +
              " – " +
              num(c.until) +
              "</bdi> ث · " +
              txt(c.beat) +
              "</small><p><b>" +
              txt(c.meaning) +
              "</b></p><p>" +
              txt(c.direction) +
              "</p><p>الإيماءة　" +
              txt(c.gesture) +
              "</p><p>يُحجب　" +
              txt(c.withhold) +
              "</p><p>" +
              txt(c.test) +
              "</p>" +
              briefDetail(c) +
              "</details>",
          )
          .join(""),
    );
  if (i.checks)
    html += card(
      "فحص اتساق التخطيط",
      '<small>كل فحص يختبر شرطًا محددًا من القرار. هذه الفحوص لا تقيس جودة الحلقة أو اكتمال تطوير القرار.</small><div class="checks">' +
        i.checks
          .map(
            (c) =>
              "<div><bdi>" +
              txt(c.decision) +
              "</bdi> " +
              txt(c.title) +
              (c.status === "PASS" ? " ✓" : " · معلّق") +
              "</div>",
          )
          .join("") +
        "</div>",
    );
  return html;
}
function contextCard(s, active) {
  const i = s.info;
  if (!i.planning_revision) return "";
  let content = i.method_cards
    .map(
      (c) =>
        "<p>" + txt(c.apply) + "<br><small>من دراسة اللوحات " + txt(c.frames) + " · للإخراج فقط</small></p>",
    )
    .join("");
  if (i.applied_practices.length)
    content +=
      "<h3>توجيهات مسترجعة</h3>" +
      i.applied_practices.map((p) => "<p>" + txt(p.rule) + " · <bdi>" + txt(p.step) + "</bdi></p>").join("");
  if (i.host_spec && s.brief.presentation.host !== "صوت دون ظهور") {
    content +=
      '<details class="group"><summary>دليل الإيماءات · ' +
      num(i.host_spec.gesture_count) +
      "</summary>" +
      Object.values(opts.gestures)
        .map((g) => "<p>" + g.map(txt).join(" · ") + "</p>")
        .join("") +
      "</details>";
  }
  if (active) {
    content +=
      '<details class="group"><summary>إدارة ذاكرة التوجيهات</summary><small>تطبق التغييرات عند إعداد نسخة جديدة. لا تُضاف وقائع أو نصوص مصادر.</small>' +
      selectField("practice", "التوجيه", opts.knowledge.practices) +
      selectField("scope", "النطاق", { story: "القصة", ...opts.knowledge.scopes }) +
      '<label id="boardRow" hidden>رقم اللوحة<input type="number" id="board" min="1" value="1"></label>' +
      button("add_card", "حفظ التوجيه") +
      data.knowledge
        .map(
          (c) =>
            '<div class="row"><small>' +
            txt(c.title) +
            " · " +
            txt(opts.knowledge.scopes[c.scope]) +
            "</small>" +
            button("drop" + c.id, "تعطيل") +
            "</div>",
        )
        .join("") +
      "</details>";
  }
  const tracks = i.timeline
    ? '<details class="group"><summary>مسارات المونتاج المقترحة · ' +
      num(Object.values(i.timeline.tracks).flat().length) +
      "</summary><small>تُستخدم المسارات التي تتطلبها خيارات الحلقة فقط. لم يبدأ المونتاج.</small>" +
      Object.entries(i.timeline.tracks)
        .map(([group, items]) => "<p><b>" + txt(group) + "</b>　" + items.map(txt).join("، ") + "</p>")
        .join("") +
      "</details>"
    : "";
  return (
    card("من ذاكرة الإخراج", content) +
    card(
      "طلبات التسليم",
      tracks +
        "<p>" +
        i.outputs.map(txt).join("، ") +
        "</p><small>الاتصال عبر حساب ChatGPT. الحد الأعلى لجولات التصحيح " +
        num(i.workload.iterations_max) +
        ".</small>",
    )
  );
}
