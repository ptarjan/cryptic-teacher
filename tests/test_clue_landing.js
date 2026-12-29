// landing.js marks the clue a search visitor came for on a /puzzles/<id>/
// answers page, which fills in that row's own Try with hints and adds nothing:
// found by Google's text-fragment scroll (fresh navigation from a search
// engine, page already scrolled, no input yet) or by a #12-across anchor, and
// left alone otherwise. Its two beacons are on sync/events.js's list, its
// endpoint is app.js's, and every puzzle page loads it with its id.
//
//     node tests/test_clue_landing.js
"use strict";
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const ROOT = path.resolve(__dirname, "..");
const SRC = fs.readFileSync(path.join(ROOT, "web/landing.js"), "utf8");
const EVENTS = require("../sync/events.js");
const { plain: assert, fails } = require("./_check.js");

// Three clues stacked 300px apart; the viewport is 800 tall.
function run({ referrer = "https://www.google.com/", scrollY = 0, hash = "", navType = "navigate",
               touch = false, internal = false, reader = true, seen = false } = {}) {
  const sent = [], gtagged = [], listeners = {};
  class El {
    constructor(tag, id, top) {
      this.tagName = tag.toUpperCase(); this.id = id || ""; this.children = []; this.attrs = {};
      this.className = ""; this.top = top; this.textContent = ""; this.handlers = {};
    }
    setAttribute(k, v) { this.attrs[k] = String(v); }
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
    appendChild(c) { this.children.push(c); c.parentNode = this; return c; }
    insertBefore(c, ref) {
      const i = ref ? this.children.indexOf(ref) : -1;
      if (i < 0) this.children.push(c); else this.children.splice(i, 0, c);
      return c;
    }
    get firstChild() { return this.children[0]; }
    get nextSibling() { const s = this.parentNode.children; return s[s.indexOf(this) + 1] || null; }
    querySelector(sel) { return sel === "h3" ? this.children[0] : null; }
    addEventListener(t, f) { this.handlers[t] = f; }
    getBoundingClientRect() { return { top: this.top - scrollY, bottom: this.top - scrollY + 250 }; }
    text() { return this.textContent + this.children.map((c) => c.text ? c.text() : c.data).join(""); }
  }
  const arts = ["1-across", "5-across", "3-down"].map((id, i) => {
    const a = new El("article", id, 600 + i * 300);
    a.appendChild(new El("h3")); a.appendChild(new El("p")); a.appendChild(new El("p"));
    a.children.forEach((c) => { c.parentNode = a; });
    return a;
  });
  const main = new El("main"), cta = new El("p"), after = new El("p");
  main.appendChild(cta); main.appendChild(after);
  const script = new El("script"); script.src = "https://example.org/landing.js?v=1"; script.setAttribute("data-p", "everyman-4172");
  const window = {
    scrollY, innerHeight: 800,
    addEventListener: (t, f) => { (listeners[t] = listeners[t] || []).push(f); },
    // reader.js's gate: open, or (reader: false) a page nobody is reading.
    CTReader: { when: (f) => { if (reader) f(); } },
    gtag: (_e, name, opts) => { gtagged.push(name); assert(!opts || opts.transport_type === "beacon", "gtag uses beacon transport"); },
  };
  const document = {
    currentScript: script, referrer, readyState: "complete",
    querySelector: (sel) => (sel === ".s-cta" ? cta : null),
    querySelectorAll: (sel) => (sel === ".s-list article[id]" ? arts : []),
    getElementById: (id) => arts.find((a) => a.id === id) || null,
    createElement: (t) => new El(t),
    createTextNode: (data) => ({ data }),
    addEventListener: (t, f) => { (listeners['doc-' + t] = listeners['doc-' + t] || []).push(f); },
  };
  const sandbox = {
    window, document,
    location: { hash },
    navigator: { sendBeacon: (url, blob) => { sent.push([url, blob.parts.join("")]); return true; } },
    localStorage: { getItem: (k) => ((internal && k === "ct-internal") || (seen && k === "ct:seen") ? "1" : null) },
    performance: { getEntriesByType: () => [{ type: navType }] },
    Blob: class { constructor(parts) { this.parts = parts; } },
    URL, setTimeout: (f) => f(), Infinity, Math, Array, encodeURIComponent, decodeURIComponent,
  };
  if (touch) {
    // the reader's own input arrives before the delayed check
    sandbox.setTimeout = (f) => { (listeners.wheel || []).forEach((g) => g()); f(); };
  }
  new Function(...Object.keys(sandbox), SRC)(...Object.values(sandbox));
  const landed = arts.filter((a) => a.getAttribute("data-landed"));
  const rowClick = () => (listeners["doc-click"] || []).forEach((f) => f({ target: { closest: (sel) => (sel === ".s-list h3 + p > a" ? {} : null) } }));
  return { arts, landed, sent, gtagged, rowClick, top: main.children };
}

