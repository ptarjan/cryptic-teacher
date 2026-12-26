/* The first screen: the #tap-hint line, with the short intro dialog behind a
   link. A first-ever visit is booted and only the first screen is walked: it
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

check(errors.length === 0, "no console errors or exceptions: " + errors.slice(0, 3).join(" | "));
d.stop(); d2.stop();
console.error = realError;
finished = true;
if (fails.length) { console.log(fails.length + " failure(s)"); process.exit(1); }
console.log("all first-screen checks passed");
