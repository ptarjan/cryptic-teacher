import { S } from "./state.js";
import { blocksAt, hintsBought, hintsGiven, hintsMissed, lettersRevealed, piecesPicked, revealsUsed } from "./hints.js";
import { blockLetters, wholeWord } from "./blocks.js";
import { annOf, entryId, entryKey, partOf, sharesLight, squareOf } from "./entry.js";
import {
  blockPieces, lastPiece, paidPieces, pieceFree, pieceOut, pieceSold, piecesShown, pieceTaken
} from "./pieces.js";
import { saveState } from "./progress.js";
import { currentLight, rightIn } from "./model.js";
import { cellAt, cellInEntry, currentEntry } from "./select.js";
import { groupSolved, isEntrySolved, revealLetter } from "./check.js";
import { ANSWER_RUNG, isShown, rungBase, shownRungs, SPOTTING, typeOnScreen } from "./steps.js";
import { ladderFor } from "./ladder.js";
import { fodderRight, ringAnagram } from "./wheel.js";
import { earnedRungs } from "./guess.js";
import { renderHintPanel } from "./panel.js";
import { hintsCharged } from "./score.js";

  // Records piece `at` as bought, so Pieces is no longer worked out (its star) either.
  export function payPiece(e, at) {
    // A piece the solver has typed in place is proved: shown, never paid.
    if (pieceProved(e, at)) return;
    const paid = paidPieces(e);
    if (paid.indexOf(at) < 0) paid.push(at);
    const won = earnedRungs(e).indexOf("blocks");
    if (won >= 0) earnedRungs(e).splice(won, 1);
  }

  // ---------- the formula in the blocks rung ----------
  //
  // Settles piece `at`, and only that one: being told it and pointing at the right words both land here. With
  // every piece before it out it moves the count; otherwise the count must not jump over a piece still to come,
  // so the piece is marked taken instead. pieceOut reads both, so no piece is charged or shown twice.
  export function settlePiece(e, at) {
    const key = entryKey(e);
    if (blockPieces(e).slice(0, at).every((_, i) => pieceOut(e, i))) {
      blocksAt[key] = Math.max(piecesShown(e), at + 1);
    } else {
      piecesPicked[key] = (piecesPicked[key] || 0) | (1 << at);
    }
    saveState();
  }

  // ---------- a step that costs takes two taps ----------
  //
  // Whether a tap on this step or piece would charge a hint now. Such a tap only arms its button, and the label
  // says so; the same button again within ARM_MS takes the hint, and a tap elsewhere, focus moving away or the
  // time running out puts it back (confirmBlock). Every paid button follows this one rule.
  //
  // On Pieces a tap charges exactly when it hands over a piece on sale (pieceSold). Opening Pieces on its shape
  // alone is free.
  export function rungCosts(e, rung, tell, at) {
    if (!e || groupSolved(e)) return false;
    if (rung === "blocks") return pieceSold(e, at || 0) && !pieceCharged(e, at || 0) && !pieceProved(e, at || 0);
    if (stepCharged(e, rung)) return false;
    if (!isShown(e, rung)) return !(rung === "type" && typeOnScreen(e));
    return !!tell && earnedRungs(e).indexOf(rung) >= 0;
  }

  // ---------- the hint ledger ----------
  //
  // The one record of what each clue has cost (docs/APP.md, "Hint costs"). A unit is one step, one piece or one
  // grid letter, and each costs one hint at most, once. Every price label and every figure is read off these
  // functions, so no surface keeps a count of its own.
  //
  // A step is charged when it was missed (even if another device later worked it out) or bought, or when it is on
  // screen without having been worked out (hintsEarned) or given (hintsGiven). Pieces charges by the piece
  // (piecesPaid).
  function missedRungs(e) {
    const key = entryKey(e);
    return hintsMissed[key] || (hintsMissed[key] = []);
  }
  export function givenRungs(e) {
    const key = entryKey(e);
    return hintsGiven[key] || (hintsGiven[key] = []);
  }
  export function boughtRungs(e) {
    const key = entryKey(e);
    return hintsBought[key] || (hintsBought[key] = []);
  }
  function stepCharged(e, rung) {
    if (rung === "blocks") return false;
    if (missedRungs(e).indexOf(rung) >= 0 || boughtRungs(e).indexOf(rung) >= 0) return true;
    return isShown(e, rung) && earnedRungs(e).indexOf(rung) < 0 && givenRungs(e).indexOf(rung) < 0;
  }
  export const pieceCharged = (e, i) => paidPieces(e).indexOf(i) >= 0;
  // Whether a wrong answer was already charged on this step (or this piece).
  export const unitMissed = (e, rung, at) => (rung === "blocks" ? pieceCharged(e, at) : missedRungs(e).indexOf(rung) >= 0);
  // A wrong answer: the unit is charged now, once. Free: the piece held back for the Solution, which is never on
  // sale, and a wrong family once the Clue type is free (typeOnScreen).
  export function chargeMiss(e, rung, at) {
    if (groupSolved(e)) return;
    if (rung === "type" && typeOnScreen(e)) {
      giveStep(e, rung);
      saveState();
      return;
    }
    if (rung === "blocks") {
      if (pieceSold(e, at)) payPiece(e, at);
    } else if (missedRungs(e).indexOf(rung) < 0) {
      missedRungs(e).push(rung);
    }
    saveState();
  }
  // Records a step opened at no cost because its content is already on the screen.
  export function giveStep(e, rung) {
    if (rung === "blocks" || groupSolved(e) || stepCharged(e, rung) || isShown(e, rung)) return;
    givenRungs(e).push(rung);
  }
  // The steps and pieces an unsolved clue has been charged so far; solvedWith is this figure at the solve.
  export function chargedNow(e) {
    const rungs = shownRungs(e).concat(missedRungs(e).concat(boughtRungs(e)).filter((r) => !isShown(e, r)));
    const charged = rungs.filter((r, i) => rungs.indexOf(r) === i && stepCharged(e, r)).length;
    // The piece held for the Solution is not charged twice, even when a miss on it was paid.
    const held = lastPiece(e);
    return charged + paidPieces(e).filter((i) => i !== held).length;
  }
  // The letters charged to a clue: every revealed square in any of its legs, plus the per-clue count older saves
  // kept. Takes the map and the legs so the stats page prices any save as the score bar does.
  function squaresOf(e) {
    const out = [];
    for (let i = 0; i < e.length; i++) out.push(e.offGrid ? entryId(e) + "#" + i : squareOf(e, i));
    return out;
  }
  export const lettersCharged = (revealed, legacy, legs) =>
    (legacy || 0) + legs.reduce((n, g) => n + squaresOf(g).filter((k) => k in revealed).length, 0);
  // Read off buildModel's list: asked for every solved clue several times a redraw, so a walk of all the entries
  // here would cost the square of them.
  export const legsOf = (e) => S.legs[entryKey(e)] || [];
  export const clueLetters = (e) => lettersCharged(lettersRevealed, revealsUsed[entryKey(e)], legsOf(e));
  // ---------- grid letters: which are the solver's to buy ----------
  //
  // A square is fixed when a completed crossing light holds it or a piece that is out names it. A fixed letter is
  // never offered, charged or counted, and the last blank square of a light is the Solution's, never a hint's.
  // Reveal letter's button, its target, its charge and Reveal answer's cap all read these.
  const squareWrong = (e, i) => (e.offGrid ? e.typed[i] !== e.solution[i] : !rightIn(cellAt(e, i), partOf(e, i)));
  function squareFixed(e, i) {
    if (!e.offGrid) {
      const c = cellAt(e, i);
      if (S.entries.some((g) => g !== e && !g.offGrid && cellInEntry(c.x, c.y, g) && isEntrySolved(g))) return true;
    }
    return blockPieces(e).some((b, k) => {
      if (!pieceOut(e, k)) return false;
      const ann = annOf(e), g = wholeWord(blockLetters(ann, b));
      if (!g || g !== wholeWord(b.gives)) return false;
      const sp = pieceSpan(e, k);
      return !!sp && i >= sp[0] && i < sp[1];
    });
  }
  // Where piece k sits in the answer, as [from, to), when its letters occur exactly once there; null otherwise and
  // for a piece that is the whole answer.
  function pieceSpan(e, k) {
    if (e.split || sharesLight(e)) return null;   // its letters are not its squares
    const b = blockPieces(e)[k], sol = wholeWord(e.solution);
    const g = b ? wholeWord(b.gives) : "";
    if (!g || !sol || g === sol) return null;
    const at = sol.indexOf(g);
    return at >= 0 && at === sol.lastIndexOf(g) ? [at, at + g.length] : null;
  }
  // A piece is proved, and its hint free, once the solver has typed its letters in place; a revealed square proves
  // nothing. A piece the wheel's anagram is made from is proved too when the wheel holds its right fodder. Which
  // pieces those are is the tree's to say (the anagram's `blocks`, indexes into ann.blocks), never a match on
  // letters: a piece is the fodder (GAMUT's TUM), not the shuffle it becomes (MUT).
  function ringProves(e, k) {
    const ann = annOf(e), b = blockPieces(e)[k], a = ringAnagram(ann);
    return !!(b && a && (a.blocks || []).some((i) => (ann.blocks || [])[i] === b) && fodderRight(e));
  }
  function pieceProved(e, k) {
    if (ringProves(e, k)) return true;
    const sp = e.offGrid ? null : pieceSpan(e, k);
    if (!sp) return false;
    for (let i = sp[0]; i < sp[1]; i++) {
      const c = cellAt(e, i);
      if (!rightIn(c, partOf(e, i)) || c.revealed || squareOf(e, i) in lettersRevealed) return false;
    }
    return true;
  }
  // The squares of an entry still wrong or empty, and those Reveal letter may take: not fixed, never the only one.
  const blankSquares = (e) => Array.from({ length: e.length }, (_, i) => i).filter((i) => squareWrong(e, i));
  export function letterTargets(e) {
    if (!e.solution) return [];
    const blank = blankSquares(e);
    return blank.length < 2 ? [] : blank.filter((i) => !squareFixed(e, i));
  }
  export function letterOffered(e) {
    if (e) return letterTargets(e).length > 0;
    const light = currentLight();
    return !!light && light.filter((c) => !rightIn(c, c.sol)).length >= 2;
  }
  // Records a revealed square. A second reveal of it is free.
  export function chargeLetter(square) { lettersRevealed[square] = 1; }
  // Everything the puzzle has been charged: each clue's steps and pieces (frozen at its solve), each revealed
  // square once, and the old per-clue letter counts.
  export function hintTotal() {
    const counted = {};
    let n = Object.keys(lettersRevealed).length;
    S.entries.forEach((e) => {
      const key = entryKey(e);
      if (counted[key]) return;
      counted[key] = true;
      n += hintsCharged(e) + (revealsUsed[key] || 0);
    });
    return n;
  }
  // Whether filling the answer in costs: not once the walkthrough or the answer itself is up.
  export const fillCosts = (e) => !!e && !groupSolved(e) && !isShown(e, "walkthrough") && !isShown(e, ANSWER_RUNG);

  // ---------- what Reveal answer costs ----------
  //
  // The Solution (one hint) plus every step the solver has not paid for or proved, the same bill as climbing to
  // it, capped at what the empty squares would cost revealed one letter at a time. The button's label, its two
  // taps and what fillAnswer charges all read this plan.
  //
  // What the climb would buy from here:
  // - a step not on screen and not already charged; the Clue type is not one when the ladder has Pieces or any
  //   spotting step, because opening those makes it free (spentBy, typeOnScreen);
  // - the pieces on sale, bar the one held for the Solution. With no piece held yet, that is the last not yet paid.
  //   When every piece with a question is already paid, it is the last of them, and its charge is absorbed into
  //   the Solution's hint.
  export function revealPlan(e) {
    const free = { price: 0, steps: [], pieces: [], squares: [], byLetters: false };
    if (!fillCosts(e)) return free;
    const keys = ladderFor(e).map((s) => s.key);
    const spotting = keys.some((k) => SPOTTING.indexOf(rungBase(k)) >= 0);
    const steps = keys.filter((k) => k !== "walkthrough" && k !== "blocks" && !isShown(e, k)
      && !stepCharged(e, k) && !(k === "type" && (typeOnScreen(e) || spotting || keys.indexOf("blocks") >= 0)));
    const pieces = [];
    let absorbed = 0;
    const ann = annOf(e);
    if (ann && lastPiece(e) < 0) {
      const asks = blockPieces(e).map((_, i) => i).filter((i) => !pieceTaken(e, i) && !pieceFree(e, i));
      const unpaid = asks.filter((i) => !pieceCharged(e, i) && !pieceProved(e, i));
      const held = ann.fromBlog ? -1 : unpaid.length ? unpaid[unpaid.length - 1] : asks[asks.length - 1];
      asks.forEach((i) => { if (i !== held) pieces.push(i); });
      if (held >= 0 && pieceCharged(e, held)) absorbed = 1;
    }
    const buy = pieces.filter((i) => !pieceCharged(e, i) && !pieceProved(e, i)).length;
    const ladder = Math.max(0, 1 + steps.length + buy - absorbed);
    const squares = [];
    for (let i = 0; i < e.length; i++) {
      const key = e.offGrid ? entryId(e) + "#" + i : squareOf(e, i);
      if (squareWrong(e, i) && !(key in lettersRevealed) && !squareFixed(e, i)) squares.push(key);
    }
    const byLetters = squares.length < ladder;
    return { price: byLetters ? squares.length : ladder, steps, pieces, squares, byLetters };
  }
  export const revealPrice = (e) => revealPlan(e).price;

  const ARM_MS = 4000;
  // The button specs/markup for the paid buttons outside the rung row.
  export function fillSpec(e, text) {
    const price = revealPrice(e);
    if (!price) return { fill: true, text };
    const armed = armedFor(e, "fill");
    return { fill: true, arm: "fill", cls: armed ? "arm-cost" : "",
             text: armed ? armedText(price) : text + " \u00b7 " + hintsOf(price) };
  }
  export function letterBtnHTML(e) {
    const armed = armedFor(e, "letter");
    return `<button id="hx-letter" data-arm="letter" class="ghost small${armed ? " arm-cost" : ""}">${
      armed ? ARMED_TEXT : "Reveal letter"}</button>`;
  }
  export function letterTap(ev) {
    if (!confirmBlock(currentEntry(), "letter", ev)) return;
    revealLetter();
  }
  const hintsOf = (n) => n + (n === 1 ? " hint" : " hints");
  const armedText = (n) => "Tap again \u00b7 " + hintsOf(n);
  export const ARMED_TEXT = armedText(1);
  let blockArm = null;   // { key, id, timer }
  // A light with no clue has no entry; it still arms, under a key of its own.
  const armKey = (e) => (e ? entryKey(e) : "light");
  export const armedFor = (e, id) => !!(blockArm && blockArm.key === armKey(e) && blockArm.id === id);
  const armOf = (el) => {
    for (let n = el; n && n.getAttribute; n = n.parentNode) {
      const v = n.getAttribute("data-arm");
      if (v) return v;
    }
    return null;
  };
  // Rebuilding the row or the question replaces the button, so keyboard focus has to be put back on its successor
  // or the second Enter lands nowhere.
  function focusArm(id) {
    const el = document.querySelector && document.querySelector(`[data-arm="${id}"]`);
    if (el && el.focus) el.focus({ preventScroll: true });
  }
  // Any number of asks in one frame are one render, and it always runs after the event that caused them, so a
  // handler never finds its button rebuilt under it.
  let hintRedrawQueued = false, hintRefocus = null;
  function scheduleHintRedraw(refocusId) {
    if (refocusId) hintRefocus = refocusId;
    if (hintRedrawQueued) return;
    hintRedrawQueued = true;
    const run = () => {
      hintRedrawQueued = false;
      const id = hintRefocus;
      hintRefocus = null;
      renderHintPanel();
      if (id) focusArm(id);
    };
    if (window.requestAnimationFrame) window.requestAnimationFrame(run); else setTimeout(run, 0);
  }
  export function disarmBlock(redraw, refocus) {
    if (!blockArm) return;
    clearTimeout(blockArm.timer);
    const id = blockArm.id;
    const had = refocus !== false && armOf(document.activeElement) === id;
    blockArm = null;
    if (redraw) scheduleHintRedraw(had ? id : null);
  }
  // True when the tap should go ahead. A second click inside one double-click (detail 2 and up) confirms nothing.
  export function confirmBlock(e, id, ev) {
    if (window.CT_ONE_TAP) return true;   // test harnesses only (tools/fake_dom.js)
    if (armedFor(e, id)) {
      if (ev && ev.detail > 1) return false;
      disarmBlock(false);
      return true;
    }
    disarmBlock(false);
    blockArm = { key: armKey(e), id, timer: setTimeout(() => disarmBlock(true), ARM_MS) };
    renderHintPanel();
    focusArm(id);
    return false;
  }
  if (document.addEventListener) {
    // Capture, so a tap or focus elsewhere is seen even when the target stops propagation. It only changes the arm;
    // the redraw comes after the event has finished (scheduleHintRedraw).
    const away = (ev) => {
      if (!blockArm || armOf(ev.target) === blockArm.id) return;
      disarmBlock(true, false);
    };
    document.addEventListener("click", away, true);
    document.addEventListener("focusin", away, true);
  }
