/* The hint ledger: one record of what each clue cost, saved with the puzzle.

     node tests/test_hint_ledger.js

   1. missSurvivesReload: a wrong Lock in counts as asking. The step costs its
      one hint at the miss, the miss is in the save, and after a reload the
      score still counts it, "Just tell me" carries no price, and being told
      adds nothing.
   2. crossingLetter: a letter revealed in a square two clues share is one hint
      in the total and counts against both clues: with both clues then solved,
      neither is "with no hints".
   3. revealCold: Reveal answer from cold costs the Solution plus every step
      and piece the climb to the Solution would buy; the label shows it, the tap
      charges exactly it, and a reload keeps it.
   4. revealPartly: steps already paid for or proved are not charged again, so
      paying one first leaves the total where it was.
   5. revealCap: with two squares left the price is two, however much ladder
      is unbought, and the squares are the charge.
   6. revealHeldMiss: a piece paid by a miss that ends up as the held last
      piece is the Solution's, not charged separately, and Reveal adds just
      the Solution.

   7. lastLetter: Reveal letter is not offered when one blank square is left;
      that letter is the Solution's.
   8. crossingFree: a letter fixed by a complete crossing light is free: not
      offered, not charged, not counted.
   9. pieceFree: likewise a letter fixed by a piece already out.

  10. pieceTyped: a piece typed in place is proved, so its hint opens free
      (label, ledger, Reveal answer); a wrong typed piece costs nothing.

  11. typeShown: once indicators (or Pieces) are up the Clue type is free,
      and after indicators its tab still asks: right, wrong and told all cost 0.

  12. wheelFodder: the Letters wheel opens empty; the right fodder entered is
      confirmed free and proves the pieces the anagram is made from (its
      fodder's blocks, named by the tree), and only those.

  13. promptNoLetters: the Pieces question names the piece's length, never
      its letters.

  14. indicatorUnits: each indicator is a unit of its own: a right Lock in on
      one indicator's words opens just that one free, a miss charges the unit
      asked for once, Reveal answer prices each unopened one, and a reload
      agrees.

   3 to 14 call the ledger's own functions through a hook appended to a copy of
   the app source (the app is one closed scope), so a state the buttons cannot
   reach in one move (pieces unpaid with no question up) can be set and priced. */
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { boot } = require("../tools/fake_dom.js");
const appSrc = require("../tools/app_src");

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
        for (let j = 0; j < dn.length - 1; j++) if (squareOf(a, i) === squareOf(dn, j)) { pair = { a, dn, sq: squareOf(a, i), j }; break; }
      }
      if (pair) break;
    }
    if (pair) break;
  }
  if (check(pair, "crossingLetter: the puzzle has two clues sharing a square")) {
    // Both clues right except the shared square, and the down clue's last
    // square (the Solution's, so Reveal letter leaves it alone).
    const letters = {};
    [pair.a, pair.dn].forEach((e) => { for (let i = 0; i < e.length; i++) letters[squareOf(e, i)] = e.solution[i]; });
    delete letters[pair.sq];
    delete letters[squareOf(pair.dn, pair.dn.length - 1)];
    const t = open({ [KEY]: JSON.stringify({ letters, letterAt: {}, timing: {}, clearedAt: 0, updated: 1 }) });
    t.reg["clue-" + entryId(pair.dn)].listeners.click[0]();
    t.reg["hx-letter"].onclick();
    check(/Solved <strong>1\//.test(t.score()), "crossingLetter: the reveal finishes the across clue: " + t.score());
    check(t.hints() === 1, "crossingLetter: one revealed letter is one hint in the total: " + t.score());
    check(/<strong>0<\/strong> with no hints/.test(t.score()),
      "crossingLetter: and it counts against the clue it finished: " + t.score());
    const sv = t.save();
    check(sv.lettersRevealed && pair.sq in sv.lettersRevealed && Object.keys(sv.lettersRevealed).length === 1,
      "crossingLetter: the save records the square once: " + JSON.stringify(sv.lettersRevealed));
    check(t.reg["hx-letter"].hidden === true,
      "crossingLetter: one blank left in the down clue, so Reveal letter is not offered");
  }
}

