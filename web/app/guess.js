// Answering a step's question: the words dragged and tapped, and what follows an answer.
import { S } from "./state.js";
import { $, reduceMotion } from "./dom.js";
import { esc } from "./text.js";
import { hintsEarned } from "./hints.js";
import { annOf, entryKey } from "./entry.js";
import { pieceSold } from "./pieces.js";
import { nuxPointing, nuxPointsWord, nuxTypeIt } from "./newcomer.js";
import { currentEntry } from "./select.js";
import { entryCells, groupSolved } from "./check.js";
import {
  familyOf, isShown, pickerOf, piecesOpen, rungAvailable, rungBase, showHint, typeOnScreen, withRuleChip
} from "./steps.js";
import { ladderFor } from "./ladder.js";
import { chargeMiss, givenRungs, giveStep, payPiece, rungCosts, settlePiece, unitMissed } from "./ledger.js";
import { dealWheel } from "./wheel.js";
import { focusHint, GUESSABLE, guessAsk, guessWordsHTML, leadPiece } from "./ask.js";
import { currentAsk, helpTarget, lockReady, repaintTell } from "./help.js";
import { renderHintPanel } from "./panel.js";
import { refreshAll } from "./open.js";

  // ---------- dragging a run of words ----------
  //
  // A definition is a RUN of words, and pointing at a run is one gesture rather
  // than four taps. A drag ADDS its run to whatever was picked already, so
  // the indicators rung — often two separate runs — is still answerable by
  // dragging each of them, and so a drag can never silently throw away a pick.
  //
  // The panel is deliberately not re-rendered mid-drag: rebuilding the DOM under
  // a live pointer ends the gesture. The words are repainted in place and the
  // panel catches up when the finger lifts. The gesture in hand is S.drag.

  function wordAt(x, y) {
    if (!document.elementFromPoint) return -1;
    let el = document.elementFromPoint(x, y);
    for (let hops = 0; el && hops < 4; hops++, el = el.parentNode) {
      const m = /^gw-(\d+)$/.exec(el.id || "");
      if (m) return +m[1];
    }
    return -1;
  }

  export function paintPicked(ask) {
    ask.tokens.forEach((t, i) => {
      if (ask.known.indexOf(i) >= 0) return;
      const el = $("gw-" + i);
      if (el) el.className = "gw" + (S.guessing.picked.indexOf(i) >= 0 ? " on"
        : (nuxPointsWord(ask, i, S.guessing.picked) ? " walk-point" : ""));
    });
    // The help button reads Lock in exactly while something is picked, and
    // names the pick.
    repaintTell();
  }

  function dragOver(i) {
    const ask = S.drag.ask;
    if (i < 0 || i >= ask.tokens.length || ask.known.indexOf(i) >= 0) return;
    // Nothing happens until the pointer reaches a DIFFERENT word. A tap is a
    // pointerdown and a pointerup with a wobble in between, and a wobble that
    // counted as a one-word drag would pick the word and then let the click
    // that follows toggle it straight back off.
    if (i === S.drag.from && !S.drag.moved) return;
    S.drag.moved = true;
    const lo = Math.min(S.drag.from, i), hi = Math.max(S.drag.from, i);
    const run = [];
    // Settled words inside the run are skipped rather than breaking it: a
    // definition can sit either side of a word the indicators rung already named.
    for (let n = lo; n <= hi; n++) {
      if (ask.known.indexOf(n) < 0 && S.drag.base.indexOf(n) < 0) run.push(n);
    }
    S.guessing.picked = S.drag.base.concat(run);
    paintPicked(ask);
  }

  if (document.addEventListener) {
    document.addEventListener("pointermove", (ev) => {
      if (!S.drag || !S.guessing) return;
      // Until the finger has committed to going ACROSS the words, a move that is
      // mostly DOWN the page is the page scrolling: .gw is touch-action: pan-y,
      // so the browser will take that gesture, and it fires pointermoves for a
      // while first. Painting on those would light up every word the finger
      // passed over and then hand the gesture away. Once a drag is really under
      // way the axis stops mattering; a run of words wraps, and following it
      // round the wrap is legitimate.
      if (!S.drag.moved) {
        const dx = Math.abs(ev.clientX - S.drag.x), dy = Math.abs(ev.clientY - S.drag.y);
        if (dy > 8 && dy > dx) { S.drag = null; S.swallowClick = false; return; }
      }
      dragOver(wordAt(ev.clientX, ev.clientY));
    });
    document.addEventListener("pointerup", () => {
      if (!S.drag) return;
      const moved = S.drag.moved;
      S.drag = null;
      // Only a real drag swallows the click. A plain tap must still toggle, and
      // a tap is a pointerdown and a pointerup on the same word.
      S.swallowClick = moved;
      if (moved) renderHintPanel();
    });
    // Once a drag is under way the finger owns the gesture: a slide up or down
    // off the words must not become a page scroll, because the browser would
    // cancel the pointer mid-drag. Before that, pan-y still scrolls the page.
    document.addEventListener("touchmove", (ev) => {
      if (S.drag && S.drag.moved && ev.cancelable) ev.preventDefault();
    }, { passive: false });
    // A cancelled pointer is the browser taking the gesture away. A drag that
    // had already crossed words keeps its picks, since sliding off the words is
    // not taking them back; the pointermove guard above has already dropped a
    // gesture that set out as a scroll. The click flag is cleared either way: a
    // cancelled gesture never delivers the click that would have cleared it,
    // and a latched flag would eat the next real tap.
    document.addEventListener("pointercancel", () => {
      if (!S.drag) return;
      const moved = S.drag.moved;
      S.drag = null;
      S.swallowClick = false;
      if (S.guessing && moved) renderHintPanel();
    });
  }

  // The verdict and the marked-up clue, standing above the rung they earned.
  // Sentence first because it is the headline — right or not, and by how much —
  // then the words, which are the part a count can never give you: WHICH ones.
  //
  // A choice question has no words to mark and nothing to keep: what you picked
  // is in the sentence, and the rung below is the rest of it.
  //
  // Everything in here animates on the way in, and the panel is redrawn on every
  // keystroke and every selection — so the entrance is spent the first time it is
  // drawn and never again: an entrance that replays is not an entrance, it is a
  // fidget.
  //
  // `quiet` drops the marked words and keeps the sentence, for when the clue line
  // above has become the tapping surface for the NEXT question. Otherwise the
  // panel holds two copies of the same clue — the live one at the top and this
  // graded one further down — and the solver is being told to tap words while
  // looking at a set of identical words that do not answer to a tap. The count and the verdict survive; only the duplicate goes.
  //
  // A wrong lock-in has no red and no marked copy (Paul 11-20, "I picked the
  // one that just showed the right thing"), but it is still an answer, and the
  // solver needs to know which way it went (Paul 11-22, "I still need to see if
  // I got it right"): one plain line, above the step that now shows the right
  // words.
  export function verdictHTML(g, quiet) {
    // A wrong answer opens nothing, so there is no step for it to head; its line
    // is carriedResultHTML's, on the question that is still being asked.
    if (!g.mk.right) return "";
    const fresh = g.fresh ? " fresh" : "";
    g.fresh = false;
    return `<div class="guess-result${fresh}"><p class="guess-verdict ${
      g.mk.right ? "right" : "miss"}">${esc(g.mk.said)}</p>${
      g.tokens && !quiet ? guessWordsHTML(g.tokens, g.mk, [], g.known, g.rung) : ""}</div>`;
  }

  // Doing a charade IS watching it assemble, so the pieces already placed stay
  // on screen while the next one is asked for: each piece is handed over as it
  // is settled and the list is the rung itself, sitting directly above.

  // One of seven, and the tap IS the answer: there is a single bit to give, so a
  // confirm step would only ask for it twice. Pointing at words is locked in
  // with the help button, because a run of words is assembled before it is
  // offered (Paul 11-20, "Pick, then confirm").
  function guessChoicesHTML(ask) {
    return `<p class="guess-choices">${
      ask.choices.map((c, i) =>
        `<button type="button" id="gc-${i}" class="gc${
          S.guessing && S.guessing.chose === c ? " on" : ""}${
          nuxPointing() && c === ask.answer ? " walk-point" : ""}">${esc(c)}</button>`).join("")}</p>`;
  }

  // Words are pointed at up in the clue itself, so a words question has no answer
  // of its own down here: only the prompt. The seven
  // families have nowhere else to live and keep their chips, and so does a linked
  // clue, whose own words are not the ones on display — see renderHintPanel.
  //

  // A question carries what answers it (the words in the clue, or the family
  // chips) and the one help button, `tell`, right under the prompt: it locks
  // the picks in (Lock in “<the picks>”) or, with nothing picked, tells the
  // step ("Just tell me" and its price); see helpTarget in help.js. And
  // there is no "Skip for now", because a question is not a dialog: picking
  // another step, typing, or ignoring it is the skip.
  // `found` is what the step already holds (the indicators open so far), read
  // under its heading before the question asks for the rest.
  export function guessHTML(ask, position, label, inClue, formula, tell, found) {
    const answer = ask.choices
      ? guessChoicesHTML(ask)
      : inClue ? ""
      : guessWordsHTML(ask.tokens, null, S.guessing.picked, ask.known, S.guessing.rung, ask.target);
    return `<div class="hint-step guess"><span class="step-label">${position} · ${esc(label)}</span>
      ${found || ""}<p>${ask.prompt}</p>
      ${tell || ""}${formula || ""}${answer}</div>`;
  }

  // The last lock-in's result, as one line over the step now in front. A right
  // answer moves straight on to the next step, and the step it judged (with its
  // full verdict) goes behind its tab, so without this line the solver would
  // never see whether they were right (Paul 11-22). A wrong one leaves the same
  // question up and says so (Paul 11-27: the next step's button under the
  // previous step's text); the line goes once another step comes to the front.
  export function carriedResultHTML(g, name) {
    if (!g.mk.right) return `<p id="step-miss" class="step-result miss">${missText()}</p>`;
    return `<p class="step-result right">\u2713 ${esc(name)}: right</p>`;
  }
  // The miss line names only what the help button offers right now: while
  // words are picked it reads Lock in, so the line says to change them; with
  // none picked it reads "Just tell me". Same state as tellHTML (lockReady).
  function missText() {
    return lockReady(currentAsk())
      ? "Not quite \u2014 change your picks, or take them off to tap \u201cJust tell me\u201d."
      : "Not quite \u2014 try again, or tap \u201cJust tell me\u201d.";
  }
  // Picks changed: the line stays over the question and is reworded to match.
  export function refreshMiss() {
    const el = $("step-miss");
    if (!el) return;
    el.textContent = missText();
    // setHTML's remembered markup takes the change too (see repaintTell).
    const body = $("hint-body");
    if (body._shown) body._shown = body._shown.replace(/(<p id="step-miss"[^>]*>)[^<]*/, (m, a) => a + missText());
  }
  // Whether the result in hand belongs to the question now in front.
  export function carriedFor(e, g, at) {
    if (!g || g.key !== entryKey(e)) return false;
    return g.mk.right || (!!at && g.rung === at.rung && (g.step || 0) === (at.step || 0));
  }

  // The marked clue is the same words in a different place. The question sits at
  // the bottom of the panel, under everything already bought; the verdict belongs
  // beside the rung it judged, which is wherever that rung falls in the ladder.
  // Re-rendering puts it there instantly, and the whole panel reads as a lurch.
  //
  // FLIP: measure where it was, let the render happen, put it back with a
  // transform and then let it travel. The eye follows the one thing that did not
  // change, which is the thing worth reading. Everything is guarded because this
  // is decoration — a DOM without getBoundingClientRect gets the same panel,
  // arriving in one step.
  //
  // Measured as the question, replayed as the verdict: the same words, and by
  // name, because a previous rung's verdict may well still be on the screen and
  // "the first .guess-clue" would then measure the wrong one.
  function flipFind(what) {
    return document.querySelector ? document.querySelector(".guess-clue." + what) : null;
  }
  function flipCapture() {
    const el = flipFind("ask");
    return el && el.getBoundingClientRect ? el.getBoundingClientRect() : null;
  }
  function flipPlay(from) {
    const el = from && flipFind("mk");
    if (!el || !el.getBoundingClientRect || !window.requestAnimationFrame) return;
    if (reduceMotion()) return;
    const to = el.getBoundingClientRect();
    const dx = from.left - to.left, dy = from.top - to.top;
    if (!dx && !dy) return;
    el.style.transition = "none";
    el.style.transform = `translate(${dx}px, ${dy}px)`;
    window.requestAnimationFrame(() => {
      el.style.transition = "transform var(--mo-in) var(--mo-ease)";
      el.style.transform = "";
    });
  }

  // Paul 10-30: "When you finish a hint ring it should go to the next." What
  // finishing one means here is a rung done and the ladder's next question
  // being the obvious thing to do, so the app asks it rather than waiting for
  // the tap on a button that is already leading the row. Only ever a QUESTION:
  // asking costs nothing and an answer earns the rung, whereas opening a rung
  // with no question is a purchase and stays behind its two-tap button. What
  // comes next is the rest of the building blocks while pieces are left, else
  // the first rung not yet up that is available AND can be asked. A rung that
  // cannot be asked (no question, or locked) is stepped over, not stopped at, so
  // the chain behaves the same on every clue; stepping over it never marks it
  // shown or earned, and it stays on the row to be bought as before. A Clue type
  // the spotting steps have made free is stepped over too: it is asked when its
  // tab is tapped, never put in the way.
  function nextQuestion(e) {
    if (!e || groupSolved(e) || S.guessing) return null;
    const ann = annOf(e);
    if (!ann) return null;
    if (piecesOpen(e)) {
      const at = leadPiece(e);
      return guessAsk(e, "blocks", at) ? { rung: "blocks", step: at } : null;
    }
    const steps = ladderFor(e);
    const s = steps.find((x) => !isShown(e, x.key) && GUESSABLE[rungBase(x.key)]
      && !(x.key === "type" && typeOnScreen(e))
      && rungAvailable(e, steps, x.key) && guessAsk(e, x.key, x.key === "blocks" ? Math.max(0, leadPiece(e)) : 0));
    return s ? { rung: s.key, step: s.key === "blocks" ? Math.max(0, leadPiece(e)) : 0 } : null;
  }
  export function advanceLadder(e) {
    const n = nextQuestion(e);
    if (!n) return false;
    S.guessing = { key: entryKey(e), rung: n.rung, step: n.step, picked: [] };
    return true;
  }

  // Where a right answer leads, one rule for every step. Naming the clue an
  // anagram (the whole answer, so the wheel has fodder to deal) brings the
  // Letters tab to the front with the fodder dealt. Otherwise the next free question; and where the next step
  // has none, that step's own tab comes to the front with its (paid, never
  // auto-opened) button, so the panel never stays on the step just finished.
  function goOn(e, rung, choice) {
    const ann = annOf(e);
    if (rung === "type" && ann && choice === pickerOf(familyOf(["anagram"])).label && dealWheel(e, ann)) return;
    if (advanceLadder(e)) return;
    const t = helpTarget(e);
    if (t && !t.asked && t.rung !== rung) S.helpOn = { key: entryKey(e), rung: t.rung, step: t.step };
  }

  // Opens the rung and ends the guess, in the same tick as the tap that asked
  // for it. Nothing waits: the answer and the explanation of it arrive together
  // and both stay, so there is no moment the solver has to catch.
  export function finishGuess(verdict, ask) {
    if (!S.guessing) return;
    const e = currentEntry();
    if (!e || entryKey(e) !== S.guessing.key) { S.guessing = null; return; }
    const from = flipCapture();
    // A right answer opens the step as worked out and goes on to the next one.
    // A wrong one opens nothing and goes nowhere: the same question stays on the
    // table, with the picks (or the family chip) just locked in still chosen, so
    // one word can be changed and tried again, and one plain "Not quite" line
    // over it (carriedResultHTML) that goes as soon as a pick changes, so the tab in front, its content and every button
    // all still belong to THIS step. A wrong answer counts as asking: the
    // ledger charges the step (or the piece) its one hint now (chargeMiss), and
    // being right afterwards or "Just tell me" adds nothing. "Show me" (no
    // verdict) opens the step as handed over, and has no line.
    const right = !!(verdict && verdict.right);
    const rung = S.guessing.rung;
    // The units a right answer proves: the indicators it pointed at, each its
    // own step (gradeGuess); everywhere else, the step asked.
    const proved = right && verdict.units && verdict.units.length ? verdict.units : [rung];
    S.lastGuess = verdict ? { key: S.guessing.key, rung: right ? proved[0] : rung, step: S.guessing.step, fresh: true,
                            tokens: ask.tokens, known: ask.known, mk: verdict } : null;
    // Earned means every piece taken was pointed at correctly. A rung asked in
    // pieces must not turn into three chances to have already won it, so a
    // wrong one (or a "Show me") takes it off the free list, and a right one
    // after that does not put it back: the first lock-in on a step is the one
    // that can earn it, and a later piece can only keep it. One rung, one price.
    const won = earnedRungs(e).indexOf(rung);
    // Pieces is missed piece by piece: a miss on one piece charges that piece,
    // not the ones after it.
    if (verdict && !right) {
      if (won >= 0) earnedRungs(e).splice(won, 1);
      chargeMiss(e, rung, S.guessing.step);
      S.guessing = { key: S.guessing.key, rung, step: S.guessing.step, picked: S.guessing.picked.slice(),
                   chose: verdict.choice };
      focusHint("guess");
      refreshAll();
      return;
    }
    proved.forEach((u) => {
      if (right && !unitMissed(e, u, S.guessing.step) && givenRungs(e).indexOf(u) < 0
        && earnedRungs(e).indexOf(u) < 0 && !isShown(e, u)) earnedRungs(e).push(u);
    });
    // Told a step that is free (openStep's rule): the ledger records it as given.
    if (!verdict && !rungCosts(e, rung, true, S.guessing.step)) giveStep(e, rung);
    if (!verdict && won >= 0) earnedRungs(e).splice(won, 1);
    // The piece just settled goes up, and only that one (blocksAt holds how many
    // are out). Told ("Just tell me"), it is one hint; right after a miss, the
    // miss already paid it.
    // Whether to go on to the next piece is the solver's call, and the rung is
    // theirs either way: a question is never a dead end.
    if (rung === "blocks") {
      if (!groupSolved(e) && pieceSold(e, S.guessing.step) && !verdict) payPiece(e, S.guessing.step);
      settlePiece(e, S.guessing.step);
    }
    const guessing_rung = rung, guessing_choice = verdict && verdict.choice;
    focusHint(proved[0]);
    proved.forEach((u) => showHint(e, u));
    S.guessing = null;
    // A right answer finishes the rung well, and every step goes on the same way.
    if (right) goOn(e, guessing_rung, guessing_choice);
    else if (!verdict) advanceLadder(e);
    refreshAll();
    flipPlay(from);
  }

  export function earnedRungs(e) {
    const key = entryKey(e);
    return hintsEarned[key] || (hintsEarned[key] = []);
  }

  // `won` marks a rung that was opened by pointing at the right words rather
  // than bought. The verdict banner says so at the moment it happens and is then
  // gone — it is deliberately not persisted — so without this the ladder reads
  // identically whether you earned five rungs or paid for five, and the one
  // number the site is for disappears as soon as you scroll.
  // `fold` is given only before the clue is solved: { hidden, verdict }. Only
  // the step picked on the track shows (the tabs); the others stay in the DOM,
  // hidden, so what they say stays findable. The verdict for this step stays
  // with its note. Solved: every note shows.
  export function hintStepHTML(step, position, won, ruleOpen, fold) {
    const label = `<span class="step-label">${
      position} · ${esc(step.label)}${
      won ? '<span class="step-won">worked out</span>' : ""}</span>${
      withRuleChip(step.html, step.rule, step.key, !!ruleOpen)}${step.after || ""}`;
    if (!fold) {
      return `<div id="hint-note-${esc(step.key)}" class="hint-step${won ? " won" : ""}">${label}</div>`;
    }
    return `<div id="hint-note-${esc(step.key)}"${fold.hidden ? " hidden" : ""} class="hint-step${
      won ? " won" : ""}" role="tabpanel">${fold.verdict || ""}${label}</div>`;
  }

  // Where the answer's words break, read straight off the clue's own
  // `enumeration`: 3,6 is three boxes, a gap, then six. The grid cannot show
  // this — its squares run on regardless — so the strip is the only place a
  // solver can see that they are looking for two words rather than a nine-letter
  // one, which rules out most of what they were considering.
  //
  // Trusted only when the digits add up to the squares THIS entry has. A linked
  // clue prints the whole group's enumeration on its first leg, so applying it
  // to one leg would draw the breaks in the wrong places; a mismatch means no
  // breaks rather than wrong ones, and so does anything that isn't digits and
  // separators ("(two words)" and friends). "." is a separator because feeds do
  // print (6.6) where they mean (6,6).
  const ENUM_SEPS = { ",": " ", " ": " ", "-": "-", "–": "-", "—": "-", "'": "’", "’": "’", ".": " " };
  function enumBreaks(enumeration, cells) {
    if (!enumeration) return null;
    const breaks = {};
    let n = 0;
    for (const tok of enumeration.match(/\d+|\S/g) || []) {
      if (/^\d+$/.test(tok)) { n += Number(tok); continue; }
      // A separator before any letters, or two in a row, is not an enumeration
      // this code understands — and a half-understood one draws a wrong gap.
      if (!ENUM_SEPS[tok] || !n || breaks[n]) return null;
      breaks[n] = ENUM_SEPS[tok];
    }
    return n === cells && Object.keys(breaks).length ? breaks : null;
  }

  // The selected entry's live letter pattern: what's already in the grid, blanks
  // for what isn't, and which squares are CHECKED (shared with a crossing entry,
  // so another clue can confirm them). Unchecked squares are the hard ones —
  // nothing will ever cross them, so they have to come out of the wordplay.
  export function patternHTML(e) {
    const cs = entryCells(e);
    // The walk's last instruction points at this strip, so the strip is what
    // wears the pulse — same mark the grid's own empty squares take.
    const typeIt = nuxTypeIt(e);
    const breaks = enumBreaks(e.clue.enumeration, cs.length);
    let filled = 0, checked = 0;
    const boxes = cs.map((c, idx) => {
      if (!c) return "";
      const isChecked = !!(c.across && c.down);
      if (isChecked) checked++;
      if (c.letter) filled++;
      const cls = ["pat-box", isChecked ? "checked" : "unchecked"];
      if (c.wrong) cls.push("wrong");
      else if (c.revealed) cls.push("revealed");
      if (c.x === S.cur.x && c.y === S.cur.y) cls.push("cur");
      if (typeIt && !c.letter) cls.push("walk-point");
      const title = (c.letter ? esc(c.letter) : "blank") + (isChecked ? ", shared with a crossing answer" : ", no crossing answer");
      // A button, not a span: the strip doubles as a way to move the cursor
      // without hunting for the square in the grid (data-i is the index in the
      // entry, read by the delegated handler in boot()).
      return `<button type="button" class="${cls.join(" ")}" data-i="${idx}"
        title="Jump to this square — ${title}">${c.letter ? esc(c.letter) : ""}</button>`;
    });
    // Each word is its own flex row so a long entry wraps between words before it
    // wraps inside one, and so the gap that means "new word" cannot be confused
    // with the gap that means "the line ran out". A hyphen or apostrophe is drawn
    // rather than spaced, because it is a character of the answer.
    const segs = [];
    let html = "", word = "", at = 0;
    boxes.forEach((b, i) => {
      word += b;
      const sep = breaks && breaks[i + 1];
      if (!sep) return;
      html += `<span class="pat-word ${sep === " " ? "brk-space" : "brk-tight"}">${word}</span>`
            + (sep === " " ? "" : `<span class="pat-sep" aria-hidden="true">${sep}</span>`);
      segs.push(i + 1 - at);
      at = i + 1;
      word = "";
    });
    html += `<span class="pat-word">${word}</span>`;
    if (segs.length) segs.push(cs.length - at);

    const unchecked = cs.length - checked;
    const note = `${filled} of ${cs.length} letter${cs.length > 1 ? "s" : ""} in place · `
      + (segs.length ? `in words of ${segs.join(", ")} · ` : "")
      + (unchecked ? `${checked} shared with crossing answers, ${unchecked} not (dashed boxes)`
                   : `all ${checked} shared with crossing answers`);
    // The note is for screen readers only. Printed next to the boxes it would
    // restate what the boxes already show — which squares have letters, and
    // which are dashed — in prose sitting directly under the clue you are
    // trying to read. The clue is what the box is for; every
    // line that is not the clue pushes it further from being read.
    //
    // How many boxes and how many word breaks, so the strip can size itself down
    // to fit the panel instead of stacking one word per line. CSS cannot count
    // letters and JS should not be measuring screens, so the count comes from
    // here and the arithmetic stays in the stylesheet next to the box geometry.
    const brk = segs.length ? segs.length - 1 : 0;
    return `<span class="pat-boxes" role="img" style="--n:${cs.length};--w:${brk}"`
         + ` aria-label="${esc(note)}">${html}</span>`;
  }
