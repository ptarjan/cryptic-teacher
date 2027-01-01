// Whether what is typed is right, and giving it away.
import { S } from "./state.js";
import { $, afterMotion, reduceMotion } from "./dom.js";
import { arrived, beacon } from "./count.js";
import { solvedWith } from "./hints.js";
import { entryId, entryKey, hasSolutions, holderOf, leftBare, lineSquare, partOf, squareOf, unheld } from "./entry.js";
import { saveState } from "./progress.js";
import { nuxAdvance } from "./newcomer.js";
import { paperHides } from "./paper.js";
import { currentLight, forEachCell, rightIn } from "./model.js";
import { cellAt, currentEntry } from "./select.js";
import { copyOver } from "./cube.js";
import { partRight } from "./values.js";
import { cellConfirmed } from "./typing.js";
import { ANSWER_RUNG, showHint } from "./steps.js";
import {
  boughtRungs, chargedNow, chargeLetter, clueLetters, fillCosts, giveStep, letterOffered, letterTargets, payPiece,
  pieceCharged, revealPlan, settlePiece
} from "./ledger.js";
import { focusHint } from "./ask.js";
import { cleanSolve, hintsCharged } from "./score.js";
import { noteMilestone } from "./stats.js";
import { fireworksAt } from "./fireworks.js";
import { refreshAll } from "./open.js";

  // An event says what this session did, so the state a grid arrives in counts as already reported.
  export function sealArrivedProgress() {
    S.eventsSent = new Set();
    let filled = 0, total = 0;
    forEachCell((c) => { if (c.printed || c.spare) return; total++; if (c.letter) filled++; });
    if (filled) S.eventsSent.add("letter");
    if (total && filled * 2 >= total) S.eventsSent.add("half");
    if (S.entries.some(isEntrySolved)) S.eventsSent.add("entry");
    if (S.entries.length && gridDone()) S.eventsSent.add("done");
  }

  // Called from refreshAll, because not every letter arrives by typing.
  export function checkHalfFilled() {
    if (!S.entries.length || S.eventsSent.has("half")) return;
    let filled = 0, total = 0;
    forEachCell((c) => { if (c.printed || c.spare) return; total++; if (c.letter) filled++; });
    if (total && filled * 2 >= total) beacon("half");
  }

  // ---------- checking / revealing ----------
  export function canCheck() { return hasSolutions(); }

  // A check must always visibly answer, or the button reads as broken: a sentence in #check-result, and a pulse on
  // the squares it covered.
  export function checkCells(list, scope) {
    if (!canCheck()) return;
    beacon("check");
    let wrong = 0, right = 0, blank = 0;
    // A square with no answer held has nothing to be checked against (unheld).
    list = list.filter((c) => !c.printed && c.sol);
    list.forEach((c) => {
      if (!c.letter || partRight(c.letter, c.sol)) { blank++; return; }
      if (!rightIn(c, c.sol)) { c.wrong = true; wrong++; } else right++;
    });
    announceCheck(scope || "grid", wrong, right, blank);
    pulseCells(list);
    refreshAll(); saveState();
  }

  let checkMsgTimer = null;
  function announceCheck(scope, wrong, right, blank) {
    const el = $("check-result");
    if (!el) return;
    const s = (n) => (n === 1 ? "" : "s");
    let msg, cls;
    if (!wrong && !right) {
      msg = `Nothing to check yet — no letters typed in the ${scope}.`;
      cls = "idle";
    } else if (wrong) {
      msg = `${wrong} wrong letter${s(wrong)} marked in red`
          + (right ? `, ${right} correct` : "")
          + (blank ? `, ${blank} still blank` : "") + ".";
      cls = "bad";
    } else {
      msg = `All ${right} letter${s(right)} in the ${scope} correct`
          + (blank ? ` so far — ${blank} square${s(blank)} still blank` : "") + ".";
      cls = "ok";
    }
    el.className = "check-result " + cls;
    el.textContent = msg;
    clearTimeout(checkMsgTimer);
    checkMsgTimer = setTimeout(() => {
      el.textContent = ""; el.className = "check-result";
    }, 6000);
  }

  // Paper mode's first verdict on a grid that is not right. It gives no count of wrong letters, since "1 wrong" is
  // already a clue. It stays up until the next check, not on a timer, because it answers the question the solver
  // asked.
  export function announceVerdict(blank) {
    const el = $("check-result");
    if (!el) return;
    clearTimeout(checkMsgTimer);
    el.className = "check-result bad";
    el.textContent = (blank
      ? `Not solved yet — ${blank} square${blank === 1 ? "" : "s"} still empty.`
      : "Not right yet — at least one letter is wrong.")
      + " Keep going, or press “Show what’s wrong”.";
  }

  export function pulseCells(list) {
    // Reduced motion has no animation whose end would remove the class, so never add it.
    if (reduceMotion()) return;
    list.forEach((c) => {
      if (!c.el) return;
      c.el.classList.add("pulse");
      afterMotion(c.el, () => c.el.classList.remove("pulse"));
    });
  }

  // A tint that settles away on the squares of a clue just solved, gold ("clean") if it took no hints or revealed
  // letters. Only typing leads here (viaType): a revealed answer is not a solve. With reduced motion the CSS holds
  // the tint still instead.
  const REDUCED_TINT_MS = 450;
  function celebrateSolve(e) {
    nuxAdvance();
    const clean = noHintsSolve(e);
    const cs = entryCells(e);
    cs.forEach((c) => {
      if (!c.el) return;
      c.el.classList.add("solved-flash");
      if (clean) c.el.classList.add("clean");
    });
    // Taken off when the animation ends. Reduced motion has no animation, so it takes a timed release.
    cs.forEach((c) => {
      if (!c.el) return;
      const off = () => c.el.classList.remove("solved-flash", "clean");
      if (reduceMotion()) setTimeout(off, REDUCED_TINT_MS); else afterMotion(c.el, off);
    });
    // A clean solve also gets a small firework over the clue panel's letter boxes, else the panel, else the
    // entry's middle square when neither is on screen.
    if (clean) {
      const mid = cs[Math.floor(cs.length / 2)];
      const target = onScreenBox($("hint-pattern")) || onScreenBox($("hint-panel")) || (mid && mid.el);
      if (target) fireworksAt(target, 1, 28);
    }
  }
  // el, if it has a laid-out box at least partly inside the window; else null.
  function onScreenBox(el) {
    if (!el || !el.getBoundingClientRect) return null;
    const r = el.getBoundingClientRect();
    const vh = window.innerHeight || Infinity;
    return r.height > 0 && r.bottom > 0 && r.top < vh ? el : null;
  }

  // True once an entry is solved with no hint charged and no letter revealed. The same figures and rule
  // (cleanSolve) as the score bar's "with no hints" count in score.js.
  export function noHintsSolve(e) {
    if (!isEntrySolved(e)) return false;
    if (e.offGrid && e.revealed) return false;
    return cleanSolve(hintsCharged(e), clueLetters(e));
  }
  export function entryCells(e) {
    const out = [];
    if (!e.offGrid) for (let i = 0; i < e.length; i++) out.push(cellAt(e, i));
    return out;
  }

  // `letters` is the light's own, which is what a square the paper slipped in shows.
  function revealCell(c, letters) {
    c.letter = c.full && c.full.slip && letters ? letters : c.sol;
    c.wrong = false; c.revealed = true;
    copyOver(c, cellConfirmed);
  }

  // Reveal one letter, at any hint level. It does not advance the ladder, but it counts against the score.
  // letterTargets (ledger.js) says which letters, and also decides whether the button is offered.
  export function revealLetter() {
    const e = currentEntry();
    const light = !e && currentLight();
    if (light && canCheck()) {
      if (!letterOffered(null)) return;
      const cSel = S.cells[S.cur.y][S.cur.x];
      const target = !rightIn(cSel, cSel.sol) ? cSel : light.find((c) => !rightIn(c, c.sol));
      if (target) {
        revealCell(target);
        chargeLetter(target.x + "," + target.y);
      }
      refreshAll(); saveState();
      return;
    }
    if (!e || !canCheck() || !letterOffered(e)) return;
    const targets = letterTargets(e);
    // Prefer the selected cell if it may be revealed, else the first that may.
    const cSel = e.offGrid ? null : S.cells[S.cur.y][S.cur.x];
    const i = targets.find((j) => cSel && cellAt(e, j) === cSel);
    const at = i !== undefined ? i : targets[0];
    if (e.offGrid) {
      e.typed = e.solution.slice(0, at + 1) + e.typed.slice(at + 1);
      e.revealed = true;
      if (e.named) {  // the letter goes in its light, which the page names
        const [l, n] = lineSquare(e, at);
        revealCell(cellAt(l, n), partOf(l, n));
      }
      chargeLetter(entryId(e) + "#" + at);
      checkSolvedEntries(); refreshAll(); saveState();
      return;
    }
    revealCell(cellAt(e, at), partOf(e, at));
    chargeLetter(squareOf(e, at));
    checkSolvedEntries(); refreshAll(); saveState();
  }

  // Write the whole answer into the grid, charging exactly what revealPlan priced (the label on the button).
  export function fillAnswer() {
    const e = currentEntry();
    if (!e || !e.solution || !canCheck()) return;
    focusHint(ANSWER_RUNG);
    const plan = revealPlan(e);
    // Free once the Solution is up (fillCosts): the ledger records it as given. When the plan is by letters, the
    // squares are the charge and the answer is not charged on top.
    if (!fillCosts(e) || plan.byLetters) giveStep(e, ANSWER_RUNG);
    if (plan.byLetters) {
      plan.squares.forEach(chargeLetter);
    } else {
      plan.steps.forEach((r) => boughtRungs(e).push(r));
      plan.pieces.forEach((i) => { if (!pieceCharged(e, i)) payPiece(e, i); settlePiece(e, i); });
    }
    showHint(e, ANSWER_RUNG);
    entryCells(e).forEach((c, i) => revealCell(c, partOf(e, i)));
    if (e.named) e.lights.map((id) => S.byId[id]).forEach((l) => entryCells(l).forEach((c, i) => revealCell(c, partOf(l, i))));
    if (e.offGrid) { e.typed = e.solution; e.revealed = true; }
    checkSolvedEntries(); refreshAll(); saveState();
  }

  // Whether every light a looseClues line runs over is right: the line is then answered, box or no box.
  const linesLit = (e) => !!e.lights && e.lights.every((id) => lettersRight(S.byId[id]));

  // What the grid holds. isEntrySolved is what the solver is told: the same, except that in paper mode nothing is
  // solved until the verdict (paper.js).
  export function lettersRight(e) {
    if (!e.solution) return false;
    if (e.offGrid) return e.typed === e.solution || linesLit(e);
    for (let i = 0; i < e.length; i++) if (!rightIn(cellAt(e, i), partOf(e, i))) return false;
    return true;
  }
  export function isEntrySolved(e) { return !paperHides() && lettersRight(e); }
  // Whether every light passes `right`; one whose answer we do not hold passes once it is filled, as an unclued
  // light's squares do (uncluedSolved).
  export const gridDone = (right = isEntrySolved) =>
    S.entries.every((e) => (leftBare(e) ? entryCells(e).every((c) => !c.letter) : unheld(e) ? entryCells(e).every((c) => c.letter) : right(e)));

  // The whole of a linked group, not one leg: a linked clue's hints cover all its entries, so solving the first
  // must not hand over the rest.
  export function groupSolved(e) {
    const h = holderOf(e);
    return (h.group || [entryId(h)]).map((id) => S.byId[id]).filter(Boolean).every(isEntrySolved);
  }

  // Solving a clue does not refund what was bought on it: solvedWith freezes chargedNow as it stands.
  // viaType marks the call from typing, the one that is an actual solve and may celebrate; revealLetter and
  // fillAnswer call this too, only to freeze solvedWith.
  export function checkSolvedEntries(viaType) {
    let typedOne = false;
    S.entries.forEach((e) => {
      // A line its lights answered has its box filled for it (the lines come after the lights in S.entries), so a
      // save and the picker count it as any clue. It is no clean solve where a light was not, and is not celebrated.
      const lit = !!e.lights && isEntrySolved(e) && e.typed !== e.solution;
      if (lit) { e.typed = e.solution; e.revealed = !e.lights.every((id) => noHintsSolve(S.byId[id])); }
      if (isEntrySolved(e) && solvedWith[entryId(e)] === undefined) {
        solvedWith[entryId(e)] = chargedNow(e);
        // A question still open on a solved clue comes down. It is dropped, not answered: showing its rung would
        // explain the clue to a solver who never asked. Every rung is free on a solved clue.
        if (S.guessing && S.guessing.key === entryKey(e)) {
          S.guessing = null;
        }
        beacon("entry");
        arrived("entry");
        if (viaType && !lit) { celebrateSolve(e); typedOne = true; }
      }
    });
    // After the loop: one letter can finish two clues, and a save taken between them would price the second as
    // clean.
    if (typedOne) noteMilestone();
  }