// --- 3 to 6: Reveal answer's price ---
const HOOK = `window.__ledger = { byId: S.byId, entryKey, plan: revealPlan, fillHTML, fillAnswer, showHint, earnedRungs,
  payPiece, settlePiece, ladderFor, guessAsk, pieceProved, ringProves, fodderRight, dealWheel, rings, annOf, wheelFodder, pieceSold, ringAnagram, typeOnScreen, giveStep, rungCosts, paidPieces, letterTargets, letterOffered, squareFixed, revealLetter, blockPieces, pieceFree, pieceTaken, lastPiece, refreshAll, saveState };\n`;
const hooked = path.join(os.tmpdir(), "ct-ledger-app-" + process.pid + ".js");
fs.writeFileSync(hooked, appSrc.read(path.join(__dirname, "..")).replace(/\}\)\(\);\n$/, HOOK + "})();\n"));
process.on("exit", () => { try { fs.unlinkSync(hooked); } catch (_) { /* gone */ } });

function openHooked(storage, id) {
  const d = boot({ query: "?p=" + (id || ID), storage: Object.assign({ "ct:nux": "9" }, storage || {}), appPath: hooked });
  const puz = global.window.CRYPTIC_PUZZLES[id || ID];
  const L = global.window.__ledger;
  const score = () => d.registry["scorebar"].innerHTML;
  const hints = () => Number((/<strong>(\d+)<\/strong> hints?\b/.exec(score()) || [])[1]);
  const save = () => { global.flushTimers(1000); return JSON.parse(d.storage[KEY] || "{}"); };
  const entry = (answer) => { const e = find({ puz }, answer); return { e, key: entryId(e), ent: L.byId[entryId(e)] }; };
  // The clue is the one worked on, as it is when its buttons are tapped.
  const select = (c) => d.registry["clue-" + c.key].listeners.click[0]();
  const label = (c) => (/<button id="hx-entry"[^>]*>([^<]*)<\/button>/.exec(L.fillHTML(c.ent)) || [])[1];
  return { d, L, puz, score, hints, save, entry, select, label };
}
// The bill for the climb to the Solution from nothing, worked out from the
// clue's own ladder and pieces rather than from the ledger under test: one per
// step but the Solution (the Clue type is on screen once Pieces or a spotting
// step is open), one per piece with a question but the one held back, plus the
// Solution.
function climbBill(t, c) {
  const keys = t.L.ladderFor(c.ent).map((s) => s.key);
  const steps = keys.filter((k) => k !== "walkthrough" && k !== "blocks"
    && !(k === "type" && keys.some((o) => o === "blocks" || o === "definition" || o === "indicators")));
  const asks = t.L.blockPieces(c.ent).filter((_, i) => !t.L.pieceFree(c.ent, i)).length;
  return { keys, steps, asks, price: 1 + steps.length + Math.max(0, asks - 1) };
}
const hintWord = (n) => n + (n === 1 ? " hint" : " hints");

// --- 3: revealCold ---
{
  const t = openHooked();
  const c = t.entry("CHILDISH");
  const bill = climbBill(t, c);
  check(bill.asks === 3, "revealCold: CHILDISH sells CHI, L and DISH, one held back: " + bill.asks);
  t.select(c);
  const plan = t.L.plan(c.ent);
  check(plan.price === bill.price && !plan.byLetters,
    `revealCold: the price is the climb's bill, ${bill.price}: ${plan.price}`);
  check(t.label(c) === "Reveal answer \u00b7 " + hintWord(bill.price), "revealCold: the button shows it before the tap: " + t.label(c));
  check(t.hints() === 0, "revealCold: nothing charged before the tap: " + t.score());
  t.L.fillAnswer();
  check(t.hints() === bill.price, `revealCold: the tap charges exactly the price (${bill.price}): ${t.score()}`);
  const sv = t.save();
  check((sv.piecesPaid[t.L.entryKey(c.ent)] || []).length === bill.asks - 1,
    "revealCold: the pieces on sale are paid in the save: " + JSON.stringify(sv.piecesPaid));
  const r = openHooked({ [KEY]: JSON.stringify(sv) });
  check(r.hints() === bill.price, "revealCold: after a reload the price is still charged, once: " + r.score());
  check(t.L.plan(c.ent).price === 0 && /^Reveal answer$/.test(t.label(c)),
    "revealCold: a revealed clue offers it free: " + t.label(c));
}

