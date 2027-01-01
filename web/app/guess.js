// Answering a step's question: the words dragged and tapped, and what follows an answer.
import { S } from "./state.js";
import { $, reduceMotion } from "./dom.js";
import { esc } from "./text.js";
import { hintsEarned } from "./hints.js";
import { annOf, entryKey } from "./entry.js";
import { pieceSold } from "./pieces.js";
import { wordsCounted } from "./marks.js";
import { nuxDraw, nuxPointing, nuxPointsStrip, nuxPointsWord } from "./newcomer.js";
import { crossed, currentEntry, walkCells } from "./select.js";
import { groupSolved } from "./check.js";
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
  // A drag ADDS its run of words to what was picked already, so separate runs (two indicators) can each be dragged
  // and a drag never throws away a pick.
  // The panel is not re-rendered mid-drag: rebuilding the DOM under a live pointer ends the gesture. The words are
  // repainted in place and the panel catches up when the finger lifts. The gesture in hand is S.drag.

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
    const cls = (i) => "gw" + (S.guessing.picked.indexOf(i) >= 0 ? " on"
      : (nuxPointsWord(ask, i, S.guessing.picked) ? " walk-point" : ""));
    ask.tokens.forEach((t, i) => {
      if (ask.known.indexOf(i) >= 0) return;
      const el = $("gw-" + i);
      if (el) el.className = cls(i);
    });
    // setHTML's remembered markup takes the change too (see repaintTell). Left behind, a question asked afresh
    // comes out equal to it, the write is skipped and the old picks stay lit with nothing picked.
    ["hint-clue", "hint-body"].forEach((id) => {
      const box = $(id);
      if (box._shown) box._shown = box._shown.replace(/(id="gw-(\d+)" class=")[^"]*/g, (m, a, i) => a + cls(+i));
    });
    // The help button names the pick.
    repaintTell();
  }

  function dragOver(i) {
    const ask = S.drag.ask;
    if (i < 0 || i >= ask.tokens.length || ask.known.indexOf(i) >= 0) return;
    // Nothing happens until the pointer reaches a DIFFERENT word: a tap wobbles, and a wobble counted as a
    // one-word drag would pick the word and then let the click that follows toggle it off.
    if (i === S.drag.from && !S.drag.moved) return;
    S.drag.moved = true;
    const lo = Math.min(S.drag.from, i), hi = Math.max(S.drag.from, i);
    const run = [];
    // Settled words inside the run are skipped, not a break in it: a definition can sit either side of one.
    for (let n = lo; n <= hi; n++) {
      if (ask.known.indexOf(n) < 0 && S.drag.base.indexOf(n) < 0) run.push(n);
    }
    S.guessing.picked = S.drag.base.concat(run);
    paintPicked(ask);
  }

  if (document.addEventListener) {
    document.addEventListener("pointermove", (ev) => {
      if (!S.drag || !S.guessing) return;
      // Until the drag has reached another word, a move that is mostly DOWN is the page scrolling: .gw is
      // touch-action: pan-y, and the browser fires pointermoves for a while before it takes that gesture. Painting
      // on those would light up every word the finger passed. Once a drag is under way the axis stops mattering,
      // because a run of words can wrap.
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
      // Only a real drag swallows the click. A plain tap must still toggle.
      S.swallowClick = moved;
      if (moved) { renderHintPanel(); nuxDraw(); }
    });
    // Once a drag is under way, a slide off the words must not become a page scroll: the browser would cancel the
    // pointer mid-drag. Before that, pan-y still scrolls the page.
    document.addEventListener("touchmove", (ev) => {
      if (S.drag && S.drag.moved && ev.cancelable) ev.preventDefault();
    }, { passive: false });
    // The browser has taken the gesture away. A drag that had crossed words keeps its picks; the pointermove guard
    // has already dropped a gesture that set out as a scroll. The click flag is cleared either way: a cancelled
    // gesture delivers no click to clear it, and a latched flag would eat the next tap.
    document.addEventListener("pointercancel", () => {
      if (!S.drag) return;
      const moved = S.drag.moved;
      S.drag = null;
      S.swallowClick = false;
      if (S.guessing && moved) { renderHintPanel(); nuxDraw(); }
    });
  }

  // The verdict on a right answer and the marked-up clue, above the step they earned. A choice question has no
  // words to mark.
  // The entrance animation is spent the first time this is drawn (g.fresh): the panel is redrawn on every
  // keystroke and would replay it.
  // `quiet` drops the marked words and keeps the sentence, for when the clue line above is the tapping surface for
  // the NEXT question: a second copy of the words would not answer to a tap.
  export function verdictHTML(g, quiet) {
    // A wrong answer opens no step for this to head. Its line is carriedResultHTML's, on the question still being
    // asked.
    if (!g.mk.right) return "";
    const fresh = g.fresh ? " fresh" : "";
    g.fresh = false;
    return `<div class="guess-result${fresh}"><p class="guess-verdict ${
      g.mk.right ? "right" : "miss"}">${esc(g.mk.said)}</p>${
      g.tokens && !quiet ? guessWordsHTML(g.tokens, g.mk, [], g.known, g.rung) : ""}</div>`;
  }

  // One tap IS the answer here. Picked words are locked in with the help button instead, because a run of words is
  // assembled before it is offered.
  function guessChoicesHTML(ask) {
    return `<p class="guess-choices">${
      ask.choices.map((c, i) =>
        `<button type="button" id="gc-${i}" class="gc${
          S.guessing && S.guessing.chose === c ? " on" : ""}${
          nuxPointing() && c === ask.answer ? " walk-point" : ""}">${esc(c)}</button>`).join("")}</p>`;
  }

  // A question carries what answers it and the one help button, `tell`, under the prompt (see helpTarget in
  // help.js). With `inClue` the words are picked up in the clue itself, so there is only the prompt. Two kinds
  // answer down here: the family chips, and a linked clue, whose own words are not the ones on display.
  // There is no "Skip": picking another step, typing, or ignoring the question is the skip. `found` is what the
  // step already holds (the indicators open so far), read before the question asks for the rest.
  export function guessHTML(ask, position, label, inClue, formula, tell, found) {
    const answer = ask.choices
      ? guessChoicesHTML(ask)
      : inClue ? ""
      : guessWordsHTML(ask.tokens, null, S.guessing.picked, ask.known, S.guessing.rung, ask.target);
    return `<div class="hint-step guess"><span class="step-label">${position} · ${esc(label)}</span>
      ${found || ""}<p>${ask.prompt}</p>
      ${tell || ""}${formula || ""}${answer}</div>`;
  }

  // The last lock-in's result, as one line over the step now in front. A right answer moves on and its step (with
  // the full verdict) goes behind its tab, so without this line the solver might not see they were right. A wrong
  // one leaves the same question up and says so.
  export function carriedResultHTML(g, name) {
    if (!g.mk.right) return `<p id="step-miss" class="step-result miss">${missText()}</p>`;
    return `<p class="step-result right">\u2713 ${esc(name)}: right</p>`;
  }
  // The miss line names only what the help button offers right now: Lock in while words are picked, else "Just
  // tell me". Same test as tellHTML (lockReady).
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
  // Whether the result in hand belongs to the question now in front (`at`): a right one always, a miss only on its
  // own question.
  export function carriedFor(e, g, at) {
    if (!g || g.key !== entryKey(e)) return false;
    return g.mk.right || (!!at && g.rung === at.rung && (g.step || 0) === (at.step || 0));
  }

  // The graded clue lands elsewhere in the panel than the question was, so it travels there (FLIP: measure,
  // render, put it back with a transform, let it go). Guarded because it is decoration: a DOM without
  // getBoundingClientRect gets the same panel in one step.
  // Found by class, "ask" before and "mk" after: an earlier verdict may still be on screen, so "the first
  // .guess-clue" could be the wrong one.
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

  // The question the app asks next by itself: the rest of the pieces while any are left, else the first step not
  // yet open that is available AND can be asked. Only ever a QUESTION, which costs nothing; opening a step that
  // has none is a purchase and stays behind its two-tap button. A step that cannot be asked is stepped over, and
  // stays on the track unshown and unearned. So is a Clue type the other steps have made free (typeOnScreen): it
  // is asked only when its tab is tapped.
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

  // Where a right answer leads. Naming a clue whose whole answer is an anagram brings the (empty) Letters tab to
  // the front. Otherwise the next free question. Where there is none, the next step's tab comes to the front with
  // its paid button, never opened by itself.
  function goOn(e, rung, choice) {
    const ann = annOf(e);
    if (rung === "type" && ann && choice === pickerOf(familyOf(["anagram"])).label && dealWheel(e, ann)) return;
    if (advanceLadder(e)) return;
    const t = helpTarget(e);
    if (t && !t.asked && t.rung !== rung) S.helpOn = { key: entryKey(e), rung: t.rung, step: t.step };
  }

  // Settles the question on the table, in the same tick as the tap. `verdict` is null when the solver asked to be
  // told.
  export function finishGuess(verdict, ask) {
    if (!S.guessing) return;
    const e = currentEntry();
    if (!e || entryKey(e) !== S.guessing.key) { S.guessing = null; return; }
    const from = flipCapture();
    // A right answer opens the step as worked out and goes on to the next one. A wrong one opens nothing: the same
    // question stays, its picks (or family chip) still chosen so one word can be changed, under one "Not quite"
    // line (carriedResultHTML). The ledger charges the step or piece its one hint now (chargeMiss), and being
    // right afterwards or "Just tell me" adds nothing. No verdict opens the step as handed over, with no line.
    const right = !!(verdict && verdict.right);
    const rung = S.guessing.rung;
    // The units a right answer proves: the indicators it pointed at (gradeGuess), else the step asked.
    const proved = right && verdict.units && verdict.units.length ? verdict.units : [rung];
    S.lastGuess = verdict ? { key: S.guessing.key, rung: right ? proved[0] : rung, step: S.guessing.step, fresh: true,
                            tokens: ask.tokens, known: ask.known, mk: verdict } : null;
    // Earned means every piece taken was pointed at correctly. A wrong one, or being told, takes the step off the
    // list and a later right one does not put it back: only the first lock-in can earn a step.
    const won = earnedRungs(e).indexOf(rung);
    // Pieces is missed piece by piece: a miss charges that piece, not the ones after it.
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
    // Only the piece just settled goes up. Told, it is one hint; right after a miss, the miss already paid it.
    if (rung === "blocks") {
      if (!groupSolved(e) && pieceSold(e, S.guessing.step) && !verdict) payPiece(e, S.guessing.step);
      settlePiece(e, S.guessing.step);
    }
    const guessing_rung = rung, guessing_choice = verdict && verdict.choice;
    focusHint(proved[0]);
    proved.forEach((u) => showHint(e, u));
    S.guessing = null;
    if (right) goOn(e, guessing_rung, guessing_choice);
    else if (!verdict) advanceLadder(e);
    refreshAll();
    flipPlay(from);
  }

  export function earnedRungs(e) {
    const key = entryKey(e);
    return hintsEarned[key] || (hintsEarned[key] = []);
  }

  // `won` marks a step opened by pointing at the right words, not bought. The verdict banner is not persisted, so
  // this is what still says so after a reload.
  // `fold` is { hidden, verdict }. A step not in front stays in the DOM, hidden. The verdict on this step stays
  // with its note.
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

  // Where the answer's words break, read off the clue's `enumeration`, as { letters before the break: separator to
  // draw }, or null. The grid cannot show this.
  // Trusted only when the digits add up to the squares THIS entry has: a linked clue prints the whole group's
  // enumeration on its first leg, and applying it to one leg would draw the breaks in the wrong places. Anything
  // but digits and separators also means no breaks. "." is a separator because feeds do print (6.6) for (6,6), and a dash
  // directly after a comma, (6,-3), is the comma's one word break.
  const ENUM_SEPS = { ",": " ", ",-": " ", " ": " ", "-": "-", "–": "-", "—": "-", "'": "’", "’": "’", ".": " " };
  function enumBreaks(enumeration, cells) {
    if (!enumeration) return null;
    const breaks = {};
    let n = 0;
    for (const tok of enumeration.match(/\d+|,-|\S/g) || []) {
      if (/^\d+$/.test(tok)) { n += Number(tok); continue; }
      // A separator before any letters, or two in a row, is not an enumeration this code understands.
      if (!ENUM_SEPS[tok] || !n || breaks[n]) return null;
      breaks[n] = ENUM_SEPS[tok];
    }
    return n === cells && Object.keys(breaks).length ? breaks : null;
  }

  // The entry's live letter pattern: what is in the grid, blanks for the rest, and which squares are CHECKED
  // (shared with a crossing entry). Nothing will ever cross the others, so they have to come out of the wordplay.
  export function patternHTML(e) {
    const cs = walkCells(e);
    // The walk's last instruction points at this strip, so its empty boxes wear the pulse.
    const typeIt = nuxPointsStrip();
    const breaks = wordsCounted() ? null : enumBreaks(e.clue.enumeration, cs.length);
    let filled = 0, checked = 0;
    const boxes = cs.map((c, idx) => {
      if (!c) return "";
      const isChecked = crossed(c);
      if (isChecked) checked++;
      if (c.letter) filled++;
      const cls = ["pat-box", isChecked ? "checked" : "unchecked"];
      if (c.wrong) cls.push("wrong");
      else if (c.revealed) cls.push("revealed");
      if (c.x === S.cur.x && c.y === S.cur.y) cls.push("cur");
      if (typeIt && !c.letter) cls.push("walk-point");
      const title = (c.letter ? esc(c.letter) : "blank") + (isChecked ? ", shared with a crossing answer" : ", no crossing answer");
      // A button, not a span: it moves the cursor to that square. data-i is the index in the entry, read by a
      // delegated click handler.
      return `<button type="button" class="${cls.join(" ")}" data-i="${idx}"
        title="Jump to this square — ${title}">${(c.letter || "").length > 1 ? `<span class="many">${esc(c.letter)}</span>` : esc(c.letter || "")}</button>`;
    });
    // Each word is its own flex row, so a long entry wraps between words before it wraps inside one. A hyphen or
    // apostrophe is drawn, not spaced, because it is a character of the answer.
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
    // The note is for screen readers only: printed, it would restate what the boxes show.
    // --n and --w are the counts of boxes and of word breaks, so the strip can shrink to fit the panel. CSS cannot
    // count letters, and the arithmetic stays in the stylesheet next to the box geometry.
    const brk = segs.length ? segs.length - 1 : 0;
    return `<span class="pat-boxes" role="img" style="--n:${cs.length};--w:${brk}"`
         + ` aria-label="${esc(note)}">${html}</span>`;
  }
