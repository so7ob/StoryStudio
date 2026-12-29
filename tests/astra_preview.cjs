// No browser session, network or third-party packages. Inspect text sent to Canvas and the side panel.
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const preview = fs.readFileSync(path.join(__dirname, "../producer/web/preview.js"), "utf8");
const stories = JSON.parse(fs.readFileSync(0, "utf8"));
let checks = 0;
for (const [key, plan] of Object.entries(stories)) {
  const paint = [];
  const ctx = new Proxy({
    measureText: t => ({width: t.length * 9}),
    fillText: t => paint.push(t)
  }, {get: (obj, name) => obj[name] ?? (() => {})});
  const canvas = {width: 960, height: 540, dataset: {}, getContext: () => ctx};
  const ui = {plane5: canvas, audio5: {pause() {}}, layer5: {}, marks5: null};
  const app = {
    $: id => Object.prototype.hasOwnProperty.call(ui, id) ? ui[id] : (ui[id] = {}),
    num: String, document: {fonts: {ready: Promise.resolve()}}, cancelAnimationFrame() {}
  };
  vm.runInNewContext(preview, app);
  app.mountPreview(plan);
  for (const layer of ["all", "letters", "sound", "camera"]) {
    ui.layer5.value = layer;
    for (const beat of Object.values(plan.info.director.moments).flat()) {
      for (const ms of [beat.from, beat.to - 1]) {
        paint.length = 0;
        ui.playhead5.value = ms;
        ui.playhead5.oninput();
        assert.equal(ui.action5.textContent, beat.visual);
        assert.equal(ui.caption5.textContent, beat.text || "وقفة بصرية");
        if (key === "sound" && ms < 14120) {
          const panel = ["role5", "action5", "performance5", "caption5"].map(k => ui[k].textContent);
          assert.doesNotMatch([...paint, ...panel].join(" "), /عصفور|المنقار|العش/);
        }
        checks++;
      }
    }
  }
}
assert.equal(checks, 376);