// --- 4: revealPartly ---
{
  const t = openHooked();
  const c = t.entry("CHILDISH");
  const bill = climbBill(t, c);
  t.select(c);
  const first = bill.steps[0];
  // The first step paid for: on screen and not worked out.
  t.L.showHint(c.ent, first);
  t.L.refreshAll();
  check(t.hints() === 1, "revealPartly: a step shown unproved is one hint: " + t.score());
  check(t.L.plan(c.ent).price === bill.price - 1,
    `revealPartly: Reveal no longer charges it (${bill.price} -> ${t.L.plan(c.ent).price})`);
  // A second step worked out: proved, so free whatever else.
  const second = bill.steps.find((k) => k !== first && k !== "type");
  if (second) {
    t.L.showHint(c.ent, second);
    t.L.earnedRungs(c.ent).push(second);
    t.L.refreshAll();
    check(t.hints() === 1, "revealPartly: a step worked out costs nothing: " + t.score());
    check(t.L.plan(c.ent).price === bill.price - 2,
      `revealPartly: and Reveal does not charge it either (${t.L.plan(c.ent).price})`);
  }
  const before = t.hints(), price = t.L.plan(c.ent).price;
  t.L.fillAnswer();
  const proved = second ? 1 : 0;
  check(t.hints() === before + price && t.hints() === bill.price - proved,
    `revealPartly: each unit is paid once between the steps and the tap, a proved one not at all (${t.hints()} of ${bill.price})`);
}

// --- 5: revealCap ---
{
  const c0 = openHooked().entry("CHILDISH");
  // The first and last squares blank: a piece typed in place is proved and
  // costs nothing, so leaving CHI and DISH unfinished keeps the climb dearer
  // than the two squares.
  const letters = {};
  for (let i = 1; i < c0.e.length - 1; i++) letters[squareOf(c0.e, i)] = c0.e.solution[i];
  const blanks = [0, c0.e.length - 1].map((i) => squareOf(c0.e, i));
  const t = openHooked({ [KEY]: JSON.stringify({ letters, letterAt: {}, timing: {}, clearedAt: 0, updated: 1 }) });
  const c = t.entry("CHILDISH");
  const bill = climbBill(t, c);
  t.select(c);
  const plan = t.L.plan(c.ent);
  check(bill.price > 2 && plan.price === 2 && plan.byLetters,
    `revealCap: two empty squares cap a ${bill.price}-hint reveal at 2: ${plan.price}`);
  check(t.label(c) === "Reveal answer \u00b7 2 hints", "revealCap: the button shows the capped price: " + t.label(c));
  t.L.fillAnswer();
  check(t.hints() === 2, "revealCap: the tap charges the two squares: " + t.score());
  const sv = t.save();
  check(JSON.stringify(Object.keys(sv.lettersRevealed || {}).sort()) === JSON.stringify(blanks.slice().sort()),
    "revealCap: the squares revealed are the charge: " + JSON.stringify(sv.lettersRevealed));
  check(!Object.values(sv.piecesPaid || {}).some((l) => l.length) && !Object.values(sv.hintsBought || {}).some((l) => l.length),
    "revealCap: no step or piece is charged on top");
  const r = openHooked({ [KEY]: JSON.stringify(sv) });
  check(r.hints() === 2, "revealCap: after a reload it is still two: " + r.score());
}

// --- 6: revealHeldMiss ---
{
  const t = openHooked();
  const c = t.entry("CHILDISH");
  t.select(c);
  const bill = climbBill(t, c);
  // Every step proved, so the pieces are all that is left to price.
  bill.keys.filter((k) => k !== "walkthrough" && k !== "blocks").forEach((k) => {
    t.L.showHint(c.ent, k); t.L.earnedRungs(c.ent).push(k);
  });
  // CHI told (paid, taken); L missed (paid, not taken); DISH taken free by
  // pointing. L is then the one piece left, so it is the Solution's.
  t.L.payPiece(c.ent, 0); t.L.settlePiece(c.ent, 0);
  t.L.payPiece(c.ent, 1);
  t.L.settlePiece(c.ent, 2);
  t.L.refreshAll();
  check(t.L.lastPiece(c.ent) === 1, "revealHeldMiss: L is the piece held for the Solution: " + t.L.lastPiece(c.ent));
  check(t.hints() === 1, "revealHeldMiss: its miss is not charged separately (only CHI): " + t.score());
  check(t.L.plan(c.ent).price === 1 && t.label(c) === "Reveal answer \u00b7 1 hint",
    "revealHeldMiss: Reveal is just the Solution: " + t.label(c));
  t.L.fillAnswer();
  check(t.hints() === 2, "revealHeldMiss: CHI and the Solution: " + t.score());
}

