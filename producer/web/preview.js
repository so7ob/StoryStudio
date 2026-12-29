"use strict";
let disposePreview = () => {};
function stopPreview() {
  disposePreview();
  disposePreview = () => {};
}
function previewMarkup(edit) {
  return `<div class="preview5"><div class="shot5"><canvas id="plane5" width="960" height="540" aria-label="تخطيط مواضع النص والحكواتي"></canvas>
 <div class="status5"><strong id="pos5"></strong><output dir="ltr" id="clock5"></output></div>
 <input id="playhead5" aria-label="زمن المعاينة" dir="ltr" type="range" min="0" step="1" value="0"></div>
 <div class="description5"><label>معاينة تخطيطية<select id="layer5"><option value="all">اللوحة مع الفقاعة</option><option value="camera">التكوين وحده</option><option value="letters">النص المستقل</option><option value="sound">الأداء والزمن</option></select></label>
 <h4 id="role5"></h4><p id="caption5" dir="auto"></p><p id="action5"></p><small id="performance5"></small>
 <div class="buttons5"><button id="prev5">السابق</button><button class="main" id="play5">تشغيل</button><button id="next5">التالي</button></div></div></div>
 <p class="legend5">رسم توضيحي لمواضع العناصر. يظل المشهد في مرحلة التخطيط. يبدأ العرض صامتًا. <button id="vtt5">تنزيل التوقيت VTT</button></p>
 <details class="wMore"><summary>مطابقة توقيت اللوحات مع تسجيل محلي</summary>
 <label>اختر تسجيلًا للمعاينة. يبقى الصوت في المتصفح.<input type="file" id="wav5" accept="audio/*"></label>
 <audio controls id="audio5" hidden></audio><canvas width="960" height="92" id="wave5" hidden></canvas>
 <p id="measurement5"></p><p id="audioMatch7"></p><button type="button" id="snap7" hidden>اقتراح فواصل قرب السكتات</button>${
   edit
     ? `<p>الحدود بين اللوحات بالمللي ثانية. لا يتغير مجموع مدة الخطة. راجع الفواصل على التسجيل ثم احفظها. تُحفظ الأرقام فقط.</p>
 <div id="marks5" class="wGrid"></div><div class="buttons5"><button id="reset5">استعادة الحدود</button><button id="save5" class="main">حفظ توقيت جديد</button></div>`
     : ""
 }</details>`;
}
function textLayer5(ctx, value, box, base, ink = "#132f32", style) {
  if (!value) return true;
  const [x,y,w,h] = box;
  const special = !!style?.caption, bold = style?.bold || "";
  const mark = bold ? value.indexOf(bold) : -1;
  const hard = style?.break_before ? value.indexOf(" " + style.break_before) + 1 : -1;
  ctx.save();
  ctx.direction = "rtl";
  ctx.textBaseline = "middle";
  ctx.textAlign = "right";
  ctx.fillStyle = ink;
  // Keep joined Arabic words intact. Split only at the selected phrase boundaries.
  function layout(begin, stop, size) {
    const edges = [begin,...[mark,mark+bold.length].filter(i=>i>begin && i<stop),stop];
    const pieces = [];
    let width = 0;
    for (let j=1; j<edges.length; j++) {
      const pos=edges[j-1], text=value.slice(pos,edges[j]);
      ctx.font = (!special || (pos>=mark && pos<mark+bold.length) ? "700 " : "400 ") + size + "px Story, sans-serif";
      const advance = ctx.measureText(text).width;
      pieces.push({text, font:ctx.font, advance});
      width += advance;
    }
    return {width,pieces};
  }
  let lines, size=base;
  for (;size>=16;size--) {
    lines=[];
    let start=0, end=0;
    for (const match of value.matchAll(/\S+/gu)) {
      const j=match.index, next=j+match[0].length;
      if (end>start && (j===hard || (hard<0 && layout(start,next,size).width>w))) {
        lines.push(layout(start,end,size));
        start=j;
      }
      end=next;
    }
    lines.push(layout(start,end,size));
    if (lines.every(l=>l.width<=w) && lines.length*size*1.55<=h && lines.length<=(style?.max_lines||8)) break;
  }
  const ok=size>=16;
  if (ok) lines.forEach((line,j)=>{
    let right=x+(w+line.width)/2;
    for (const part of line.pieces) {
      ctx.font=part.font;
      ctx.fillText(part.text,right,y+h/2+(j-(lines.length-1)/2)*size*1.55);
      right-=part.advance;
    }
  });
  else {
    ctx.font="bold 18px Story";
    ctx.textAlign="center";
    ctx.fillText("راجع طول العبارة في البطاقة",x+w/2,y+h/2,w);
  }
  ctx.restore();
  return ok;
}

