/* The smoke test's result cache (tools/ci_cache.js) and its summary
   (tools/smoke_run.js): which puzzles a run takes first, what a failure leaves
   in the cache, when a rare shape counts as lost, and one line per assertion.

   Usage: node tests/test_ci_cache.js */
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { codeFiles, owed, readCaches, taken } = require("../tools/ci_cache.js");
const { grouped, lostShapes, lostToAll, merge, oldestPass } = require("../tools/smoke_run.js");

let failures = 0;
const check = (cond, msg) => { if (!cond) { failures++; console.error("FAIL:", msg); } };

// Passed with this code, passed with older code (long ago, lately), edited since, never seen.
const cache = { shapes: {}, done: { ok: ["h", "code", 9], old: ["h", "was", 2], late: ["h", "was", 8], edited: ["h0", "code", 9] } };
const order = () => owed(cache, [["ok", "h"], ["late", "h"], ["old", "h"], ["edited", "h"], ["new", "h"]], "code").map(([id]) => id).join();
check(order() === "edited,new,old,late", "new and edited puzzles first, then the longest unchecked: " + order());

// What the push changed comes before everything else owed, and past the cap too, up to four times it.
const first = new Set(["late", "old"]);
const mine = owed(cache, [["ok", "h"], ["late", "h"], ["old", "h"], ["edited", "h"], ["new", "h"]], "code", first);
check(mine.map(([id]) => id).join() === "late,old,edited,new", "the push's own puzzles first: " + mine.map(([id]) => id));
check(taken(mine, first, 1).length === 2, "the cap does not put off what the push changed: " + taken(mine, first, 1));
check(taken(mine, new Set(), 1).length === 1, "and holds for the rest");

// A failure puts a passed puzzle back at the front, and a pass settles the rest.
merge(cache, [{ code: "code", passed: [["old", "h"], ["new", "h"]], failed: [{ site: "a.js:1", id: "ok", msg: "m" }], shapes: { rare: false, common: true } }], 20);
check(order() === "ok,edited,late", "a failing puzzle is owed first until it passes: " + order());

// A shape is lost only when every puzzle was checked since anything showed it.
merge(cache, [{ code: "code", passed: [], failed: [], shapes: { rare: false, common: true } }], 30);
check(lostShapes(cache, 19).join() === "", "no shape is lost while a puzzle is still to be checked since it was seen");
check(lostShapes(cache, 25).join() === "rare", "a shape nothing showed since every puzzle was checked is lost: " + lostShapes(cache, 25));

// One runner of two knows its own half's oldest pass alone (25); the other half's (10) says whether the shape can still turn up.
const halves = { done: { a: ["h", "code", 25], b: ["h", "code", 10] }, shapes: { rare: 20 } };
const both2 = (hash = "h") => [["a", "h"], ["b", hash]];
check(lostToAll(halves, [{ oldest: 25 }], true, both2).join() === "", "a shape seen since the other runner's oldest pass is not lost");
halves.done.b[2] = 22;
check(lostToAll(halves, [{ oldest: 25 }], true, both2).join() === "rare", "one not seen since every puzzle's last pass is, whichever runner checked it");
check(lostToAll(halves, [{ oldest: 25 }], true, () => both2("edited")).join() === "" && oldestPass(halves, both2("edited")) === 0,
  "a puzzle edited since its pass has none, so nothing is lost yet");
check(lostToAll({ done: {}, shapes: { rare: 20 } }, [{ oldest: 25 }], false, () => { throw new Error("asked"); }).join() === "rare",
  "a run on one runner asks its own slices alone");

// Two files read as one: the latest word on each puzzle wins.
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ci-cache-"));
const files = ["push", "night"].map((n) => path.join(dir, n));
fs.writeFileSync(files[0], JSON.stringify({ done: { a: ["h", "c", 5], b: ["h", "c", 1] }, shapes: {} }));
fs.writeFileSync(files[1], JSON.stringify({ done: { a: ["", "", 7] }, shapes: {} }));
const both = readCaches([...files, path.join(dir, "missing")]).done;
check(both.a[2] === 7 && both.b[2] === 1, "a later failure outlives an earlier pass in another file");
fs.rmSync(dir, { recursive: true });

// One assertion failing on many puzzles is one line.
const lines = grouped([{ failed: [{ site: "x.js:9", id: "p-1", msg: "one" }, { site: "y.js:2", id: "", msg: "two" }] },
  { failed: [{ site: "x.js:9", id: "p-2", msg: "other" }] }]);
check(lines.length === 2 && lines[0][0] === "x.js:9" && lines[0][1] === 2 && lines[0][2].join() === "p-1,p-2",
  "failures are grouped by assertion: " + JSON.stringify(lines));

// The code key follows the smoke test to the app and its data, and nowhere near Python.
const keyed = [...codeFiles().keys()];
for (const f of ["tools/smoke/links.js", "tools/fake_dom.js", "web/app/app-teach.js", "quotes.js", "index.html", "tools/data/clue_types.json"]) {
  check(keyed.includes(f), `${f} is in the code key, or a pass would outlive a change to it`);
}
check(keyed.every((f) => /\.(js|json|css|html)$/.test(f)), "a Python or shell edit leaves every pass standing");

console.log(failures ? `${failures} failure(s)` : "ok: the smoke test's cache and summary");
process.exit(failures ? 1 : 0);
