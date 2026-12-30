// The shared ground every section stands on: the DOM stub and booted app, the
// assertion counter, and the small helpers that the sections use.
// Part of tools/smoke_test.js (the entry point); see tools/smoke/ for the sections.
"use strict";
const fs = require("fs");
const path = require("path");
const ROOT = require("path").join(__dirname, "..", "..");
// Strip tags until nothing changes, so "<scr<b>ipt" cannot reassemble.
function stripTags(s, rep) {
  let prev;
  s = String(s);
  do { prev = s; s = s.replace(/<[^>]*>/g, rep); } while (s !== prev);
  return s;
}
const pp = require("../puzzle_paths");
const acorn = require("../vendor/acorn.js");

const watchdog = require("./watchdog");
const T = module.exports = {};
T.failures = 0;
// Every failure, for tools/smoke_run.js's summary: where its assertion is, what it
// said, and the puzzle it is about (named in the message, else the last one opened).
T.failed = [];
const fail = T.fail = (site, msg) => {
  T.failures++;
  const loaded = (global.window || {}).CRYPTIC_PUZZLES || {};
  const named = (String(msg).match(/\b[a-z]+[a-z0-9]*-\d+\b/g) || []).find((id) => loaded[id]);
  T.failed.push({ site, msg: String(msg).slice(0, 400), id: named || watchdog.current() });
  console.error("FAIL:", msg);
};
const siteOf = () => (new Error().stack.split("\n").map((l) => /smoke\/(\w+\.js:\d+)/.exec(l))
  .find((m) => m && !m[1].startsWith("harness.js")) || [])[1] || "?";
const CTQuotes = require("../../quotes.js");
// Every linked group an entry leads: its own `group`, then one per further
// answer that starts on the same light (`alsoLeads`).
const groupsOf = (e) => [e.group, ...(e.alsoLeads || []).map((l) => l.group)].filter(Boolean);
// Returns the condition, so a check whose failure would crash the checks after it
// can guard them: a stack trace stops the suite dead and hides every other result.
const assert = (cond, msg) => { watchdog.beat(); if (!cond) fail(siteOf(), msg); return !!cond; };
// The walk says its sentence in exactly ONE node: the caption beside the
// spotlight while there is a hole, the line down in the panel when there is
// not, and the other one is emptied (sayIt in app.js). Read whichever is
// saying it — an assertion pinned to one of the two nodes passes or fails on
// where the sentence happens to be, which is not what any of them are about.
const nuxLine = (reg) => reg["spot-say"].textContent || reg["nux"].textContent;

// The crawlable pages this test reads are generated and not committed, so a
// checkout that has not built them cannot be smoke-tested at all. Stop with the
// command to run rather than an ENOENT stack trace from readFileSync: the path
// alone does not tell anyone that the file is meant to be built, or by what.
const readBuilt = (rel) => {
  const page = builtPage(rel);
  if (page === null) {
    console.error(`FAIL: ${rel} has not been built — run: python3 tools/build_seo_pages.py`);
    process.exit(1);
  }
  return page;
};

// A built page's text, null when there is none. One the push's build carried from the last build may be in that
// build's archive alone (CT_PAGE_ARCHIVE, tools/page_archive.py): a pass through it, seconds, so the build writes the
// ones it knows are opened here.
const builtPage = (rel) => {
  const file = path.join(ROOT, rel);
  if (fs.existsSync(file)) return fs.readFileSync(file, "utf8");
  if (!process.env.CT_PAGE_ARCHIVE) return null;
  const got = require("child_process").spawnSync("tar", ["-xOf", process.env.CT_PAGE_ARCHIVE, "--occurrence=1", rel],
    { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 28 });
  console.log(`(${rel} read from ${process.env.CT_PAGE_ARCHIVE}: exit ${got.status}, ${(got.stdout || "").length} characters)`);
  return got.status === 0 ? got.stdout : null;
};

// The checks that read the built pages go through onPages(name, check), so that tests.yml can run
// them where the pages are built and everything else where they are not: CT_SMOKE_PART=app leaves
// them out, CT_SMOKE_PART=pages runs only the sections up to the last of them and then says they
// all ran (the entry point does both). Unset (the nightly, by hand), nothing is left out.
const PART = T.PART = process.env.CT_SMOKE_PART || "all";
if (!["all", "app", "pages"].includes(PART)) throw new Error(`CT_SMOKE_PART is app or pages, not ${PART}`);
T.pageChecks = [];
// tests.yml starts the pages part while they are still being built, as the app's boot and the index take it 6 s:
// CT_PAGES_READY names the file that is there once they are. What only reads pages, whatever the app does (`any`),
// is left until the first check that cannot be, so that all the waiting is done at one place.
const waiting = [];
const pagesBuilt = () => {
  const ready = process.env.CT_PAGES_READY;
  const began = Date.now();
  while (ready && !fs.existsSync(ready)) { watchdog.beat(); Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 50); }
  if (ready) console.log(`(waited ${((Date.now() - began) / 1000).toFixed(1)} s for the pages, from ${process.uptime().toFixed(1)} s in)`);
};
T.onPages = (name, check, any) => {
  if (PART === "app") return;
  waiting.push([name, check]);
  if (PART === "pages" && any) return;
  if (!T.pageChecks.length) pagesBuilt();
  for (const [each, run] of waiting.splice(0)) {
    run();
    T.pageChecks.push(each);
  }
};

