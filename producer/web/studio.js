"use strict";
const $ = (id) => document.getElementById(id);
const form = $("form"),
  field = (k) => form.elements.namedItem(k);
const num = (v) => v.toLocaleString("ar-EG");
const txt = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const time = (s) => new Date(s).toLocaleTimeString("ar-EG", { hour12: false });
const labels = {
  PAUSED: "متوقفة مؤقتًا",
  DRAFT: "مخطط",
  ACCEPTED: "مكتمل",
  WAITING_USER: "بانتظارك",
  WAITING_INPUT: "بحاجة لتحديد",
  RUNNING: "قيد التنفيذ",
  SKIPPED: "خارج النطاق",
  HELD: "معلّق",
  WAITING_AGENT: "بانتظار الوكيل",
  ARCHIVED: "محفوظ",
  STALE: "نسخة سابقة",
};
let opts,
  data,
  viewing,
  editing,
  busy = false,
  timer;
function alertText(s) {
  $("error").textContent = s;
  $("error").hidden = !s;
  if (s) $("error").scrollIntoView({ block: "nearest" });
}
async function request(path, payload) {
  const res = await fetch(
    "/api/" + path,
    payload
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Studio": document.querySelector('meta[name="token"]').content,
          },
          body: JSON.stringify(payload),
        }
      : {},
  );
  const value = await res.json();
  if (!res.ok) throw new Error(value.error || "تعذر إتمام الطلب. حدّث الصفحة.");
  return value;
}
function show(name) {
  clearTimeout(timer);
  alertText("");
  for (const id of ["editor", "plan", "archive", "progress"]) $(id).hidden = id !== name;
  $("desk").classList.toggle("on", !["archive", "progress"].includes(name));
  $("mandate").classList.toggle("on", name === "progress");
  $("history").classList.toggle("on", name === "archive");
  $("count").textContent = num(data.history.length);
  window.scrollTo(0, 0);
}
function preview() {
  syncFields();
  $("customDuration").hidden = field("duration").value !== "custom";
  field("seconds").required = !$("customDuration").hidden;
  field("seconds").disabled = $("customDuration").hidden;
  $("dialect").hidden = field("language").value !== "blend";
  field("yemeni").disabled = $("dialect").hidden;
  $("charCount").textContent = num(field("topic").value.length) + " / ٢٤٠";
  $("defaults").textContent = $("dialect").hidden
    ? opts.languages[field("language").value]
    : num(100 - Number(field("yemeni").value)) + "٪ فصحى · " + num(Number(field("yemeni").value)) + "٪ يمنية";
  $("policy").textContent = {
    auto: "يُعتمد التخطيط تلقائيًا ويُجهّز التكليف التالي.",
    joint: "تراجع الخطة قبل تجهيز التكليف التالي.",
    supervised: "تعتمد الطلب أولًا، ثم تراجع الخطة.",
  }[field("mode").value];
  $("engine").textContent = data.model
    ? "النموذج المطلوب عند بدء قصة خيالية · " + data.model
    : "التخطيط متوقف لحين توفر Astra";
}
function editor(s, imported = false) {
  show("editor");
  editing = imported ? null : s;
  $("caseList").hidden = Boolean(editing);
  $("importRow").hidden = Boolean(editing);
  $("caseList").open = false;
  form.reset();
  for (const el of form.querySelectorAll("details")) el.open = false;
  $("more").open = Boolean(s);
  $("title").textContent = s ? "لنراجع طلبك" : "ما حكايتك اليوم؟";
  $("start").textContent = s && !imported ? "إعداد نسخة جديدة ←" : "إعداد الخطة ←";
  $("cancelEdit").hidden = !s || imported;
  const b = s ? s.brief : data.preferences;
  for (const k of ["topic", "goal", "notes", "mode", "style", "audience", "language", "yemeni"]) {
    if (b[k] !== undefined) field(k).value = b[k];
  }
  field("category").value = b.categories?.[0] || "";
  field("extra").value = b.categories?.[1] || "";
  for (const el of form.querySelectorAll('[name="otherCategory"]'))
    el.checked = (b.categories || []).slice(2).includes(el.value);
  field("religious").checked = !!b.religious;
  field("panels").value = b.panels || "";
  field("duration").value = String(b.seconds || 0);
  if (!field("duration").value) {
    field("duration").value = "custom";
    field("seconds").value = b.seconds;
  }
  restoreExtras(b);
  loadControls5(b);
  preview();
}
function example(topic, cat) {
  field("topic").value = topic;
  for (const k of ["idea", "turn", "lead", "motif"]) field(k).value = "";
  field("category").value = cat;
  field("extra").value = "";
  for (const el of form.querySelectorAll('[name="otherCategory"]')) el.checked = false;
  field("religious").checked = cat === "quran";
  ideas();
  preview();
}
function flag(s) {
  const css = ["SKIPPED", "DRAFT", "ARCHIVED", "STALE"].includes(s) ? "idle" : s === "ACCEPTED" ? "" : "wait";
  return '<span class="flag ' + css + '">' + txt(labels[s]) + "</span>";
}
const button = (id, label, primary = false) =>
  '<button type="button" data-action="' +
  id +
  '" class="' +
  (primary ? "main" : "") +
  '">' +
  txt(label) +
  "</button>";