// --- 7: lastLetter ---
{
  const c0 = openHooked().entry("CHILDISH");
  const fill = (n) => { const l = {}; for (let i = 0; i < c0.e.length; i++) if (i !== n) l[squareOf(c0.e, i)] = c0.e.solution[i]; return l; };
  const start = (letters) => openHooked({ [KEY]: JSON.stringify({ letters, letterAt: {}, timing: {}, clearedAt: 0, updated: 1 }) });
  const one = start(fill(4));
  const c1 = one.entry("CHILDISH");
  one.select(c1);
  check(!one.L.letterOffered(c1.ent) && one.L.letterTargets(c1.ent).length === 0,
    "lastLetter: one blank square left, so Reveal letter is not offered (it is the Solution's)");
  one.L.revealLetter();
  check(one.hints() === 0, "lastLetter: and a stray call charges nothing: " + one.score());
  const l = fill(4); delete l[squareOf(c0.e, 6)];
  const two = start(l);
  const c2 = two.entry("CHILDISH");
  two.select(c2);
  check(two.L.letterOffered(c2.ent), "lastLetter: two blanks, Reveal letter is offered");
  two.L.revealLetter();
  check(two.hints() === 1 && !two.L.letterOffered(c2.ent), "lastLetter: one hint, then the last blank is the Solution's: " + two.score());
}

// --- 8: crossingFree ---
{
  const t0 = openHooked();
  const c0 = t0.entry("CHILDISH");
  let g = null, at = -1;
  for (const o of t0.puz.entries) {
    if (!o.solution || o === c0.e || o.direction === c0.e.direction) continue;
    for (let i = 0; i < c0.e.length; i++) for (let j = 0; j < o.length; j++) if (!g && squareOf(c0.e, i) === squareOf(o, j)) { g = o; at = i; }
  }
  if (check(g, "crossingFree: CHILDISH has a crossing light")) {
    const letters = {};
    for (let i = 0; i < g.length; i++) letters[squareOf(g, i)] = g.solution[i];
    const t = openHooked({ [KEY]: JSON.stringify({ letters, letterAt: {}, timing: {}, clearedAt: 0, updated: 1 }) });
    const c = t.entry("CHILDISH");
    t.select(c);
    const sq = squareOf(c.e, at);
    check(t.L.squareFixed(c.ent, at), "crossingFree: a letter fixed by a complete crossing light is free");
    check(!t.L.letterTargets(c.ent).includes(at), "crossingFree: Reveal letter never offers it");
    check(!t.L.plan(c.ent).squares.includes(sq), "crossingFree: Reveal answer's letter count leaves it out");
    let n = 0;
    while (t.L.letterOffered(c.ent) && n++ < 20) t.L.revealLetter();
    const sv = t.save();
    check(!(sq in (sv.lettersRevealed || {})) && t.hints() === Object.keys(sv.lettersRevealed || {}).length && t.hints() === c.e.length - 2,
      `crossingFree: only the other letters but the last are charged, not the shared one (${t.hints()}): ` + JSON.stringify(sv.lettersRevealed));
  }
}

// --- 9: pieceFree ---
{
  const t = openHooked();
  const c = t.entry("CHILDISH");
  t.select(c);
  t.L.payPiece(c.ent, 0); t.L.settlePiece(c.ent, 0);
  t.L.refreshAll();
  check([0, 1, 2].every((i) => t.L.squareFixed(c.ent, i)) && !t.L.squareFixed(c.ent, 3),
    "pieceFree: the letters of a piece already out (CHI) are fixed, the rest are not");
  const targets = t.L.letterTargets(c.ent);
  check(targets.length === c.e.length - 3 && targets.every((i) => i >= 3),
    "pieceFree: Reveal letter offers only the other squares: " + JSON.stringify(targets));
  check(t.L.plan(c.ent).squares.length === c.e.length - 3, "pieceFree: Reveal answer's cap counts only those");
  t.L.revealLetter();
  const sv = t.save();
  check(!(squareOf(c.e, 0) in (sv.lettersRevealed || {})) && t.hints() === 2,
    "pieceFree: a revealed letter is charged once beside the piece: " + t.score());
}

