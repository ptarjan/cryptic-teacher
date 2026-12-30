// A puzzle on the app's own page (index.html) and styles, as a real Chromium lays it out on a phone and on paper, for a test of what a
// page prints:
//
//     const { withPhone } = require("../tools/mobile_browser.js");   // named in the test itself: tools/ci_shards.js, CHROME
//     require("./_shown_page.js").shown(withPhone, { name: puzzle }, { name: async (ev, says, width, media) => { ... } });
//
// `ev` asks the page, where `S` is the app's state, `at(x, y)` a square, `box(el)` its place and `clue(id)` a light's row in the list.
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { read } = require("../tools/css_src.js");
const { dropElements } = require("../tools/strip_html.js");
const { noted: assert, fails } = require("./_check.js");
const ROOT = path.join(__dirname, "..");

const BODY = dropElements(fs.readFileSync(path.join(ROOT, "index.html"), "utf8").replace(/^[\s\S]*?<body[^>]*>/, ""), "script");
const PAGE = `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>${read(ROOT, ["web/shared.css", "web/app.css"])}</style><body>${BODY}`;
const draw = (puzzle) => `(async () => {
  window.CTQuotes = { curl: (s) => s };
  window.CRYPTIC_INDEX = ${JSON.stringify({ puzzles: [], clueTypes: require("../tools/data/clue_types.json"), words: require("../tools/data/site_words.json") })};
  const [{ S }, { buildModel }, { renderGrid }, { renderClues }, { preambleHTML }] = await Promise.all(["state", "model", "grid", "clues", "text"].map((m) => import("/web/app/" + m + ".js")));
  S.P = ${JSON.stringify(puzzle)};
  S.meta = { id: S.P.id };
  S.gridNumbers = true;
  S.cur = { ...S.P.entries[0].position, dir: S.P.entries[0].direction };
  document.getElementById("app").classList.remove("hidden");
  document.getElementById("boot-grid").remove();
  buildModel(); renderGrid(); renderClues();
  const said = document.getElementById("puzzle-preamble");
  said.innerHTML = preambleHTML(S.P);
  said.classList.toggle("hidden", !S.P.preamble);
  window.S = S;
  window.clue = (id) => document.getElementById("clue-" + id);
  window.at = (x, y) => S.cells[y][x].el;
  window.box = (el) => { const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  return true;
})()`;

async function shown(withPhone, puzzles, looks) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "ct-shown-"));
  try {
    fs.writeFileSync(path.join(root, "page.html"), PAGE);
    fs.cpSync(path.join(ROOT, "web", "app"), path.join(root, "web", "app"), { recursive: true });
    const files = new Set(["page.html", ...fs.readdirSync(path.join(ROOT, "web", "app")).map((f) => `web/app/${f}`)]);
    const ran = await withPhone(async ({ ev, until, send, site }) => {
      for (const [where, width, media] of [["phone", 360, "screen"], ["paper", 718, "print"]]) {
        await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 2, mobile: media === "screen" });
        await send("Emulation.setEmulatedMedia", { media });
        for (const [name, look] of Object.entries(looks)) {
          await send("Page.navigate", { url: `${site}/page.html?${name}` });
          assert(await until(`location.search === "?${name}" && document.readyState === "complete" && !!document.getElementById("grid")`), "the page opens");
          await ev(draw(puzzles[name]));
          await look(ev, (what) => `${where}, ${name}: ${what}`, width, media);
        }
      }
    }, { files, root });
    if (ran === false) return;
  } finally { fs.rmSync(root, { recursive: true, force: true }); }
  if (fails.length) { fails.forEach((f) => console.error("FAIL:", f)); process.exit(1); }
  console.log("ok: " + Object.keys(looks).join(", "));
}

module.exports = {
  assert,
  shown: (...args) => shown(...args).catch((e) => { fails.forEach((f) => console.error("FAIL:", f)); console.error(e); process.exit(1); }),
};
