// Whether what is typed is right, and giving it away.
import { S } from "./state.js";
import { $, afterMotion, reduceMotion } from "./dom.js";
import { beacon } from "./count.js";
import { solvedWith } from "./hints.js";
import { entryId, entryKey, hasSolutions, holderOf, squareOf } from "./entry.js";
import { saveState } from "./progress.js";
import { nuxAdvance } from "./newcomer.js";
import { paperHides } from "./paper.js";
import { currentLight, forEachCell } from "./model.js";
import { cellAt, currentEntry } from "./select.js";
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

  // An event says what THIS session did. A grid that opens with letters already
  // in it was filled on some other day, so the state it arrives in counts as
  // already reported and only movement from here is sent.
  export function sealArrivedProgress() {
    S.eventsSent = new Set();
    let filled = 0, total = 0;
    forEachCell((c) => { if (c.printed) return; total++; if (c.letter) filled++; });
    if (filled) S.eventsSent.add("letter");
    if (total && filled * 2 >= total) S.eventsSent.add("half");
    if (S.entries.some(isEntrySolved)) S.eventsSent.add("entry");
    if (S.entries.length && S.entries.every(isEntrySolved)) S.eventsSent.add("done");
  }

  // Halfway is where sampling has turned into solving, which is why it is the
  // one grid-fill mark worth a beacon. Driven from refreshAll because letters
  // arrive half a dozen ways and only some of them are typing.
  export function checkHalfFilled() {
    if (!S.entries.length || S.eventsSent.has("half")) return;
    let filled = 0, total = 0;
    forEachCell((c) => { if (c.printed) return; total++; if (c.letter) filled++; });
    if (total && filled * 2 >= total) beacon("half");
  }

  // ---------- checking / revealing ----------
  export function canCheck() { return hasSolutions(); }

  // A check must ALWAYS visibly answer (a check that changed nothing on screen
  // would read as a broken button). Two signals:
  // a sentence in #check-result saying what was found, and a brief pulse on the
  // squares that were examined, so you can see WHICH squares the check covered.
  export function checkCells(list, scope) {
    if (!canCheck()) return;
    beacon("check");
    let wrong = 0, right = 0, blank = 0;
    list = list.filter((c) => !c.printed);
    list.forEach((c) => {
      if (!c.letter) { blank++; return; }
      if (c.letter !== c.sol) { c.wrong = true; wrong++; } else right++;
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

  // Paper mode's first "I'm done" on a grid that is not right: whether it is
  // solved, and nothing about where. No count either, since "1 wrong" is
  // already a clue to which one. Held until the solver acts, not timed out,
  // because it is the answer to the question they asked.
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
    // Reduced motion has no animation to wait out (the CSS turns it off), so
    // the class is never added there.
    if (reduceMotion()) return;
    list.forEach((c) => {
      if (!c.el) return;
      c.el.classList.add("pulse");
      afterMotion(c.el, () => c.el.classList.remove("pulse"));
    });
  }

  // A tint that settles away on the cells you just finished: a gentle
  // celebration when a clue is solved. Only
  // typeLetter's call into checkSolvedEntries passes viaType,
  // so this never fires from revealLetter or fillAnswer: a revealed answer is
  // not a solve. class add/remove, same shape as pulseCells above, so a
  // reduced-motion visitor still gets the held tint the CSS falls back to.
  //
  // Solved with no hints and no letter reveals gets the gold ("clean") tier
  // instead of the green one — same duration, same easing, colour only.
  // noHintsSolve() reads the ledger (solvedWith, lettersRevealed), persisted for scoring, so
  // the distinction needs no extra storage and survives a reload the same way
  // the score does.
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
    // Off when the animation ends. Reduced motion has none and holds the tint
    // through the class, so it takes a short timed release instead.
    cs.forEach((c) => {
      if (!c.el) return;
      const off = () => c.el.classList.remove("solved-flash", "clean");
      if (reduceMotion()) setTimeout(off, REDUCED_TINT_MS); else afterMotion(c.el, off);
    });
    // A clue solved cold earns a pop of its own, over the box being worked in:
    // the clue panel's own letter boxes, then the panel, and the entry's middle
    // square only when neither is on screen.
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

  // True once an entry is solved for the price of nothing: no rung was charged
  // against it (hintsCharged, frozen in solvedWith the moment it solved) and no
  // letter was revealed in its squares (clueLetters, the escape hatch). Both are the
  // exact figures the scorebar's own "n with no hints" tally already reads
  // (renderScore below), put through the one rule, cleanSolve.
  export function noHintsSolve(e) {
    if (!isEntrySolved(e)) return false;
    return cleanSolve(hintsCharged(e), clueLetters(e));
  }
  export function entryCells(e) {
    const out = [];
    if (!e.offGrid) for (let i = 0; i < e.length; i++) out.push(cellAt(e, i));
    return out;
  }

  function revealCell(c) { c.letter = c.sol; c.wrong = false; c.revealed = true; }

  // Escape hatch, available at ANY hint level: reveal one letter. It doesn't
  // advance the teaching ladder, but it does count against the score. Which
  // letters it may reveal is letterTargets' (the ledger section), the same
  // function that decides whether the button is offered at all.
  export function revealLetter() {
    const e = currentEntry();
    const light = !e && currentLight();
    if (light && canCheck()) {
      if (!letterOffered(null)) return;
      const cSel = S.cells[S.cur.y][S.cur.x];
      const target = cSel.letter !== cSel.sol ? cSel : light.find((c) => c.letter !== c.sol);
      if (target) {
        revealCell(target);
        chargeLetter(target.x + "," + target.y);
      }
      refreshAll(); saveState();
      return;
    }
    if (!e || !canCheck() || !letterOffered(e)) return;
    const targets = letterTargets(e);
    // prefer the selected cell if it may be revealed, else the first that may
    const cSel = e.offGrid ? null : S.cells[S.cur.y][S.cur.x];
    const i = targets.find((j) => cSel && cellAt(e, j) === cSel);
    const at = i !== undefined ? i : targets[0];
    if (e.offGrid) {
      e.typed = e.solution.slice(0, at + 1) + e.typed.slice(at + 1);
      e.revealed = true;
      chargeLetter(entryId(e) + "#" + at);
      checkSolvedEntries(); refreshAll(); saveState();
      return;
    }
    revealCell(cellAt(e, at));
    chargeLetter(squareOf(e, at));
    checkSolvedEntries(); refreshAll(); saveState();
  }

  // Past the last rung: write the whole answer into the grid, charging exactly
  // what revealPlan priced (the label on the button).
  export function fillAnswer() {
    const e = currentEntry();
    if (!e || !canCheck()) return;
    focusHint(ANSWER_RUNG);
    const plan = revealPlan(e);
    // Free once the Solution is up (fillCosts): the ledger records it as given.
    // By letters (the cap) the squares are the charge and the answer is not
    // charged on top.
    if (!fillCosts(e) || plan.byLetters) giveStep(e, ANSWER_RUNG);
    if (plan.byLetters) {
      plan.squares.forEach(chargeLetter);
    } else {
      plan.steps.forEach((r) => boughtRungs(e).push(r));
      plan.pieces.forEach((i) => { if (!pieceCharged(e, i)) payPiece(e, i); settlePiece(e, i); });
    }
    showHint(e, ANSWER_RUNG);
    entryCells(e).forEach(revealCell);
    if (e.offGrid) { e.typed = e.solution; e.revealed = true; }
    checkSolvedEntries(); refreshAll(); saveState();
  }

  // What the grid holds, and what the solver is told: the same thing except on
  // paper, where nothing is solved until "I'm done" (see paper mode above).
  export function lettersRight(e) {
    if (!e.solution) return false;
    if (e.offGrid) return e.typed === e.solution;
    for (let i = 0; i < e.length; i++) if (cellAt(e, i).letter !== e.solution[i]) return false;
    return true;
  }
  export function isEntrySolved(e) { return !paperHides() && lettersRight(e); }

  // The whole of a linked group, not one leg of it: a linked clue's hints cover
  // both entries, so getting the first must not hand over the second.
  export function groupSolved(e) {
    const h = holderOf(e);
    return (h.group || [entryId(h)]).map((id) => S.byId[id]).filter(Boolean).every(isEntrySolved);
  }

  // Solving the clue with the building blocks open does NOT turn that rung into
  // a worked-out one. Every free way onto the rung marks it earned when it opens
  // (a question answered, or a piece whose letters are already in the clue), and
  // every other way asked for two taps under "costs a hint". A blocks rung that
  // is shown but not earned was therefore bought, and refunding it at the solve
  // left the warning a lie: Paul, on 28A THANE, "This said it would cost a clue
  // but didn't" — the clue kept its star and read "no hints at all".

  // viaType marks the one call (typeLetter) that represents an actual solve;
  // revealLetter and fillAnswer call this too, so solvedWith is frozen for them
  // as well, but must not trigger celebrateSolve() — revealing the
  // rest of an answer is not the moment being celebrated.
  export function checkSolvedEntries(viaType) {
    let typedOne = false;
    S.entries.forEach((e) => {
      if (isEntrySolved(e) && solvedWith[entryId(e)] === undefined) {
        solvedWith[entryId(e)] = chargedNow(e);
        // You were being quizzed on a rung of this clue and then you solved it
        // from the grid. The question comes down: it asks you to go on hunting
        // for the definition in a clue you have already beaten.
        if (S.guessing && S.guessing.key === entryKey(e)) {
          // Dropped, not handed over (Paul 11-20: "If I didn't use any clues
          // they shouldn't be automatically given to me when I solve"). The
          // question is often the free one asked on arrival, so showing its
          // rung gave a solver who never asked for help the explanation anyway.
          // Every rung stays one free tap away on a solved clue.
          S.guessing = null;
        }
        beacon("entry");
        if (viaType) { celebrateSolve(e); typedOne = true; }
      }
    });
    // After the loop, not inside it: one letter can finish two clues, and a
    // save taken between them would price the second as clean.
    if (typedOne) noteMilestone();
  }