// --- 10: pieceTyped ---
{
  const c0 = openHooked().entry("CHILDISH");
  const typed = (word) => {
    const l = {};
    word.split("").forEach((ch, i) => { l[squareOf(c0.e, i)] = ch; });
    return openHooked({ [KEY]: JSON.stringify({ letters: l, letterAt: {}, timing: {}, clearedAt: 0, updated: 1 }) });
  };
  const cold = openHooked();
  const cc = cold.entry("CHILDISH");
  cold.select(cc);
  check(!cold.L.pieceProved(cc.ent, 0) && cold.L.rungCosts(cc.ent, "blocks", false, 0),
    "pieceTyped: with nothing typed, piece CHI is a hint");
  const coldPrice = cold.L.plan(cc.ent).price;

  const t = typed("CHI");
  const c = t.entry("CHILDISH");
  t.select(c);
  check(t.L.pieceProved(c.ent, 0) && !t.L.rungCosts(c.ent, "blocks", false, 0),
    "pieceTyped: CHI typed in place proves the piece, so its Pieces hint is free");
  check(t.L.plan(c.ent).price === coldPrice - 1,
    `pieceTyped: and Reveal answer does not charge it (${coldPrice} -> ${t.L.plan(c.ent).price})`);
  t.L.payPiece(c.ent, 0); t.L.settlePiece(c.ent, 0);
  t.L.refreshAll();
  check(t.L.paidPieces(c.ent).length === 0 && t.hints() === 0,
    "pieceTyped: opening it records it as shown, not paid: " + t.score());
  const sv = t.save();
  check(openHooked({ [KEY]: JSON.stringify(sv) }).hints() === 0, "pieceTyped: after a reload it is still free");

  const w = typed("CHX");
  const cw = w.entry("CHILDISH");
  w.select(cw);
  check(!w.L.pieceProved(cw.ent, 0) && w.L.rungCosts(cw.ent, "blocks", false, 0) && w.hints() === 0,
    "pieceTyped: a wrong typed piece is no proof and costs nothing by itself: " + w.score());
}

// --- 11: typeShown ---
{
  const t = openHooked();
  const ent = Object.keys(t.L.byId).map((k) => t.L.byId[k])
    .find((x) => { const k = t.L.ladderFor(x).map((s) => s.key); return k.includes("indicators") && k.includes("type"); });
  if (check(ent, "typeShown: some clue has an indicators step and a type step")) {
    const c = { ent, key: entryId(ent) };
    t.select(c);
    check(t.L.rungCosts(ent, "type", false) && !t.L.typeOnScreen(ent), "typeShown: cold, the Clue type is a hint");
    const before = t.L.plan(ent).price;
    t.L.showHint(ent, "indicators");
    t.L.earnedRungs(ent).push("indicators");
    t.L.refreshAll();
    check(t.hints() === 0 && t.L.typeOnScreen(ent), "typeShown: indicators worked out put the family on screen, free: " + t.score());
    check(!t.L.rungCosts(ent, "type", false) && !t.L.rungCosts(ent, "type", true),
      "typeShown: so the Clue type opens free (label)");
    check(!t.L.plan(ent).steps.includes("type"), "typeShown: and Reveal answer does not charge it");
    t.L.giveStep(ent, "type");
    t.L.showHint(ent, "type");
    t.L.refreshAll();
    check(t.hints() === 0, "typeShown: opening it adds nothing (recorded shown, not paid): " + t.score());
    const sv = t.save();
    check(openHooked({ [KEY]: JSON.stringify(sv) }).hints() === 0, "typeShown: and a reload agrees");
    check(before >= 1, "typeShown: sanity, Reveal had a price before");
  }
}

