/* The first screen: the #tap-hint box, with the short intro dialog behind a
   button and the easier puzzles behind another. A first-ever visit is booted and only the first screen is walked: it
   renders, nothing throws or logs an error, and its actions work (open the
   intro, start from it, type to dismiss the line). Not a second pass of the
   corpus: one fixed puzzle, two boots. */
"use strict";
const fs = require("fs");
const path = require("path");
const ID = "cryptic-30066";
// The boot reads the generated glossary, which git ignores and the fast tier's checkout does not have. Before the
// index, which stamps the page with its hash.
const ROOT = path.join(__dirname, "..");
if (!fs.existsSync(path.join(ROOT, "abbreviations.js")))
  require("child_process").execFileSync("python3", [path.join(ROOT, "tools", "build_abbreviations.py")],
    { stdio: ["ignore", "ignore", "inherit"] });
// An index of that puzzle where there is none (the fast tier): one of the 700 others checked out there was 16 CPU s.
require("../tools/reindex.js").scoped([ID]);
const { boot } = require("../tools/fake_dom.js");

const { plain: check, fails } = require("./_check.js");
const errors = [];
const realError = console.error;
console.error = (...a) => { errors.push(a.join(" ")); realError(...a); };
process.on("uncaughtException", (e) => { errors.push(String((e && e.stack) || e)); });
// An error thrown while this script runs top to bottom ends it here, after the handler above took the error.
let finished = false;
process.on("exit", () => {
  if (finished) return;
  console.log("FAIL the script stopped before its last check: " + (errors.join("\n") || "no error seen"));
  process.exitCode = 1;
});

// First-ever visit: empty storage.
const d = boot({ query: "?p=" + ID });
const reg = d.registry, st = d.storage;
const hidden = (r, id) => r[id].classList.contains("hidden");
const names = (dd) => dd.beacons.map((b) => b.body.parts);

// A page that never has focus is a headless browser, and counts nothing, even
// when its driver sends trusted input.
const dHeadless = boot({ query: "?p=" + ID, unfocused: true });
global.flushTimers(3000);
check(dHeadless.beacons.length === 0, "a page that never has focus sends no beacon: " + names(dHeadless));
dHeadless.stop();
check(st["ct:nux"] === "0", "the first-visit cursor is written: " + st["ct:nux"]);
check(!!reg["grid"] && reg["grid"].children.length > 0, "the grid renders");
check(hidden(reg, "welcome"), "the first screen does not block the grid with the dialog");
check(!hidden(reg, "tap-hint"), "the tap-hint line is shown instead");
check(!!reg["intro-open"] && !!reg["intro-open"].onclick, "the intro link is wired");

reg["intro-open"].onclick();
check(!hidden(reg, "welcome"), "the link opens the short intro dialog");
check(hidden(reg, "tap-hint"), "and the line steps aside while it is open");

reg["welcome-go"].onclick();
check(hidden(reg, "welcome"), "starting closes the dialog");
check(hidden(reg, "tap-hint"), "and the first-screen line does not come back");
check(st["ct:nux"] === "1", "the cursor moves to the ladder line: " + st["ct:nux"]);

// A fresh visit that types before opening the intro: the line goes.
const d2 = boot({ query: "?p=" + ID });
const r2 = d2.registry;
check(!hidden(r2, "tap-hint"), "a fresh visit shows the line again");
for (const f of d2.docListeners["keydown"] || []) {
  try { f({ key: "q", preventDefault() {}, shiftKey: false, target: r2["kbd"] }); } catch (e) { errors.push(String(e)); }
}
check(hidden(r2, "tap-hint"), "typing a letter hides the line");
check(hidden(r2, "welcome"), "and the dialog stays shut");

// The line promises hints only where there are some: a puzzle whose badge says "answers only" says so instead.
const da = boot({ query: "?p=" + ID, expose: ["S", "nuxDraw"] });
const stuck = () => da.registry["tap-stuck"].textContent;
check(stuck() === "Stuck? Every clue has hints.", "a hinted puzzle promises hints: " + stuck());
const { S, nuxDraw } = da.app;
S.meta = { ...S.meta, annotated: false };
S.P = { ...S.P, blog: null };
nuxDraw();
check(stuck() === "This one has no hints yet, but most here do.", "a puzzle with none says so: " + stuck());
da.stop();