// The DOM stub and the app boot live in tools/fake_dom.js, because
// tools/make_hint_packets.js boots the same app to walk the same hint ladder.
// One stub, so a grader can never mark a rung the app does not actually show.
const { registry, document, storage, docListeners, winListeners, canonicalLink, FakeEl,
        app, appSrc, beacons } = require("../fake_dom.js").boot({ expose: ["tokensOfClue", "enumBreaks", "ladderSteps", "walkCells"] });
// The app's own helpers, imported rather than retyped: a copy is how this file and the page came to disagree about
// what an entry's id or a clue's printed line is.
const { esc: htmlEsc } = require("../../web/app/text.js");
const { cpToIdx, entryId, squareOf } = require("../../web/app/entry.js");
const { clueText, enumHTML } = require("../../web/app/marks.js");
// Which blocks are building blocks and what each shows. Imported, it has no puzzle open, so its rules are the
// cryptic ladder's whatever puzzle the page has (straightLadder).
const APP_BLOCKS = require("../../web/app/blocks.js");
// The line a solver reads: the words curled, then "(enumeration)" — the app's
// enumHTML with its markup taken off, minus the "reconstructed" tag it appends.
const printedClue = (e) => CTQuotes.curl(clueText(e)) + stripTags(
  enumHTML({ clue: Object.assign({}, e.clue, { reconstructed: false }) }), "")
  .replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
// Another tab of this site saving progress. Several tests plant a save rather
// than typing two hundred letters into a grid, and a plant written straight
// into `storage` is a write no browser can perform: the page it happened in
// would have gone through app.js, and a page it did NOT happen in is told by
// the storage event. Writing the value without the event models neither, and
// what it silently tests is whether the app re-reads localStorage on every
// render — which the picker deliberately does not.
const saveFromAnotherTab = (key, value) => {
  if (value === undefined) delete storage[key]; else storage[key] = value;
  (winListeners.storage || []).forEach((fn) => fn({ key, newValue: value === undefined ? null : value }));
};
const EVENTS = require("../../sync/events.js");
// A guess is asked of the clue at the top of the panel and answered in the body
// under it, so "what the panel is showing" spans both elements. Tests that care
// which of the two still name the element; the rest ask the panel.
const panelHTML = () => registry["hint-clue"].innerHTML + registry["hint-body"].innerHTML;
// A right answer now goes straight on to the ladder's next question (Paul
// 10-30: "When you finish a hint ring it should go to the next"). The checks that
// read the finished rung's own state put that question away first. There is no
// "Skip for now", and a step chip that is not open yet is no way to do it: one
// with a question of its own just swaps questions, and one without opens (or
// arms) a rung. The step track is a row of tabs, though, and picking the tab of
// the step just answered brings its note (with the verdict) to the front, the
// question behind it, and spends nothing: that is what a solver would press.
const STEP_TABS = { indicators: "Indicator", definition: "Definition", type: "Clue type",
  blocks: "Pieces", walkthrough: "Solution" };
const dismissNext = () => {
  const body = registry["hint-body"].innerHTML;
  if (!/<div class="hint-pending" role="tabpanel">/.test(body) || !body.includes('class="hint-step guess"')) return;
  const open = registry["hint-track"].children.filter((b) => b.onclick && /\bopen\b/.test(b.className || "")
    && b.getAttribute("aria-selected") !== "true");
  const judged = /id="hint-note-(\w+)"[^>]*>\s*<div class="guess-result/.exec(body);
  const name = judged && STEP_TABS[judged[1].replace(/\d+$/, "")];
  const tab = open.find((b) => name && (b.textContent || "").replace(/^\u2713 /, "") === name) || open[open.length - 1];
  if (tab) tab.onclick();
};
// The words of a clue being asked about that are settled (named already, so no
// longer buttons), in clue order: { i, text }, i counting every word of the clue.
const settledWords = (html) => [...html.matchAll(/<(span|button)\b[^>]*class="(gw[^"]*)"[^>]*>([\s\S]*?)<\/\1>/g)]
  .map((m, i) => ({ i, known: /\bknown\b/.test(m[2]), text: stripTags(m[3], "") }))
  .filter((w) => w.known).map(({ i, text }) => ({ i, text }));
