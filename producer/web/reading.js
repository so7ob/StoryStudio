"use strict";

function addStoryLab() {
  const library = [...opts.rehearsals, ...opts.trials];
  const names = { sound: "الرنين", promise: "الرغيف", clue: "المفتاح" };
  $("caseChoice").innerHTML =
    '<option value="">اختر طلبًا لتجربته</option>' +
    library
      .map(
        ([key, b], idx) =>
          '<option value="' +
          txt(key) +
          '">' +
          num(idx + 1) +
          "　" +
          txt(b.topic) +
          (names[key] ? " · " + names[key] : "") +
          "</option>",
      )
      .join("");
  $("useCase").onclick = () => {
    const entry = library.find(([id]) => id === $("caseChoice").value);
    if (!entry) return alertText("اختر طلبًا من القائمة أولًا.");
    editor({ brief: { ...entry[1], mode: "joint" } }, true);
    $("title").textContent = "جرّب قراءة المدير";
    $("more").open = false;
    $("start").textContent = "اختبر المعالجة";
    field("fiction_reader").value = "auto";
    field("idea").focus();
  };
}
function readingCard(s, active) {
  const i = s.info,
    r = i.reading;
  if (!r || !i.sample) return "";
  const fiction = r.is_fiction;
  const body = [];
  const pair = (name, val) => (val ? "<div><dt>" + txt(name) + "</dt><dd>" + txt(val) + "</dd></div>" : "");
  body.push(
    '<div class="sceneHead"><b>' +
      txt(r.name) +
      "</b><small>" +
      txt(r.variant === "primary" ? "المعالجة الأولى" : "الزاوية البديلة") +
      "</small></div>",
  );
  body.push('<p class="leadq">' + txt(r.question) + "</p>");
  if (r.preview)
    body.push(
      '<div class="inset"><small>تجربة أداء قصيرة قابلة للتعديل</small><p>' + txt(r.preview) + "</p></div>",
    );
  body.push(
    '<dl class="readingGrid">' +
      (fiction
        ? pair("البداية", r.premise) +
          pair("الشخصية", r.lead) +
          pair("التفصيل", r.prop) +
          pair("التوتر", r.pressure) +
          pair("التحوّل", r.turn || "لم يذكر الطلب نتيجة محددة. تظل النهاية مفتوحة.")
        : pair("موضوع التحقق", r.subject) + pair("ما يحتاج إلى حسم", r.concern)) +
      pair("سبب الاختيار", r.reason) +
      pair("أول صورة", r.opening) +
      pair("ما لا يظهر مبكرًا", r.withhold) +
      pair("مسار الشعور", r.feeling.join(" ثم ")) +
      pair("الأداء", r.delivery) +
      "</dl>",
  );
  body.push('<small class="block">' + txt(r.policy) + "</small>");
  body.push(
    '<details class="group"><summary>كيف قرأ المدير الطلب؟</summary><p>' +
      txt(
        r.engine === "astra"
          ? "قرأ Astra النص وكتب المعالجة وتوجيهات اللوحات. يتحكم هدفك الصريح بمسار الشعور."
          : "هذه بيانات تحضيرية فقط. لم تكتمل قراءة Astra.",
      ) +
      "</p>",
  );
  if (fiction)
    body.push(
      "<ol>" +
        r.parts
          .map((p) => "<li>" + txt(p.text) + (p.text === r.pressure ? " <b>· موضع التوتر</b>" : "") + "</li>")
          .join("") +
        "</ol>",
    );
  body.push(
    "<p>مركز النظر　" +
      txt(r.lens) +
      "</p><small>إذا فهم المدير الفكرة على نحو غير دقيق يمكنك تصحيح الطلب وحفظ نسخة جديدة.</small></details>",
  );
  const prev = i.comparison?.treatment;
  if (prev)
    body.push(
      '<div class="inset"><small>النسخة السابقة · ' +
        txt(prev.name) +
        "</small><p>" +
        txt(prev.opening) +
        "</p></div>",
    );
  if (active && r.alternative && !i.creative)
    body.push(
      '<details class="group" id="angles"><summary>جرّب زاوية أخرى</summary><p>' +
        txt(r.alternative.opening) +
        "</p><small>" +
        txt(r.alternative.tradeoff) +
        '</small><div class="actions">' +
        button("reframe", "إعداد نسخة بهذه الزاوية", true) +
        '</div></details><div class="actions">' +
        button("correct", "تصحيح فهم القصة") +
        "</div>",
    );
  return card(fiction ? "كيف فهمتُ القصة؟" : "ما الذي يحتاج إلى تحقيق؟", body.join(""));
}
function briefDetail(c) {
  if (!c.sheet) return "";
  return (
    (c.excerpt ? "<p><small>من طلبك　</small>" + txt(c.excerpt) + "</p>" : "") +
    (c.split_after_pause
      ? '<small class="block">مدة الأداء التقديرية ' +
        num(c.reading_seconds) +
        " ث. تُقسّم العبارة على وقفة طبيعية قبل تثبيت اللوحات.</small>"
      : "") +
    "<p>الشعور　" +
    txt(c.feeling) +
    "　·　التركيز　" +
    txt(c.focus) +
    "</p><p>" +
    txt(c.cut) +
    "</p>" +
    '<details class="group sheet"><summary>بطاقة اللوحة · ' +
    num(Object.keys(c.sheet).length) +
    ' بندًا</summary><dl class="readingGrid">' +
    Object.entries(c.sheet)
      .map(
        ([k, v]) =>
          "<div><dt>" +
          txt(k) +
          "</dt><dd>" +
          txt(Array.isArray(v) ? v.join("، ") || "لا إحالات معتمدة" : v || "معلّقة") +
          "</dd></div>",
      )
      .join("") +
    "</dl></details>"
  );
}

