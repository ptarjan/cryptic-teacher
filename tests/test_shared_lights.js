/* Two answers of one direction that share squares (a puzzle's sharedLights,
   Genius No 267: INFLUENCING and INGRATE filling a row as INFLUENC[ING]RATE).

     node tests/test_shared_lights.js

   A shared square once belonged to whichever answer was laid last, so
   clicking it, or typing along the first answer into the overlap, jumped to
   the second and highlighted the wrong squares. Now the square keeps the answer
   being worked on, else takes the one starting there, else the earlier one. */
"use strict";
const { boot } = require("../tools/fake_dom.js");
const { plain: check, fails } = require("./_check.js");

const ID = "genius-267", ROW = 13;
// The puzzle is a jigsaw, whose clue list ties no clue to its squares: opened here as an ordinary one.
const d = boot({ query: "?p=" + ID, storage: { "ct:nux": "9" },
                 index: (all) => { delete all.puzzles.concat(all.unlisted || []).find((p) => p.id === ID).tags; } });
const reg = d.registry;
const { cols } = global.window.CRYPTIC_PUZZLES[ID].dimensions;
const row = () => reg["grid"].children.slice(ROW * cols, (ROW + 1) * cols);
// The row's lit squares, "first-last": 29 across runs 0-10, 30 across 8-14.
const lit = () => {
  const xs = row().map((el, x) => (/\b(hl|sel)\b/.test(el.className) ? x : -1)).filter((x) => x >= 0);
  return xs.length && xs.length === xs[xs.length - 1] - xs[0] + 1 ? xs[0] + "-" + xs[xs.length - 1] : xs.join();
};
const pick = (id) => reg["clue-" + id].listeners.click[0]();
const click = (x) => row()[x].listeners.mousedown[0]({ preventDefault() {} });
const key = (k) => d.docListeners["keydown"][0]({ key: k, preventDefault() {}, shiftKey: false, target: reg["kbd"] });

pick("29-across");
check(lit() === "0-10", "29 across off the clue list lights its own squares: " + lit());
[..."INFLUENCI"].forEach(key);
check(lit() === "0-10", "typing along 29 across carries on through the overlap: " + lit());
pick("30-across");
check(lit() === "8-14", "30 across off the clue list keeps the squares it shares: " + lit());
pick("25-down");
click(8);
check(lit() === "8-14", "a click from elsewhere on the square an answer starts in takes that answer: " + lit());
pick("25-down");
click(10);
check(lit() === "0-10", "a click from elsewhere inside the overlap takes the earlier answer: " + lit());
process.exit(fails.length ? 1 : 0);