// Listed paths all filed one way carry the number alone on the clue card, as printed; the address keeps the A.
const dn = boot({ query: "?p=" + ID, expose: ["S", "renderHintPanel", "tag"] });
const card = () => (/class="entry-tag">([^<]*)</.exec(dn.registry["hint-clue"].innerHTML) || [])[1];
const two = dn.app.S;
check(card() === "1A", "a puzzle of both ways says which: " + card());
two.P = { ...two.P, lightPaths: "line" };
two.entries = two.entries.filter((e) => e.direction === "across");
dn.app.renderHintPanel();
check(card() === "1", "lights all one way are numbered as printed: " + card());
check(dn.app.tag(two.entries[0]) === "1A", "the address is unchanged: " + dn.app.tag(two.entries[0]));
dn.stop();

// The way to an easier puzzle: the picker, with Difficulty already set.
const d3 = boot({ query: "?p=" + ID });
const r3 = d3.registry;
r3["easier-open"].onclick();
check(!hidden(r3, "picker-panel"), "Easier puzzles opens the puzzle list");
check(r3["picker-band"].value === "gentle", "set to the gentle ones: " + r3["picker-band"].value);
d3.stop();

// So does the solver at the bare address, which a first visit reaches by #picker (tests/test_home_page.js).
const d4 = boot({ query: "" });
check(!hidden(d4.registry, "tap-hint"), "a first visit to the solver at the bare address gets the box too");
d4.stop();

// A returning solver sees none of it, on a puzzle or at home.
for (const query of ["?p=" + ID, ""]) {
  const back = boot({ query, storage: { "ct:nux": "null", "ct:last": JSON.stringify(ID),
    "ct:seen": JSON.stringify({ days: 5, last: "2026-01-01" }) } });
  check(hidden(back.registry, "tap-hint") && hidden(back.registry, "welcome"), "a returning solver sees no box: " + query);
  back.stop();
}

// The home page's easy puzzle (&walk=1) opens with the walk begun: no box, no dialog, and a Close beside its sentence.
const dw = boot({ query: "?p=" + ID + "&walk=1" });
const rw = dw.registry;
check(hidden(rw, "tap-hint") && hidden(rw, "welcome"), "from the home page: no box and no dialog");
check(dw.storage["ct:nux"] === "1", "the walk is on its first line: " + dw.storage["ct:nux"]);
rw["spot-close"].onclick();
check(dw.storage["ct:nux"] === "2" && hidden(rw, "spotlight") && hidden(rw, "nux"), "Close ends it for good: " + dw.storage["ct:nux"]);
global.flushTimers(3000);
const steps = (dd) => names(dd).map(String).filter((n) => /^(home|box)-/.test(n)).join(" ");
check(steps(dw) === "home-seen home-easy home-walk", "counted as the home page's: " + steps(dw));
dw.stop();

// Whoever has closed the walk, or was here before it, just gets the puzzle, and is not counted.
for (const nux of ["2", "null"]) {
  const again = boot({ query: "?p=" + ID + "&walk=1", storage: { "ct:nux": nux } });
  global.flushTimers(3000);
  check(again.storage["ct:nux"] === nux && hidden(again.registry, "tap-hint") && hidden(again.registry, "spotlight")
    && steps(again) === "", "the walk does not begin again at " + nux + ": " + steps(again));
  again.stop();
}

// The first-visit box counts its own, each step once however often it is taken.
const db = boot({ query: "?p=" + ID });
db.registry["easier-open"].onclick();
db.registry["easier-open"].onclick();
db.registry["welcome-go"].onclick();
global.flushTimers(3000);
check(steps(db) === "box-seen box-easy box-walk", "counted as the box's: " + steps(db));
db.stop();

check(errors.length === 0, "no console errors or exceptions: " + errors.slice(0, 3).join(" | "));
d.stop(); d2.stop();
console.error = realError;
finished = true;
if (fails.length) { console.log(fails.length + " failure(s)"); process.exit(1); }
console.log("all first-screen checks passed");