function addSavedBoards() {
  const sel = $("savedChoice");
  const entries = [...(opts.v7_examples||[]), ...(opts.delegated_examples || []), ...opts.astra_examples];
  sel.innerHTML = entries.map((s, i) => '<option value="' + i + '">' + txt(s.name) + '</option>').join("");
  const showExample = () => {
    const s = entries[Number(sel.value)];
    showStudy7(s);
    $("savedBoards").innerHTML =
      (s.audit ? '<div class="v6panel"><b>تجربة A01 بالتفويض · نسخة محفوظة</b><p>'+txt(s.audit.choice)+'</p><p>'+txt(s.audit.changes)+'</p></div>' : "") +
      "<h3>" + txt(s.title) + "</h3><p>" + txt(s.understanding) + "</p>" +
      "<p><b>الرابط البصري　</b>" + txt(s.motif) + "</p><p><b>للمراجعة　</b>" + txt(s.caution) + "</p>" +
      s.boards.map((b) => '<details class="group"><summary>' + txt(b.id + " · " + (b.text || "وقفة بصرية")) +
        "</summary><p><strong>" + txt(b.size) + "</strong>　" + txt(b.action) +
        "</p><p>الأداء　" + txt(b.delivery) + "</p>" + (b.moments ? momentList6(b,b.moments) +
        (b.placement?"<p>المسودة · "+txt(b.before)+"</p><p>معنى الرسم · "+txt(b.silent_read)+"</p><p>التموضع · "+txt(b.placement)+"</p>":"") +
        "<p>النقد الأول · " + txt(b.criticism) + "</p>" +
        (b.change ? "<p>التحسين · " + txt(b.change) + "</p>" : "") +
        "<p>إعادة الفحص · " + txt(b.checked) + "</p>" : "") + "</details>").join("");
  };
  sel.onchange = showExample;
  showExample();
}

function renderAstraEvidence(s) {
  const rows = s.info.inference;
  const details = rows.map((x) => {
    const r = x.receipt;
    if (!r) return "<p>" + txt(x.task) + " · لم يُسجّل تأكيد من جلسة Codex لهذا الطلب.</p>";
    const tokens = Number.isInteger(r.usage?.totalTokens) ? " · " + num(r.usage.totalTokens) + " رمزًا" : "";
    return "<p><b>" + txt(x.task) + "</b> · <bdi>" + txt([r.model, r.reasoning_effort, r.status].join(" · ")) +
      "</bdi>" + tokens + "<br>الجلسة　<bdi>" + txt(r.thread_id) + "</bdi><br>معرّف الطلب　<bdi>" + txt(r.turn_id) + "</bdi></p>";
  }).join("");
  const id = rows[0]?.receipt?.thread_id;
  return card("سجل النموذج لهذه النسخة", (id ? "<p>جلسة Codex　<bdi>" + txt(id) + "</bdi></p>" : "") + details);
}