function quietRanges7(samples, rate) {
  const width=Math.max(1,Math.round(rate/50)), levels=[];
  let peak=0;
  for(let j=0;j<samples.length;j+=width) {
    let power=0;
    const end=Math.min(samples.length,j+width);
    for(let k=j;k<end;k++) power+=samples[k]**2;
    levels.push(Math.sqrt(power/(end-j)));
    peak=Math.max(peak,levels.at(-1));
  }
  if(peak<0.001) return [];
  let start=null;
  const pauses=[];
  for(let j=0;j<=levels.length;j++) {
    if(levels[j]<peak*.045) start ??= j;
    else if(start!==null) {
      const from=Math.round(start*width*1000/rate);
      const to=Math.round(Math.min(samples.length,j*width)*1000/rate);
      if(to-from>=160) pauses.push({from,to});
      start=null;
    }
  }
  return pauses;
}

function audioMatch7(rounds, duration, ranges) {
  // Compare the same recording against both full schedules. Never rescale to force agreement.
  const quiet=ranges.reduce((n,p)=>n+p.to-p.from,0);
  return rounds.filter(r=>r.metrics).map(r=>{
    const m=r.metrics;
    let overlap=0;
    for(const p of m.pauses) for(const q of ranges)
      overlap+=Math.max(0,Math.min(p.end,q.to)-Math.max(p.start,q.from));
    return {round:r.pass_number,delta:duration-m.ms,miss:m.pause_ms+quiet-2*overlap};
  });
}
function paint5(canvas, card, cast, cut, caption, mode, fraction, cue, palette) {
  const issues=[];
  const layer=(key,...args)=>{
    const ok=textLayer5(...args);
    if(!ok) issues.push(key);
    return ok;
  };
  const g = canvas.getContext("2d"),
    [tone, amber, ivory] = palette || ["#123e40", "#e8a753", "#fffaf0"];
  const rect = (x, y, w, h, fill, r = 0) => {
    g.fillStyle = fill;
    g.beginPath();
    g.roundRect(x, y, w, h, r);
    g.fill();
  };
  const path = (points, fill, stroke = "#193638", width = 5) => {
    g.beginPath();
    points.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
    if (fill) {
      g.closePath();
      g.fillStyle = fill;
      g.fill();
    }
    if (stroke) {
      g.lineWidth = width;
      g.strokeStyle = stroke;
      g.stroke();
    }
  };
  const oval = (x, y, rx, ry, c) => {
    g.fillStyle = c;
    g.beginPath();
    g.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
    g.fill();
  };
  g.lineJoin = g.lineCap = "round";
  rect(0, 0, 960, 540, "#f7f1df");
  const tall = canvas.height > 540,
    offset = tall ? (canvas.height - 540) / 2 : 0;
  g.save();
  if (tall) {
    rect(0, 0, 960, canvas.height, ivory);
    g.translate(0, offset);
  }
  const right = cast.side === "يمين",
    middle = cast.side === "وسط",
    hostX = middle ? 480 : right ? 812 : 148;
  const focus = cast.shown && !middle ? (right ? 335 : 625) : 480;
  if (mode === "letters" || mode === "sound") {
    rect(0, -offset, 960, canvas.height, tone);
    const heading = mode === "letters" ? "طبقة النص" : card.delivery;
    layer("العنوان",g, heading, [50, 30, 860, 80], 34, amber);
    canvas.dataset.fit = layer("النص",
      g,
      mode === "sound" ? card.text || "وقفة" : caption,
      [60, 120, 840, 285],
      52,
      ivory, mode === "letters" ? cue : undefined,
    );
    layer("المؤثر أو الدخول",g, mode === "sound" ? card.effect : card.entry, [40, 430, 880, 60], 25, ivory);
  } else {
    rect(0, 360, 960, 180 + offset, "#e3d4b5");
    // The stage shows framing, never infers unmentioned people or the reveal.
    for (let j = 0; j < 10; j++) {
      const x = j * 110 - 32,
        top = 215 + ((j * 59) % 110) - offset * 0.39;
      rect(x, top, 98, 366 - top, "#e9dec6", 6);
      for (let y = top + 15; y < 345; y += 39)
        for (let k = 0; k < 3; k++) rect(x + 13 + 26 * k, y, 18, 23, "#f6efdd", 6);
    }
    const anchorY = tall ? 140 - offset * 0.2 : middle ? 212 : 327;
    const guideWidth = /قريبة/.test(card.size) ? 360 : 445;
    g.save();
    g.translate(tall ? 480 : focus, anchorY);
    if (tall) g.scale(1.35, 1.34);
    const anim = ["still", "pan"].includes(cut.motion)
      ? 0
      : cut.level * 0.006 * fraction * (cut.motion === "out" ? -1 : 1);
    if (cut.motion === "pan") g.translate(cut.level * (right ? -1 : 1) * 6 * (fraction - 0.5), 0);
    g.scale(1 + anim, 1 + anim);
    const w = guideWidth / 2,
      h = middle ? 45 : 84;
    for (const sx of [-1, 1])
      for (const sy of [-1, 1])
        path(
          [
            [sx * (w - 30), sy * h],
            [sx * w, sy * h],
            [sx * w, sy * (h - 25)],
          ],
          null,
          tone,
          4,
        );
    layer("الفعل البصري",g, card.focus, [-w + 14, -h + 3, 2 * w - 28, 2 * h - 6], 29);
    g.restore();
    if (cast.shown) {
      g.save();
      if (tall) {
        const scale = 1 + offset / 520;
        g.translate(middle ? 480 : right ? 960 - 150 * scale : 150 * scale, 358 + offset * 0.63);
        g.scale(scale, scale);
      } else g.translate(hostX, middle ? 427 : 345);
      if (right) g.scale(-1, 1);
      if (middle && !tall) g.scale(0.72, 0.72);
      const skin = "#c88657",
        hair = "#253c3b";
      oval(0, 137, 110, 15, "#bca789");
      rect(-62, -11, 124, 149, ivory, 28);
      path(
        [
          [-56, -12],
          [-18, -18],
          [-22, 135],
          [-76, 131],
        ],
        tone,
      );
      path(
        [
          [28, -14],
          [56, -4],
          [65, 131],
          [32, 135],
        ],
        tone,
      );
      oval(6, -57, 61, 70, hair);
      oval(9, -66, 53, 55, skin);
      oval(-44, -55, 10, 14, skin);
      path(
        [
          [-44, -46],
          [-7, -20],
          [54, -37],
          [41, 0],
          [16, 17],
          [-27, 1],
        ],
        hair,
      );
      oval(-7, -66, 5, 7, tone);
      oval(38, -66, 5, 7, tone);
      path(
        [
          [-17, -82],
          [-2, -85],
        ],
        null,
        tone,
      );
      path(
        [
          [30, -85],
          [46, -82],
        ],
        null,
        tone,
      );
      path(
        [
          [9, -34],
          [25, -35],
        ],
        null,
        ivory,
        4,
      );
      oval(2, -111, 60, 34, ivory);
      rect(-61, -124, 125, 29, "#d68942", 10);
      path(
        [
          [-53, -112],
          [-27, -103],
          [0, -115],
          [28, -103],
          [54, -113],
        ],
        null,
        ivory,
        4,
      );
      const lift = /ask|show|warn|raise|point/.test(cast.family) || /رفع|أعلى|سؤال/.test(card.gesture);
      const hand = lift ? [119, -28] : [106, 52];
      path([[50, 22], [78, 61], hand], null, tone, 33);
      path(
        [
          [-57, 23],
          [-72, 84],
          [-12, 86],
        ],
        null,
        tone,
        29,
      );
      oval(-5, 85, 18, 12, skin);
      oval(...hand, 16, 16, skin);
      if (lift) path([hand, [143, -32]], null, skin, 12);
      g.restore();
    }
    canvas.dataset.fit = "true";
    if (caption && mode === "all") {
      const shape = cue?.shape,
        wide = shape === "شريط" || cue?.separate;
      const w = wide ? 924 : tall ? 866 : 696,
        h = wide ? 124 : offset > 300 ? 236 : tall ? 158 : middle ? 124 : 166;
      const x = wide || tall || middle || !cast.shown ? (960 - w) / 2 : right ? 50 : 214;
      const y = cue?.separate ? 468 + offset - h : offset > 300 ? -offset * 0.7 : tall ? -offset + 25 : 18;
      const radius =
        {
          "بيضاوية بيضاء بحد داكن": 75,
          "مستطيلة مستديرة": 19,
          دائرية: h / 2,
          سحابية: 58,
          شريط: 6,
          مفتوحة: 22,
          "إطار مزدوج": 40,
          تأمل: 50,
          تعجب: 2,
          "حوار مزدوج": 28,
        }[shape] ?? 32;
      const framed = shape !== "بدون إطار" && !cue?.separate;
      if (framed && !tall && cast.shown && !middle && !wide && shape !== "مفتوحة") {
        if (shape === "تأمل")
          for (let j = 1; j <= 3; j++)
            oval(right ? 698 + j * 22 : 262 - j * 22, 125 + j * 23, 15 - j * 3, 15 - j * 3, tone);
        else
          path(
            right
              ? [
                  [660, 118],
                  [770, 209],
                  [705, 118],
                ]
              : [
                  [300, 118],
                  [192, 209],
                  [254, 118],
                ],
            ivory,
            tone,
            3,
          );
      }
      if (framed) rect(x - 3, y - 3, w + 6, h + 6, tone, radius);
      if (shape === "سحابية") for (let j = 0; j < 6; j++) oval(x + 96 + 100 * j, y + 21, 53, 31, ivory);
      rect(x, y, w, h, wide ? tone : ivory, radius);
      if (["إطار مزدوج", "حوار مزدوج"].includes(shape)) {
        rect(x + 5, y + 5, w - 10, h - 10, tone, radius - 3);
        rect(x + 8, y + 8, w - 16, h - 16, ivory, radius - 5);
      }
      if (shape === "مفتوحة") rect(x - 4, y + h / 3, w + 8, h / 3, ivory);
      const mx = radius > 45 ? 58 : 24;
      canvas.dataset.fit = layer("النص",
        g,
        caption,
        [x + mx, y + 6, w - 2 * mx, h - 12],
        tall ? 48 : cue?.size || 37,
        wide ? ivory : tone, cue,
      );
    }
    rect(0, 486 + offset, 960, 54, tone);
    layer("الحجم والزاوية",
      g,
      card.size + "  ·  " + card.angle + "  ·  " + card.relation,
      [23, 486 + offset, 914, 50],
      22,
      ivory,
    );
  }
  g.restore();
  canvas.dataset.layerErrors=issues.join("، ");
  canvas.dataset.layersFit=String(issues.length===0);
  rect(0, canvas.height - 6, Math.max(0, 960 * fraction), 6, amber);
}
function saveVtt5(captions) {
  const when = (n) => new Date(n).toISOString().slice(11, 23);
  const raw =
    "WEBVTT\n\n" +
    captions
      .map(
        (c) =>
          when(c.from) +
          " --> " +
          when(c.to) +
          "\n" +
          c.text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;") +
          "\n\n",
      )
      .join("");
  const el = document.createElement("a");
  el.href = URL.createObjectURL(new Blob([raw], { type: "text/vtt;charset=utf-8" }));
  el.download = "A01-preview.vtt";
  el.click();
  setTimeout(() => URL.revokeObjectURL(el.href), 1000);
}
function mountPreview(s) {
  const d = s.info.director,
    boards = d.boards,
    t = d.timeline,
    end = t.total_ms,
    head = $("playhead5"),
    player = $("audio5"),
    plane = $("plane5"),
    play = $("play5");
  const letter = t.lettering ?? t.captions;
  plane.height = d.bible.format.includes("9:16") ? 1707 : d.bible.format.includes("1:1") ? 960 : 540;
  let j = 0,
    at = 0,
    start = 0,
    playing = false,
    frame,
    url,
    duration,
    alive = true,
    fileVersion = 0,
    last = -1;
  head.max = end;
  function draw(ms, force = false) {
    if (!alive) return;
    at = Math.max(0, Math.min(end, Math.round(ms)));
    head.value = at;
    j = boards.findIndex((b) => b.clock[1] > at);
    if (j < 0) j = boards.length - 1;
    const c = boards[j],
      p = d.cast[j],
      cut = t.cuts[j];
    const cue = letter.find((x) => x.board === c.id && x.from <= Math.min(at, end - 1) && at < x.to);
    $("clock5").textContent = (at / 1000).toFixed(2) + " / " + (end / 1000).toFixed(2);
    if (force || last !== j) {
      $("pos5").textContent = c.id + " · " + num(j + 1) + " / " + num(boards.length);
      $("prev5").disabled = j === 0;
      $("next5").disabled = j === boards.length - 1;
      last = j;
    }
    const moments = d.moments?.[c.id];
    const beat = moments?.find((v) => v.from <= Math.min(at,end-1) && Math.min(at,end-1) < v.to);
    // A board-wide focus or sound direction can reveal the solution before the caption.
    // Only paint the active instant. The full director notes remain in the review card.
    const segment = beat ? "اللحظة " + num(moments.indexOf(beat)+1) + " من " + num(moments.length) : "";
    const complete = !beat || beat === moments.at(-1);
    const event = cut.subshots?.[moments?.indexOf(beat)];
    const effectNow = event && event.fx_ms!=null && at>=event.fx_ms;
    const visible = beat ? {
      ...c, focus:beat.visual, text:beat.text, relation:segment, angle:complete ? c.angle : c.id,
      delivery:complete ? c.delivery : (beat.text ? "صوت الحكواتي" : "بلا نطق"),
      effect:event ? (effectNow ? c.effect : "") : complete ? c.effect : "",
      role:complete ? c.role : (event?.size||c.size), size:event?.size||c.size,
    } : c;
    $("role5").textContent = visible.role + " · " + visible.relation;
    $("action5").textContent = beat?.visual || c.action;
    $("performance5").textContent = [
      p.shown ? (complete ? p.side + " · " + p.gesture : p.side) : "خارج الكادر",
      visible.delivery, visible.effect,
    ].filter(Boolean).join(" · ");
    $("caption5").textContent = cue?.text || (c.text && (!beat || beat.text) ? "النص خارج الفقاعة" : "وقفة بصرية");
    paint5(
      plane,
      visible,
      p,
      cut,
      cue?.text || "",
      $("layer5").value,
      event ? Math.max(0,(at-event.motion_ms)/(event.until-event.motion_ms)) : (at - c.clock[0]) / c.duration,
      cue,
      d.bible.preview_palette || d.bible.palette,
    );
    if (plane.dataset.layerErrors) $("performance5").textContent += " · راجع مساحة " + plane.dataset.layerErrors;
    if (plane.dataset.fit === "false") $("caption5").textContent += " · تجاوز السطر حدود الرسم";
  }
  function pause() {
    playing = false;
    player.pause();
    play.textContent = "تشغيل";
    cancelAnimationFrame(frame);
  }
  function loop() {
    if (!playing) return;
    if (!plane.isConnected || $("plan").hidden || document.hidden) {
      pause();
      return;
    }
    draw(duration ? player.currentTime * 1000 : performance.now() - start);
    if (at >= end || player.ended) {
      pause();
      return;
    }
    frame = requestAnimationFrame(loop);
  }
  function jump(ms) {
    pause();
    draw(ms, true);
    if (duration) player.currentTime = at / 1000;
  }
  function run() {
    if (playing || !alive) return;
    playing = true;
    start = performance.now() - at;
    play.textContent = "إيقاف";
    loop();
  }
  play.onclick = async () => {
    if (playing) return pause();
    if (at >= end || player.ended) jump(0);
    if (duration) {
      try {
        await player.play();
      } catch {
        alertText("تعذّر تشغيل التسجيل.");
      }
    } else run();
  };
  player.onplay = run;
  player.onpause = () => {
    if (playing) pause();
  };
  player.onseeked = () => {
    if (!playing && duration) draw(player.currentTime * 1000);
  };
  $("next5").onclick = () => jump(boards[Math.min(boards.length - 1, j + 1)].clock[0]);
  $("prev5").onclick = () => jump(boards[Math.max(0, j - 1)].clock[0]);
  head.oninput = () => jump(Number(head.value));
  $("layer5").onchange = () => draw(at, true);
  $("vtt5").onclick = () => saveVtt5(letter);
  $("vtt5").disabled = !letter.length;
  if ($("marks5")) {
    const reset = () => {
      $("marks5").innerHTML = boards
        .slice(1)
        .map(
          (b, k) =>
            `<label>بداية ${txt(b.id)}<input type="number" min="300" max="${end - 300}" class="mark5" value="${b.clock[0]}"><button type="button" data-mark="${k}">هنا</button></label>`,
        )
        .join("");
      for (const button of $("marks5").querySelectorAll("button"))
        button.onclick = (e) => {
          e.preventDefault();
          document.querySelectorAll(".mark5")[button.dataset.mark].value = at;
        };
    };
    reset();
    $("reset5").onclick = reset;
    $("save5").onclick = () => {
      pause();
      command("retime", {
        boundaries: [0, ...[...document.querySelectorAll(".mark5")].map((el) => Number(el.value)), end],
        origin: duration ? "audio" : "manual",
        audio_ms: duration,
      });
    };
  }
  $("wav5").onchange = async () => {
    const version = ++fileVersion;
    pause();
    duration = 0;
    if (url) URL.revokeObjectURL(url);
    player.removeAttribute("src");
    player.hidden = true;
    player.load();
    $("wave5").hidden = true;
    $("snap7").hidden=true;
    $("measurement5").textContent=$("audioMatch7").textContent="";
    const f = $("wav5").files[0];
    if (!f) return;
    let ac;
    try {
      if (f.size > 64000000) throw Error("الحد ٦٤ ميغابايت");
      ac = new AudioContext();
      const data = await ac.decodeAudioData(await f.arrayBuffer());
      if (!alive || version !== fileVersion) return;
      duration = Math.round(data.duration * 1000);
      url = URL.createObjectURL(f);
      player.src = url;
      player.hidden = false;
      draw(0);
      const samples = data.getChannelData(0),
        g = $("wave5").getContext("2d");
      $("wave5").hidden = false;
      g.fillStyle = "#e7f2ed";
      g.fillRect(0, 0, 960, 92);
      g.fillStyle = "#09574d";
      let peak = 0,
        sum = 0;
      for (let i = 0; i < 960; i++) {
        let top = 0;
        for (
          let q = Math.floor((i * samples.length) / 960);
          q < Math.floor(((i + 1) * samples.length) / 960);
          q++
        ) {
          const v = Math.abs(samples[q]);
          sum += v * v;
          top = Math.max(top, v);
        }
        peak = Math.max(peak, top);
        g.fillRect(i, 46 - 44 * top, 1, Math.max(1, 88 * top));
      }
      const ranges=quietRanges7(samples,data.sampleRate);
      const match=audioMatch7(s.info.creative?.result.rounds||[],duration,ranges);
      if(match.length && peak) {
        $("audioMatch7").textContent="سكتات تقديرية من القناة الأولى، وليست محاذاة للكلمات. " +
          match.map(r=>"الجولة "+num(r.round)+" · فرق المدة "+num(r.delta)+" مللي ثانية · اختلاف مناطق السكوت "+num(r.miss)+" مللي ثانية").join(" / ");
        if($("marks5") && ranges.length && Math.abs(duration-end)<500) {
          $("snap7").hidden=false;
          $("snap7").onclick=()=>{
            const inputs=[...document.querySelectorAll(".mark5")];
            inputs.forEach((el,j)=>{
              const mark=boards[j+1].clock[0], lo=Number(inputs[j-1]?.value||0)+300;
              const hi=Number(inputs[j+1]?.value||end)-300;
              const nearest=ranges.map(r=>Math.round((r.from+r.to)/2))
                .filter(x=>x>=lo && x<=hi && Math.abs(mark-x)<=350)
                .sort((a,b)=>Math.abs(a-mark)-Math.abs(b-mark))[0];
              if(nearest!=null) el.value=nearest;
            });
          };
        }
      }
      const db = (x) => (x ? (20 * Math.log10(x)).toFixed(1) : "−∞");
      $("measurement5").textContent =
        "مدة الصوت " +
        (duration / 1000).toFixed(3) +
        " ث · القناة الأولى · الذروة " +
        db(peak) +
        " dBFS · RMS " +
        db(Math.sqrt(sum / samples.length)) +
        " dBFS" +
        (Math.abs(duration - end) > 500 ? " · عدّل مدة الخطة أولًا لتطابق التسجيل." : "") +
        (peak >= 0.999 ? " · راجع احتمال التشبع." : "") +
        (!peak ? " · لم تُرصد إشارة." : "");
    } catch {
      if (alive && version === fileVersion)
        $("measurement5").textContent = "تعذّرت القراءة. اختر صوتًا متوافقًا حتى ٦٤ ميغابايت.";
    } finally {
      if (ac) await ac.close();
    }
  };
  const clearCompare = d.revision===7 && typeof compareDrawings7==="function" ? compareDrawings7(s.info.creative.result,plane.closest(".preview5").parentElement) : ()=>{};
  disposePreview = () => {
    alive = false;
    clearCompare();
    pause();
    if (url) URL.revokeObjectURL(url);
    player.removeAttribute("src");
    player.load();
  };
  draw(0, true);
  document.fonts.ready.then(() => draw(at, true));
}