// The Clue type tab after the indicators: a question, not the answer, and free
// whichever way it goes. Once Pieces has named the mechanism there is no question.
{
  const start = () => {
    const t = openHooked();
    const ent = Object.keys(t.L.byId).map((k) => t.L.byId[k])
      .find((x) => { const k = t.L.ladderFor(x).map((s) => s.key); return k.includes("indicators") && k.includes("blocks") && t.L.guessAsk(x, "type", 0); });
    t.select({ key: entryId(ent) });
    t.L.showHint(ent, "indicators");
    t.L.earnedRungs(ent).push("indicators");
    t.L.refreshAll();
    const tab = () => t.d.registry["hint-track"].children.find((b) => /Clue type/.test(b.textContent || ""));
    const body = () => t.d.registry["hint-body"].innerHTML;
    const ask = t.L.guessAsk(ent, "type", 0);
    check(!/guess-choices/.test(body()), "typeAsked: the free Clue type is not put in front unasked");
    tab().onclick();
    check(/guess-choices/.test(body()) && !/\bopen\b/.test(tab().className), "typeAsked: its tab asks before it tells");
    check(/id="guess-tell"[^>]*>Just tell me</.test(body()), "typeAsked: and Just tell me carries no price");
    const pick = (right) => t.d.registry["gc-" + ask.choices.findIndex((c) => ask.answers.includes(c) === right)].onclick();
    const opened = () => /\bopen\b/.test(tab().className);
    const free = (what) => {
      check(t.hints() === 0, `typeAsked: ${what} costs nothing: ` + t.score());
      check(openHooked({ [KEY]: JSON.stringify(t.save()) }).hints() === 0, `typeAsked: ${what}, and a reload agrees`);
    };
    return { t, ent, tab, body, pick, opened, free };
  };
  let s = start();
  s.pick(true);
  check(s.opened() && /\bworked\b/.test(s.tab().className), "typeAsked: a right family opens it as worked out");
  s.free("right");
  s = start();
  s.pick(false);
  check(!s.opened() && /Not quite/.test(s.body()), "typeAsked: a wrong family keeps the question up");
  check(s.t.hints() === 0, "typeAsked: a wrong family costs nothing: " + s.t.score());
  s.pick(true);
  check(s.opened() && !/\bworked\b/.test(s.tab().className), "typeAsked: right after a miss opens it, not as worked out");
  s.free("wrong then right");
  s = start();
  s.t.d.registry["guess-tell"].onclick();
  check(s.opened(), "typeAsked: Just tell me opens it");
  s.free("told");
  s = start();
  s.t.L.showHint(s.ent, "blocks");
  check(s.t.L.guessAsk(s.ent, "type", 0) === null, "typeAsked: no question once Pieces has named the mechanism");
}

// --- 12: wheelFodder ---
{
  const t = openHooked();
  const L = t.L;
  const bare = (x) => String(x || "").toUpperCase().replace(/[^A-Z]/g, "");
  {
    // An accented letter is its plain letter, as in tools/validate_base.letters: the whole-answer anagram is found.
    const g = { fodder: "CAFÉ", gives: "FACE" }, h = { fodder: "ABC", gives: "CAB" };
    check(L.ringAnagram({ answer: "XXXX", assembly: { anagrams: [h, g] } }) === g, "ringAnagram: CAFÉ is four letters, the longer fodder");
  }
  const all = Object.keys(L.byId).map((k) => L.byId[k]);
  const whole = all.find((x) => x.solution && L.wheelFodder(L.annOf(x)));
  if (check(whole, "wheelFodder: some clue is a whole-answer anagram with a wheel")) {
    L.dealWheel(whole, L.annOf(whole));
    const r = L.rings[L.entryKey(whole)];
    check(r && r.letters.length === 0 && r.order.length === 0, "wheelFodder: the wheel opens empty, nothing dealt");
    const fodder = bare(L.ringAnagram(L.annOf(whole)).fodder);
    r.letters = fodder.slice(0, -1).split("");
    check(!L.fodderRight(whole), "wheelFodder: part of the fodder is not confirmed");
    r.letters = fodder.split("").reverse();
    check(L.fodderRight(whole), "wheelFodder: the right fodder, in any order, is confirmed");
    r.letters = (fodder.slice(0, -1) + (fodder.slice(-1) === "Z" ? "Q" : "Z")).split("");
    check(!L.fodderRight(whole), "wheelFodder: a wrong set is not confirmed, and costs nothing: " + t.hints());
  }
  // A part-anagram's piece: the right fodder on the wheel proves it, free.
  // The pieces an anagram is made from are the ones its `blocks` name (the
  // tree's blocks under it), so the piece is the fodder, never the shuffle.
  // Only a piece on sale can show it. One whose fodder the clue prints is free
  // already (BLOWFISH's BLOW, from "bowl"), and the piece that would complete
  // the answer is never sold, so this is asked of timesquick-3233, whose GAMUT
  // is G + A + MUT, MUT the shuffle of TUM ("stomach"): TUM is not printed,
  // and G and TUM both ask a question, so TUM is on sale from the start. Its
  // letters are not MUT's, so a match on letters would never prove it.
  const fodderPiece = (L, x) => {
    const a = L.annOf(x), g = a && L.ringAnagram(a);
    return g ? L.blockPieces(x).findIndex((b, k) => (g.blocks || []).some((i) => a.blocks[i] === b) && L.pieceSold(x, k)) : -1;
  };
  ((L) => {
    const all = Object.keys(L.byId).map((k) => L.byId[k]);
    const part = all.find((x) => x.solution === "GAMUT");
    const k = part ? fodderPiece(L, part) : -1;
    if (check(k >= 0, "wheelFodder: GAMUT sells its anagram's piece")) {
      const g = L.ringAnagram(L.annOf(part)), b = L.blockPieces(part)[k];
      check(bare(b.gives) === bare(g.fodder) && bare(b.gives) !== bare(g.gives),
        "wheelFodder: the piece is the fodder (" + b.gives + "), not the shuffle (" + g.gives + ")");
      check(!L.pieceProved(part, k) && L.rungCosts(part, "blocks", false, k), "wheelFodder: with nothing on the wheel the piece is a hint");
      L.rings[L.entryKey(part)] = { key: L.entryKey(part), letters: bare(g.fodder).split("").reverse(), forbidden: [], order: [], struck: {} };
      check(L.ringProves(part, k) && !L.rungCosts(part, "blocks", false, k),
        "wheelFodder: the right fodder on the wheel proves the piece: it opens free");
      L.payPiece(part, k);
      check(L.paidPieces(part).length === 0, "wheelFodder: recorded shown, not paid");
    }
  })(openHooked({}, "timesquick-3233").L);
  // cryptic-25749's SUPER-DUPER is S + UPER + D + UPER: "pure" shuffled, and
  // "likewise" a block of its own that gives the same UPER. The anagram is made
  // from "pure", which the clue prints, so that piece is free already; the
  // "likewise" piece has the shuffle's letters but is no fodder of it, so the
  // wheel holding PURE does not prove it and it stays a hint.
  ((L) => {
    const all = Object.keys(L.byId).map((k) => L.byId[k]);
    const sd = all.find((x) => bare(x.solution) === "SUPERDUPER");
    if (check(sd, "wheelFodder: cryptic-25749 has SUPER-DUPER")) {
      const a = L.annOf(sd), g = L.ringAnagram(a), pieces = L.blockPieces(sd);
      const feeds = pieces.map((b, k) => k).filter((k) => (g.blocks || []).some((i) => a.blocks[i] === pieces[k]));
      check(feeds.length === 1 && bare(pieces[feeds[0]].gives) === "PURE" && L.pieceFree(sd, feeds[0]),
        "wheelFodder: SUPER-DUPER's anagram is made from the printed PURE, free already");
      const like = pieces.findIndex((b) => /likewise/i.test(b.clueFragment || ""));
      L.rings[L.entryKey(sd)] = { key: L.entryKey(sd), letters: "PURE".split(""), forbidden: [], order: [], struck: {} };
      check(like >= 0 && L.fodderRight(sd) && !L.ringProves(sd, like) && L.pieceSold(sd, like)
        && L.rungCosts(sd, "blocks", false, like),
        "wheelFodder: the 'likewise' UPER is no fodder: PURE on the wheel leaves it a hint");
    }
  })(openHooked({}, "cryptic-25749").L);
}