// Text fragment from Google: page scrolled so 5-across (900..1150) spans the middle (scrollY 600 -> mid at 1000).
{
  const r = run({ scrollY: 600 });
  assert(r.landed.length === 1 && r.landed[0].id === "5-across", "fragment scroll marks the clue across the viewport middle: " + r.landed.map((a) => a.id));
  assert(r.landed[0] && r.landed[0].className.includes("s-landed"), "the marked clue carries s-landed");
  assert(r.arts.every((a) => a.children.length === 3), "marking adds nothing to the page: the row's own Try with hints is the way in");
  assert(r.sent.length === 1 && r.sent[0][1] === "clue-landed" && /\/e$/.test(r.sent[0][0]), "a landing sends clue-landed: " + JSON.stringify(r.sent));
  assert(r.gtagged.join() === "clue_landed", "and tells GA: " + r.gtagged);
  r.rowClick();
  assert(r.sent.map((s) => s[1]).join() === "clue-landed,clue-hint", "following the landed row's Try with hints sends clue-hint: " + JSON.stringify(r.sent));
}
// Every row's Try with hints beacons clue-hint through one delegated listener, landed or not,
// and GA gets it by beacon transport so the navigation cannot cancel it.
{
  const r = run({ scrollY: 0 });
  r.rowClick();
  assert(r.sent.map((x) => x[1]).join() === "clue-hint", "a row's Try with hints click sends clue-hint without any landing: " + JSON.stringify(r.sent));
  assert(r.gtagged.join() === "clue_hint", "and tells GA: " + r.gtagged);
}
// A #3-down anchor marks that clue whatever the referrer.
{
  const r = run({ referrer: "", hash: "#3-down" });
  assert(r.landed.length === 1 && r.landed[0].id === "3-down", "a per-clue anchor marks its clue");
}
// Left alone: no search referrer, not scrolled, a reload, the reader's own scroll, a junk hash.
for (const [why, opts] of [
  ["arrived from elsewhere", { referrer: "https://example.com/", scrollY: 600 }],
  ["not scrolled (no fragment)", { scrollY: 0 }],
  ["a reload restoring the reader's scroll", { scrollY: 600, navType: "reload" }],
  ["the reader scrolled first", { scrollY: 600, touch: true }],
  ["a hash that is not a clue", { referrer: "", hash: "#main" }],
]) {
  const r = run(opts);
  assert(r.landed.length === 0 && r.sent.length === 0, `nothing marked or sent when ${why}`);
}
// A page nobody is reading (reader.js never passes) is marked but not counted.
{
  const r = run({ scrollY: 600, reader: false });
  assert(r.landed.length === 1 && r.sent.length === 0 && r.gtagged.length === 0, "nothing is sent before reader.js passes");
}
// The owner's own browser is marked but not counted.
{
  const r = run({ scrollY: 600, internal: true });
  assert(r.landed.length === 1 && r.sent.length === 0 && r.gtagged.length === 0, "ct-internal browsers send nothing");
}

// Under the main button: a first visit from outside gets the lesson and easier puzzles, then the find box.
{
  const kinds = (o) => run(o).top.map((e) => e.className).join();
  const r = run();
  assert(kinds() === ",s-new,s-find,", "the links, then the find box, under the button: " + kinds());
  assert(r.top[1].children.filter((c) => c.href).map((a) => a.href).join()
    === "https://example.org/learn/,https://example.org/difficulty/gentle/", "the links lead to the lesson and the gentle puzzles");
  assert(kinds({ seen: true }) === ",s-find,", "someone who has used the solver gets no newcomer links: " + kinds({ seen: true }));
  assert(kinds({ referrer: "https://example.org/", scrollY: 600 }) === ",", "nothing is added above a reader who has scrolled");
}

// The contract: names on the shared list (and, at the end, the same Worker as the app).
for (const n of [...SRC.matchAll(/beacon\("([^"]+)"\)/g)].map((m) => m[1]))
  assert(EVENTS.indexOf(n) >= 0, `landing.js reports "${n}", which is not on sync/events.js's list`);
// Every puzzle page loads it, with its id.
const page = execFileSync("python3", ["-c", `
import build_seo_pages as B
puz = {"id": "everyman-4172", "series": "everyman", "number": 4172, "setter": None, "date": "2026-10-04",
       "name": "x", "entries": [], "dimensions": {"cols": 15, "rows": 15}}
print(B.puzzle_page(puz, None, None, None))
`], { env: { ...process.env, PYTHONPATH: path.join(ROOT, "tools") }, encoding: "utf8" });
assert(/<script src="[^"]*landing\.js\?v=[^"]*" data-p="everyman-4172" defer><\/script>/.test(page),
  "a puzzle page loads stamped landing.js with its id");

// Every clue row on an answer page is headed by the clue's own words (what a
// clue search matches) and carries its own nofollow Try with hints into the
// solver on that clue.
const rows = execFileSync("python3", ["-c", `
import build_seo_pages as B
for n, d, t, a in ((5, "across", "Test clue (4)", "TEST"), (3, "down", "Other clue (3)", "CAT")):
    print(B.clue_html({"number": n, "direction": d, "clue": {"text": t}, "solution": a}, pid="everyman-4172"))
`], { env: { ...process.env, PYTHONPATH: path.join(ROOT, "tools") }, encoding: "utf8" });
for (const ref of ["5A", "3D"])
  assert(new RegExp('<a rel="nofollow" href="[^"]*\\?p=everyman-4172&amp;c=' + ref + '">Try with hints</a></p>').test(rows),
    "clue " + ref + " has its own Try with hints link");
assert(/<article id="5-across"><h3>Test clue \(4\)<\/h3><p><span>5 across<\/span> <a [^>]*>Try with hints<\/a><\/p>.*<details><summary>Reveal answer<\/summary><p><b>TEST<\/b><\/p>/.test(rows),
  "the clue is the row's heading, the number under it, the answer behind Reveal answer: " + rows);

process.exitCode = 1;   // until the last check has run
import("../web/app/count.js").then(({ SYNC_ENDPOINT }) => {
  const [url] = run({ scrollY: 600 }).sent[0];
  assert(url === SYNC_ENDPOINT + "/e", `landing.js posts to the app's SYNC_ENDPOINT: ${url} vs ${SYNC_ENDPOINT}`);
  process.exit(fails.length ? 1 : 0);
});
