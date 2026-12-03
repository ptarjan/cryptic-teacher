/* Two answers of one direction that share squares (a puzzle's sharedLights,
   Genius No 267: INFLUENCING and INGRATE filling a row as INFLUENC[ING]RATE).

     node tests/test_shared_lights.js

   A shared square once belonged to whichever answer was laid last, so
   clicking it, or typing along the first answer into the overlap, jumped to
   the second and highlighted the wrong squares. Now the square lists both
   (app-view.js c.shares) and gridEntry's sharedPick keeps the answer being
   worked on, else takes the one starting there, else the earlier one. */
"use strict";
const path = require("path");
const ROOT = path.resolve(__dirname, "..");
const app = require("../tools/app_src").read(ROOT);
let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; };

const src = (app.match(/function sharedPick\(ids, keep, startsHere\) \{[\s\S]*?\n  \}/) || [])[0];
check(!!src, "app.js defines sharedPick");
const sharedPick = new Function(src + "\nreturn sharedPick;")();

// Row 13 of No 267: 29-across INFLUENCING from x 0, 30-across INGRATE from x 8.
const pos = { "29-across": 0, "30-across": 8 };
const at = (x) => (id) => pos[id] === x;
const both = ["29-across", "30-across"];
check(sharedPick(both, "29-across", at(9)) === "29-across", "typing along 29-across carries on through the overlap");
check(sharedPick(both, "30-across", at(9)) === "30-across", "the answer picked off the clue list keeps the shared square");
check(sharedPick(both, "4-down", at(8)) === "30-across", "a click from elsewhere on the square an answer starts in takes that answer");
check(sharedPick(both, null, at(9)) === "29-across", "a click from elsewhere inside the overlap takes the earlier answer");

check(/c\.shares\[e\.direction\] = c\.shares\[e\.direction\] \|\| \[c\[e\.direction\]\]\)\.push\(entryId\(e\)\)/.test(app),
      "a square two answers of one direction cover lists them both, the first laid kept as its own");
check(/if \(all\) id = sharedPick\(all, sharedKeep,/.test(app), "gridEntry asks sharedPick on a shared square");
check(/sharedKeep = e\.vid \? e\.base : entryId\(e\);/.test(app), "picking a clue off the list makes it the answer a shared square keeps");

process.exit(failures ? 1 : 0);