// The pieces a hint panel gives the letters of: `free`, the lines that name no
// words of the clue, and `sold`, whether any other place does. The prompt of the
// question on the table is the ask, not a piece handed over.
const piecesTold = (html) => {
  let free = 0;
  const rest = html
    .replace(/(class="hint-step guess"><span class="step-label">[^<]*<\/span>\s*)<p>[\s\S]*?<\/p>/, "$1")
    .replace(/<li> \u2192 [\s\S]*?<\/li>/g, () => { free++; return ""; });
  return { free, sold: /class="gives"/.test(rest) };
};
// What the page reported since a mark, in order. Sliced rather than read whole:
// the harness opens a great many puzzles over a run, and the rule under test is
// "at most once per puzzle per session", not "at most once ever".
const reported = (mark) => beacons.slice(mark).map((b) => b.body.parts);

// Puzzle ids carry their series ("cryptic-30089"); the picker shows the plain
// number, which is what a person types and what the row says. One conversion,
// used everywhere this test drives the picker.
const numberOf = (id) => (((global.CRYPTIC_INDEX || {}).puzzles || [])
  .find((p) => p.id === id) || { number: id }).number;
// The fixed texts of the hint ladder: what its module (web/app/ladder.js) writes the same on every clue. Read by parsing
// it, so a text counts wherever in the module it stands: every string and template, a template cut at its placeholders
// and rid of its tags. Left out are
//   - a text of one word: "and" cut out of a rung would hide an answer that holds it;
//   - what a function that makes the walkthrough and no other step writes: no earlier rung shows it.
const LADDER_FILE = "web/app/ladder.js";
function ladderTexts(src) {
  const out = new Set();
  const add = (text) => text.replace(/<[^>]*>|&[#\w]+;/g, " ").split("\0").map((t) => t.replace(/\s+/g, " ").trim())
    .filter((t) => /[A-Za-z]\W* \W*[A-Za-z]/.test(t)).forEach((t) => out.add(t));
  const visit = (node, see) => {
    if (!node || typeof node !== "object") return;
    if (Array.isArray(node)) node.forEach((n) => visit(n, see));
    else if (see(node) !== false) Object.values(node).forEach((n) => visit(n, see));
  };
  const walkthroughOnly = (fn) => {
    const keys = new Set();
    visit(fn.body, (n) => { if (n.type === "Property" && n.key.name === "key") keys.add(n.value.value); });
    return keys.size === 1 && keys.has("walkthrough");
  };
  visit(acorn.parse(src, { ecmaVersion: "latest", sourceType: "module" }), (n) => {
    if (n.type === "ImportDeclaration" || (n.type === "FunctionDeclaration" && walkthroughOnly(n))) return false;
    if (n.type === "TemplateLiteral") add(n.quasis.map((q) => q.value.cooked).join("\0"));
    if (n.type === "Literal" && typeof n.value === "string") add(n.value);
  });
  return [...out];
}

// The ladder: the order of site_words.json's steps, which the index carries to the app.
const LADDER = Object.entries(global.CRYPTIC_INDEX.words.steps).map(([key, label]) => ({ key, label }));
assert(LADDER.length === 5, "the ladder has five rungs: " + LADDER.map((r) => r.key).join(", "));

// An annotation's definitions, as clue text; `at` counts code points, so
// cpToIdx turns it into a JS string index.
const defTexts = (a) => ((a && a.definitions) || []).map((d) => d.text);
// A row's number span carries the stored number as data-number, read here
// rather than the printed "No 1,183", which a book or a date-keyed paper prints
// as something else. Quoted, so 1183 cannot match the row of 11830.
const rowHasNumber = (html, num) => html.includes(`data-number="${num}"`);

// An answer's letters in the order typing it straight through fills its squares: the answer's own, but round the squares
// from the top left where the page leaves the solver to find which one the answer starts in (startHidden: Azed's
// Eightsome Reels). The cursor stands there and says nothing of the start, so the solver goes round from it.
const typedOrder = (e) => {
  const at = Object.fromEntries([...e.solution].map((ch, i) => [squareOf(e, i), ch]));
  return app.walkCells(e).map(({ x, y }) => at[x + "," + y]);
};

Object.assign(T, { APP_BLOCKS, CTQuotes, EVENTS, LADDER, ROOT, app, appSrc, assert, beacons, canonicalLink, clueText,
  cpToIdx, defTexts, dismissNext, docListeners, document, entryId, fs, groupsOf, htmlEsc, numberOf,
  builtPage, nuxLine, panelHTML, path, piecesTold, pp, printedClue, readBuilt, registry, reported, rowHasNumber,
  ladderTexts, LADDER_FILE, saveFromAnotherTab, settledWords, storage, stripTags, typedOrder, winListeners });
