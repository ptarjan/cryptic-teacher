/* The hint ledger: one record of what each clue cost, saved with the puzzle.

     node tests/test_hint_ledger.js

   1. missSurvivesReload: a wrong Lock in counts as asking. The step costs its
      one hint at the miss, the miss is in the save, and after a reload the
      score still counts it, "Just tell me" carries no price, and being told
      adds nothing.
   2. crossingLetter: a letter revealed in a square two clues share is one hint
      in the total and counts against both clues: with both clues then solved,
      neither is "with no hints". */
"use strict";
const { boot } = require("../tools/fake_dom.js");

const ID = "timesquick-3468";
const KEY = "ct:" + ID;
const entryId = (e) => e.number + "-" + e.direction;
let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; return !!ok; };

function open(storage) {
  const d = boot({ query: "?p=" + ID, storage: Object.assign({ "ct:nux": "9" }, storage || {}) });
  const reg = d.registry;
  const puz = global.window.CRYPTIC_PUZZLES[ID];
  const score = () => reg["scorebar"].innerHTML;
  const hints = () => Number((/<strong>(\d+)<\/strong> hints?\b/.exec(score()) || [])[1]);
  const save = () => { global.flushTimers(1000); return JSON.parse(d.storage[KEY] || "{}"); };
  return { d, reg, puz, score, hints, save };
}
const find = (t, answer) => t.puz.entries.find((e) => String(e.solution).replace(/[^A-Z]/g, "") === answer);
const squareOf = (e, i) => (e.position.x + (e.direction === "across" ? i : 0)) + ","
  + (e.position.y + (e.direction === "across" ? 0 : i));

// --- 1: missSurvivesReload ---
{
  const t = open();
  const e = find(t, "CHILDISH");
  t.reg["clue-" + entryId(e)].listeners.click[0]();
  const defBtn = () => t.reg["hint-rungs"].children.find((b) => /definition/i.test(b.textContent || "") && !b.disabled);
  if (check(e && defBtn(), "missSurvivesReload: CHILDISH has a Definition question")) {
    defBtn().onclick();
    // Every word of the clue is never the definition.
    const words = (t.reg["hint-body"].innerHTML.match(/id="gw-\d+"/g) || []).length
      + (t.reg["hint-clue"].innerHTML.match(/id="gw-\d+"/g) || []).length;
    for (let i = 0; i < words; i++) if (t.reg["gw-" + i]) t.reg["gw-" + i].onclick();
    t.reg["guess-tell"].onclick();
    check(t.hints() === 1, "missSurvivesReload: the wrong Lock in costs the step's one hint at once: " + t.score());
    const sv = t.save();
    check(JSON.stringify(sv.hintsMissed || {}).includes("definition"),
      "missSurvivesReload: the miss is in the save: " + JSON.stringify(sv.hintsMissed));

    const r = open({ [KEY]: JSON.stringify(sv) });
    check(r.hints() === 1, "missSurvivesReload: after a reload the miss still counts: " + r.score());
    r.reg["clue-" + entryId(e)].listeners.click[0]();
    const again = r.reg["hint-rungs"].children.find((b) => /definition/i.test(b.textContent || "") && !b.disabled);
    if (again) again.onclick();
    const tell = (r.reg["hint-body"].innerHTML.match(/<button id="guess-tell"[^>]*>[^<]*/) || [""])[0];
    check(/Just tell me/.test(tell) && !/1 hint/.test(tell),
      "missSurvivesReload: Just tell me on the missed step carries no price: " + tell);
    if (r.reg["guess-tell"]) r.reg["guess-tell"].onclick();
    check(r.hints() === 1, "missSurvivesReload: being told after the miss adds nothing: " + r.score());
  }
}

// --- 2: crossingLetter ---
{
  const t0 = open();
  const all = t0.puz.entries.filter((e) => e.solution);
  let pair = null;
  for (const a of all.filter((e) => e.direction === "across")) {
    for (const dn of all.filter((e) => e.direction === "down")) {
      for (let i = 0; i < a.length && !pair; i++) {
        for (let j = 0; j < dn.length; j++) if (squareOf(a, i) === squareOf(dn, j)) { pair = { a, dn, sq: squareOf(a, i) }; break; }
      }
      if (pair) break;
    }
    if (pair) break;
  }
  if (check(pair, "crossingLetter: the puzzle has two clues sharing a square")) {
    // Both clues right except the shared square.
    const letters = {};
    [pair.a, pair.dn].forEach((e) => { for (let i = 0; i < e.length; i++) letters[squareOf(e, i)] = e.solution[i]; });
    delete letters[pair.sq];
    const t = open({ [KEY]: JSON.stringify({ letters, letterAt: {}, timing: {}, clearedAt: 0, updated: 1 }) });
    t.reg["clue-" + entryId(pair.a)].listeners.click[0]();
    t.reg["hx-letter"].onclick();
    check(/Solved <strong>2\//.test(t.score()), "crossingLetter: the reveal finishes both clues: " + t.score());
    check(t.hints() === 1, "crossingLetter: one revealed letter is one hint in the total: " + t.score());
    check(/<strong>0<\/strong> with no hints/.test(t.score()),
      "crossingLetter: and it counts against both clues, so neither is clean: " + t.score());
    const sv = t.save();
    check(sv.lettersRevealed && pair.sq in sv.lettersRevealed && Object.keys(sv.lettersRevealed).length === 1,
      "crossingLetter: the save records the square once: " + JSON.stringify(sv.lettersRevealed));
  }
}

console.log(failures ? `${failures} FAILURE(S)` : "all passed");
process.exit(failures ? 1 : 0);