const card = (title, html) => '<section class="card"><h3>' + txt(title) + "</h3>" + html + "</section>";
const stat = (label, value) =>
  '<div class="stat"><small>' + label + "</small><strong>" + value + "</strong></div>";
function task(step) {
  return (
    '<details class="stage"><summary><bdi>' +
    step.id +
    "</bdi>" +
    txt(step.title) +
    flag(step.status) +
    "</summary><p>" +
    step.owners.map((id) => "<bdi>" + id + "</bdi> · " + opts.agents[id]).join("، ") +
    "</p><p>المدخل　" +
    txt(step.input) +
    "</p><p>المخرج　" +
    txt(step.output) +
    "</p><p>معيار القبول　" +
    txt(step.test) +
    "</p>" +
    (step.instruction ? "<p><b>المهمة</b>　" + txt(step.instruction) + "</p>" : "") +
    (step.depends_on?.length
      ? "<p>تعتمد على　<bdi>" + step.depends_on.map(txt).join(" · ") + "</bdi></p>"
      : "") +
    (step.requires_owner ? "<p>تتطلب اعتمادك</p>" : "") +
    "</details>"
  );
}
function renderPlan(s, readonly = false) {
  show("plan");
  viewing = s;
  const info = s.info,
    b = s.brief,
    e = info.estimates;
  const intake = s.steps[0].status === "WAITING_USER",
    running = s.status === "RUNNING";
  const paused = s.status === "PAUSED",
    legacy = !(info.planning_revision >= 3);
  const active = !readonly && !running && !paused;
  const actions = [];
  if (paused && !readonly) actions.push(button("resume", "استئناف", true));
  if (active && (intake || opts.reference_mode) && !legacy && s.status === "WAITING_USER")
    if (
      !s.reviews?.some((v) => v.decision === "amend") &&
      !(b.idea && ["NEEDS_FIX", "NEEDS_MATERIAL"].includes(info.director?.status))
    )
      actions.push(button("approve", intake ? "اعتماد الطلب" : "اعتماد الخطة", true));
  if (active)
    actions.push(button("edit", "تعديل الطلب", s.status === "WAITING_INPUT" || s.status === "HELD"));
  if (active) actions.push(button("replan", legacy ? "ترقية الخطة مع حفظ الأصل" : "إعادة التخطيط", legacy));
  if (active) actions.push(button("pause", "إيقاف مؤقت"));
  if (!running) actions.push(button("download", "تنزيل الخطة JSON"));
  if (active) actions.push(button("archive", "حفظ وإغلاق"));
  if (readonly) actions.push(button("back", "رجوع", true));
  const stateTitle = paused
    ? "التخطيط متوقف مؤقتًا"
    : legacy && !readonly
      ? "توجد نسخة أحدث من مدير الإنتاج"
      : readonly
        ? "للقراءة فقط"
        : running
          ? "يقرأ مدير الإنتاج تفاصيل الطلب"
          : s.handoff
            ? "التكليف جاهز · " + opts.agents[s.handoff.to]
            : intake
              ? "راجع طلب القصة"
              : s.status === "WAITING_INPUT"
                ? "تحديد نطاق القصة"
                : s.status === "HELD"
                  ? info.route==="ziydia" ? "خطة A01 بانتظار التوثيق" : "توقّف التخطيط"
                  : "راجع خطة الإنتاج";
  const message = paused
    ? "استأنف الخطة لمتابعة العمل."
    : legacy && !readonly
      ? "احتفظنا بالخطة الحالية دون تعديل. اضغط ترقية لإنشاء نسخة بالتقديرات واختبارات الاتساق الجديدة."
      : readonly
        ? "تعرض نسخة محفوظة. لا تُشغّل هذه الصفحة أي مهمة."
        : s.handoff
          ? s.handoff.instruction + " التكليف محفوظ ولم يُرسل."
          : s.status === "WAITING_USER"
            ? intake
              ? "راجع موضوع القصة والجمهور قبل البدء في إعداد الخطة."
              : "راجع التوجيهات واحفظ ملاحظاتك قبل تشغيل فريق القصة."
            : s.events.filter((ev) => ev.actor === "A01").at(-1).text;
  let html =
    '<div class="banner"><div class="eyebrow"><bdi>A01</bdi> / النسخة ' +
    num(s.version) +
    " " +
    flag(s.status) +
    "</div><h1>" +
    txt(b.topic) +
    "</h1><p>" +
    txt(info.categories.join(" · ") || "تصنيف مفتوح") +
    "　/　" +
    txt(info.mode) +
    "</p></div>";
  html +=
    '<div class="stats">' +
    stat(
      b.duration_mode === "auto" ? "المدة التقديرية" : "المدة المستهدفة",
      e.seconds ? num(e.seconds) + " ثانية" : "حسب المعنى",
    ) +
    stat(
      info.creative ? "كلمات المنطوق" : info.director?.boards?.length ? "سعة السرد بالكلمات" : "تقدير كلمات الراوي",
      e.words != null ? num(e.words) : "بعد النص",
    ) +
    stat(e.fixed_panels ? "اللوحات المطلوبة" : "تقدير اللوحات", e.panels ? num(e.panels) : "حسب المشاهد") +
    stat("حساب المعالجة", "ChatGPT") +
    "</div>";
  if (active && !opts.reference_mode && !legacy)
    html += '<section class="card" id="crew" hidden></section>';
  html +=
    '<div class="layout"><div class="stack"><section class="card"><h2>' +
    txt(stateTitle) +
    "</h2><p>" +
    txt(message) +
    "</p>" +
    '<div class="actions">' +
    actions.join("") +
    "</div></section>";
  if (info.director) html += readingCard(s, active && !legacy);
  if (info.inference?.length) html += renderAstraEvidence(s);
  if ((running || s.status === "HELD") && info.inference?.some(x=>x.phase)) html += progress6(s);
  if (info.director)
    html +=
      '</div><aside class="stack briefside">' +
      card(
        "تقدّم المعالجة",
        "<p>" +
          txt(info.director.reason) +
          "</p><p>النسخة " +
          num(s.version) +
          " · " +
          num(info.director.boards.length) +
          ' لوحة</p><button type="button" id="toStoryboard">انتقل إلى المعالجة</button>',
      ) +
      "</aside></div>" +
      studio5Card(s, active && s.status === "WAITING_USER") +
      directorCard(s, active && s.status === "WAITING_USER") +
      '<div class="layout"><div class="stack">';
  html += extras(s);
  if (info.research) {
    const r = info.research;
    html += card(
      "التوثيق الديني",
      "<p>بحث مباشر في «" +
        txt(r.tab) +
        "» على <bdi>" +
        txt(r.url) +
        "</bdi> ثم قراءة مستقلة من المدقق.</p>" +
        '<div class="inset amber"><strong>مفاتيح مقترحة لم تُرسل</strong><p>' +
        r.terms.map(txt).join(" · ") +
        "</p></div><small>" +
        txt(r.rule) +
        "</small>",
    );
  } else if (s.suggestion) {
    const v = s.suggestion;
    html += card(
      "معالجة افتتاحية مقترحة",
      '<div class="inset"><strong>' +
        txt(v.name) +
        "</strong><p>" +
        txt(v.question) +
        "</p></div><p>" +
        txt(v.visual) +
        "</p><small>اقتراح تخطيطي قابل للمراجعة</small>",
    );
  }
  html += card(
    "التوزيع الدرامي المقترح",
    '<small>توقيت تخطيطي يتغيّر بعد تسجيل الراوي</small><div class="arc">' +
      info.arc
        .map(
          (a) =>
            "<div><span>" +
            txt(a.name) +
            "</span><b>" +
            num(a.percent) +
            "٪</b><small>" +
            (a.start === null ? "" : "<bdi>" + num(a.start) + " – " + num(a.end) + "</bdi> ث") +
            "</small></div>",
        )
        .join("") +
      "</div>",
  );
  html +=
    planDetail(info, s.quality) +
    '<section class="card"><h3>مراحل القصة</h3><small>الاسم داخل كل مرحلة يحدّد المسؤول المقترح. افتحها لفحص شروطها.</small>' +
    s.steps.map(task).join("") +
    '</section></div><aside class="stack">';
  const details = [
    info.audiences?.join(" · ") || info.audience,
    info.language,
    info.style,
    b.series,
    b.idea,
    b.goal,
    b.notes,
    b.terms_keep && "يفضّل · " + b.terms_keep,
    b.terms_avoid && "يستبعد · " + b.terms_avoid,
  ].filter(Boolean);
  html += card(
    "موجز القصة",
    details.map((t) => "<p>" + txt(t) + "</p>").join("") +
      "<small>تقدير مبدئي · " +
      num(e.words_per_minute ?? 132) +
      " كلمة في الدقيقة. يُضبط الإيقاع بعد التسجيل.</small>" +
      (active
        ? '<div class="actions">' +
          button("remember", "حفظ تفضيلاتي") +
          (Object.keys(data.preferences).length ? button("forget", "مسح التفضيلات") : "") +
          "</div>"
        : ""),
  );
  html += card(
    "سجل مدير الإنتاج",
    "<small>المحرّك · <bdi>" +
      txt(s.engine) +
      "</bdi></small>" +
      s.events
        .slice()
        .reverse()
        .map(
          (ev) =>
            '<div class="event"><small dir="ltr">' +
            time(ev.time) +
            "</small><span>" +
            txt(ev.text) +
            "</span></div>",
        )
        .join(""),
  );
  html += card(
    "توجيهات الفريق",
    Object.values(info.direction)
      .filter(Boolean)
      .map((note) => "<p>" + txt(note) + "</p>")
      .join(""),
  );
  html += card(
    "شروط جودة الحلقة",
    "<p>الهدف " +
      num(s.quality.target) +
      " من ١٠٠، وكل لوحة " +
      num(s.quality.panel_min) +
      " على الأقل.</p><p>لا تسليم مع نقص التغطية أو مشكلة حرجة أو كبيرة.</p>" +
      '<div class="inset">لم تُقيّم الحلقة بعد. تبقى المراجعة مستقلة عن موافقتك على الخطة.</div>',
  );
  html += contextCard(s, active);
  if (s.version > 1)
    html += card(
      "النسخ السابقة",
      '<div class="actions">' +
        Array.from({ length: s.version - 1 }, (_, i) => button("v" + (i + 1), "نسخة " + num(i + 1))).join(
          "",
        ) +
        "</div>",
    );
  $("plan").innerHTML = html + "</aside></div>";
  wire5(s);
  if ($("crew")) mountCrew(s);
  if ($("toStoryboard")) $("toStoryboard").onclick = () => focusRow("director");
  if ($("scope"))
    $("scope").onchange = () => {
      $("boardRow").hidden = $("scope").value !== "scene";
    };
  if (running)
    timer = setTimeout(async function poll() {
      try {
        const snapshot = await request("state");
        if ($("plan").hidden || viewing !== s) return;
        data = snapshot;
        if (data.current?.sequence !== s.sequence || data.current?.id !== s.id) home();
        else timer = setTimeout(poll, 950);
      } catch (err) {
        alertText(err.message);
      }
    }, 900);
}
function home() {
  if (data.current) renderPlan(data.current);
  else editor(null);
}
async function refresh() {
  try {
    data = await request("state");
    home();
  } catch (err) {
    alertText(err.message);
  }
}
function archive() {
  show("archive");
  $("archive").innerHTML =
    "<h1>الخطط المحفوظة</h1>" +
    (data.history
      .map(
        (s) =>
          '<div class="card row"><div><strong>' +
          txt(s.topic) +
          "</strong><br><small>النسخة " +
          num(s.version) +
          " · " +
          new Date(s.updated).toLocaleDateString("ar-EG") +
          "</small></div>" +
          button(s.id, "عرض الخطة") +
          "</div>",
      )
      .join("") || '<div class="card">ستجد خططك هنا بعد اختيار «حفظ وإغلاق».</div>');
}
async function command(action, extra = {}) {
  if (busy) return;
  busy = true;
  $("start").disabled = true;
  const s = data.current;
  try {
    data = await request("command", {
      action,
      id: s?.id,
      sequence: s?.sequence,
      digest: s?.digest,
      ...extra,
    });
    home();
    return true;
  } catch (err) {
    alertText(err.message);
    return false;
  } finally {
    busy = false;
    $("start").disabled = false;
  }
}
form.addEventListener("submit", (ev) => {
  ev.preventDefault();
  const b = Object.fromEntries(new FormData(form));
  b.categories = [
    ...new Set(
      [
        b.category,
        b.extra,
        ...[...form.querySelectorAll('[name="otherCategory"]:checked')].map((el) => el.value),
      ].filter(Boolean),
    ),
  ];
  b.seconds = Number(b.duration === "custom" ? b.seconds : b.duration);
  b.panels = Number(b.panels || 0);
  b.yemeni = Number(b.yemeni ?? 15);
  b.religious = field("religious").checked;
  gather(b);
  const unlock = readControls5(b);
  if (unlock) command(editing ? "revise" : "create", { brief: b, unlock });
});
$("plan").onclick = async (ev) => {
  const a = ev.target.closest("button")?.dataset.action;
  if (!a) return;
  try {
    if (a === "add_card")
      await command(a, {
        scope: $("scope").value,
        practice: $("practice").value,
        board: Number($("board").value),
      });
    else if (a.startsWith("drop")) await command("disable_card", { card: a.slice(4) });
    else if (a === "correct") {
      editor(data.current);
      $("readingControls").open = true;
      field("idea").focus();
    } else if (a === "edit") editor(data.current);
    else if (a === "archive") $("confirm").showModal();
    else if (a === "back") data.current?.id === viewing.id ? home() : archive();
    else if (/^v\d+$/.test(a)) renderPlan(await request("plans/" + viewing.id + "/" + a.slice(1)), true);
    else if (a === "download") {
      const link = document.createElement("a");
      const url = "/api/plans/" + viewing.id + "/" + viewing.version;
      const response = await fetch(url, {cache:"no-store"});
      if (!response.ok) throw Error("تعذر تنزيل النسخة المحفوظة.");
      const raw = await response.text();
      const saved=JSON.parse(raw);
      if (saved.id!==viewing.id || saved.digest!==viewing.digest || saved.version!==viewing.version)
        throw Error("تغيّرت الخطة. حدّث الصفحة.");
      link.href = URL.createObjectURL(new Blob([raw], { type: "application/json" }));
      link.download = viewing.id + "-v" + viewing.version + ".json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 5000);
    } else await command(a);
  } catch (err) {
    alertText(err.message);
  }
};
$("archive").onclick = async (ev) => {
  const id = ev.target.closest("button")?.dataset.action;
  if (id)
    try {
      renderPlan(await request("plans/" + id), true);
    } catch (err) {
      alertText(err.message);
    }
};
$("confirm").onclose = () => {
  if ($("confirm").returnValue === "close") command("archive");
  $("confirm").returnValue = "";
};
function choices(map) {
  return Object.entries(map)
    .map(([k, v]) => '<option value="' + txt(k) + '">' + txt(v) + "</option>")
    .join("");
}
async function init() {
  try {
    opts = await request("options");
    for (const [id, map] of Object.entries({
      mode: opts.modes,
      category: { "": "تعرّف تلقائي", ...opts.categories },
      extra: { "": "بدون", ...opts.categories },
      language: opts.languages,
      audience: opts.audiences,
      style: Object.fromEntries(opts.styles.map((s) => [s, s])),
    })) {
      $(id).innerHTML = choices(map);
    }
    $("more").insertAdjacentHTML(
      "beforeend",
      '<details class="group"><summary>إضافة تصنيفات أخرى</summary><div class="checkgrid">' +
        Object.entries(opts.categories)
          .map(
            ([k, v]) =>
              '<label><input type="checkbox" name="otherCategory" value="' +
              txt(k) +
              '">' +
              txt(v) +
              "</label>",
          )
          .join("") +
        "</div></details>",
    );
    addSections();
    initWorkbench();
    addStoryLab();
    addSavedBoards();
    $("elephant").onclick = () => example("أصحاب الفيل", "quran");
    $("garden").onclick = () => example("أصحاب الجنة في سورة القلم", "quran");
    $("well").onclick = () =>
      example("راعي الماعز الصغير الذي سمع جرسًا من بئر جافة في قرية يمنية", "fiction");
    $("key").onclick = () => example("طفلة تعيد مفتاحًا ضائعًا في سوق صنعاء", "fiction");
    form.oninput = preview;
    $("mandate").onclick = showRegister;
    $("history").onclick = archive;
    $("desk").onclick = refresh;
    $("cancelEdit").onclick = home;
    await refresh();
  } catch (err) {
    alertText(err.message);
  }
}
init();