// --- 13: promptNoLetters ---
{
  const t = openHooked();
  const L = t.L;
  let asked = 0, leaked = 0;
  Object.keys(L.byId).forEach((k) => {
    const e = L.byId[k];
    L.blockPieces(e).forEach((b, i) => {
      if (!L.pieceSold(e, i)) return;
      const a = L.guessAsk(e, "blocks", i);
      if (!a) return;
      asked++;
      if (/class="gives"/.test(a.prompt) || !/\d+-letter piece/.test(a.prompt)) leaked++;
    });
  });
  check(asked > 0 && leaked === 0,
    `promptNoLetters: no Pieces prompt spells its piece, only its shape (${asked} asked, ${leaked} leaking)`);
}

// --- 14: indicatorUnits ---
{
  // HEY: "Finally" (letter selection) and "raised" (reversal) are two indicators.
  const t = openHooked();
  const L = t.L;
  const c = t.entry("HEY");
  const unit = (key) => {
    const a = L.guessAsk(c.ent, "indicators", 0);
    const k = a ? a.units.indexOf(key) : -1;
    return k >= 0 ? a.spans[k] : null;
  };
  const keys = L.ladderFor(c.ent).map((s) => s.key);
  check(keys.includes("indicators") && keys.includes("indicators2") && keys.length === new Set(keys).size,
    "indicatorUnits: two indicators are two steps: " + keys);
  t.select(c);
  const before = L.plan(c.ent);
  check(before.steps.includes("indicators") && before.steps.includes("indicators2"),
    "indicatorUnits: Reveal answer prices each indicator: " + before.steps);
  const rungBtns = () => t.d.registry["hint-rungs"].children.filter((b) => /indicator/i.test(b.textContent || "") && b.onclick);
  check(rungBtns().length === 1, "indicatorUnits: the row never says how many indicators there are: " + rungBtns().length);
  const pick = (idx) => idx.forEach((x) => t.d.registry["gw-" + x].onclick());
  rungBtns()[0].onclick();
  const second = unit("indicators2");
  if (check(second && unit("indicators"), "indicatorUnits: the question names both indicators' words")) {
    pick(second);
    t.d.registry["guess-tell"].onclick();
    check(t.hints() === 0, "indicatorUnits: a right Lock in on one indicator is free: " + t.score());
    const sv = t.save();
    const key = L.entryKey(c.ent);
    check((sv.hintsShown[key] || []).includes("indicators2") && !(sv.hintsShown[key] || []).includes("indicators"),
      "indicatorUnits: only that indicator is open: " + JSON.stringify(sv.hintsShown[key]));
    check((sv.hintsEarned[key] || []).includes("indicators2"), "indicatorUnits: and worked out");
    // One chip however many indicators: it asks for the next, marked as having
    // more to find, and the question lists the one found above it.
    const indChips = () => t.d.registry["hint-track"].children.filter((b) => /indicator/i.test(b.textContent || ""));
    const chip = indChips();
    check(chip.length === 1 && /\bavail\b/.test(chip[0].className) && /\bmore\b/.test(chip[0].className)
      && !/\u2713/.test(chip[0].textContent),
      "indicatorUnits: one Indicator chip, asking for the next: " + chip.map((b) => b.className + "|" + b.textContent));
    check(/class="ind-found"/.test(t.d.registry["hint-body"].innerHTML),
      "indicatorUnits: the next indicator's question lists the one found");
    const after = L.plan(c.ent);
    // Rule 5: the Solution plus every unit left, capped at the blanks.
    const unitsLeft = 1 + after.steps.length + after.pieces.filter((i) => !L.pieceProved(c.ent, i)
      && L.paidPieces(c.ent).indexOf(i) < 0).length;
    check(!after.steps.includes("indicators2") && after.steps.includes("indicators")
      && after.steps.length === before.steps.length - 1 && after.price === Math.min(after.squares.length, unitsLeft),
      `indicatorUnits: Reveal answer drops the opened one (${before.price} to ${after.price}, min of ${after.squares.length} blanks and ${unitsLeft})`);
    check(L.rungCosts(c.ent, "indicators", false, 0) && !L.rungCosts(c.ent, "indicators2", false, 0),
      "indicatorUnits: the other indicator still shows its price, the opened one none");
    // A wrong Lock in on the other one charges it once.
    const a = L.guessAsk(c.ent, "indicators", 0);
    const wrong = a.tokens.map((_, i) => i).find((i) => a.target.indexOf(i) < 0 && a.known.indexOf(i) < 0);
    pick([wrong]);
    t.d.registry["guess-tell"].onclick();
    check(t.hints() === 1, "indicatorUnits: a wrong Lock in costs the unit's one hint: " + t.score());
    const sv2 = t.save();
    check((sv2.hintsMissed[key] || []).join() === "indicators", "indicatorUnits: the miss is the asked unit's: " + JSON.stringify(sv2.hintsMissed[key]));
    const r = openHooked({ [KEY]: JSON.stringify(sv2) });
    check(r.hints() === 1, "indicatorUnits: a reload agrees: " + r.score());
    // All open, one paid and one proved: still one chip, ticked the same, and
    // one panel listing both. The save keeps its per-unit keys.
    if ((sv2.hintsShown[key] || []).includes("indicators")) {
      const done = indChips();
      check(done.length === 1 && /\bopen\b/.test(done[0].className) && done[0].textContent === "\u2713 Indicator",
        "indicatorUnits: once all are open the one chip is ticked: " + done.map((b) => b.className + "|" + b.textContent));
      const body = t.d.registry["hint-body"].innerHTML;
      check((body.match(/id="hint-note-indicators/g) || []).length === 1,
        "indicatorUnits: the indicators open so far are one panel");
    }
    const rc = r.entry("HEY");
    check(!r.L.rungCosts(rc.ent, "indicators", false, 0) && r.L.plan(rc.ent).steps.indexOf("indicators") < 0,
      "indicatorUnits: the charged unit carries no price and Reveal does not charge it again");
  }
}

console.log(failures ? `${failures} FAILURE(S)` : "all passed");
process.exit(failures ? 1 : 0);
