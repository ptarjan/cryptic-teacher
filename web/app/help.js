// The one help button, and the bar under the panel.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc } from "./text.js";
import { annOf, entryKey } from "./entry.js";
import { pieceSold } from "./pieces.js";
import { nux, NUX_LINES, nuxAsk, nuxPointsCheck } from "./newcomer.js";
import { currentEntry } from "./select.js";
import { focusHidden } from "./typing.js";
import { canCheck, fillAnswer, groupSolved, isEntrySolved } from "./check.js";
import {
  FILL_LABEL, formulaHTML, isShown, piecesOpen, rulesOpen, rungAvailable, rungBase, showHint, stepNumber, tabKeyOf,
  tabPick, typeOnScreen
} from "./steps.js";
import { ladderFor } from "./ladder.js";
import {
  ARMED_TEXT, armedFor, confirmBlock, disarmBlock, fillSpec, giveStep, letterBtnHTML, letterOffered, letterTap,
  payPiece, revealPrice, rungCosts, settlePiece
} from "./ledger.js";
import { forgetWheels, lettersTab } from "./wheel.js";
import { focusHint, gradeGuess, GUESSABLE, guessAsk, leadPiece } from "./ask.js";
import { advanceLadder, carriedFor, carriedResultHTML, finishGuess, refreshMiss } from "./guess.js";
import { setHTML } from "./redraw.js";
import { bindReport, reportHTML } from "./report.js";
import { blogLinkHTML, renderHintPanel } from "./panel.js";
import { refreshAll } from "./open.js";

  // The question currently on the table, re-derived rather than captured, so a
  // handler that survived a skipped rebuild grades what is being asked now.
  export function currentAsk() {
    const e = currentEntry();
    if (!e || !S.guessing || S.guessing.key !== entryKey(e)) return null;
    return guessAsk(e, S.guessing.rung, S.guessing.step);
  }

  // ---------- the help button ----------
  //
  // One button with two jobs, under the prompt of the question card. While words are picked it reads Lock in “<the
  // picked words>” and is free: picks never confirm themselves, so this tap is the answer. With nothing picked it
  // reads "Just tell me" and its price, and two taps reveal the CURRENT step. A family question's chips are their
  // own answer, so it only ever has "Just tell me".
  // A step with no question on the table carries the same button in its own card, reading "Show me" and its price
  // (nextCardHTML).
  // The current step, in order: the question on the table; else the step the solver chose on the track (S.helpOn);
  // else the next piece of an open Pieces step; else the first step not yet open that the tiers allow. helpTarget
  // alone decides it, and what the button does; the cards only draw what tellHTML says. `asked` says it is a live
  // question, whose price is the "tell" price (rungCosts) and which finishGuess opens.
  // The keyboard-focus restore and the tests find the button by its id, #guess-tell.
  let helpMore = null;   // the entry key whose "More" is open
  export const STEP_NAMES = { indicators: "Indicator", definition: "Definition",
                       type: "Clue type", blocks: "Pieces", walkthrough: "Solution" };
  export const stepName = (rung) => STEP_NAMES[rungBase(rung)] || rung;
  export function staleAsk(e) {
    return !!S.guessing && S.guessing.rung !== "blocks" && isShown(e, S.guessing.rung);
  }
  export function helpTarget(e) {
    const ann = e && annOf(e);
    if (!ann) return null;
    const key = entryKey(e);
    if (S.guessing && S.guessing.key === key && currentAsk() && !staleAsk(e)) {
      return { rung: S.guessing.rung, step: S.guessing.step, asked: true };
    }
    const steps = ladderFor(e);
    const has = (r) => steps.some((s) => s.key === r);
    const selling = piecesOpen(e);
    if (S.helpOn && S.helpOn.key === key && has(S.helpOn.rung)) {
      const r = S.helpOn.rung;
      if (r === "blocks" ? (!isShown(e, r) ? rungAvailable(e, steps, r) : selling && pieceSold(e, S.helpOn.step))
          : !isShown(e, r) && rungAvailable(e, steps, r)) return { rung: r, step: S.helpOn.step };
    }
    if (selling) return { rung: "blocks", step: leadPiece(e) };
    const s = steps.find((x) => !isShown(e, x.key) && !(x.key === "type" && typeOnScreen(e))
      && rungAvailable(e, steps, x.key));
    return s ? { rung: s.key, step: s.key === "blocks" ? Math.max(0, leadPiece(e)) : 0 } : null;
  }
  // The step chosen on the track that is still shut and still the help button's target, or null: what draws its
  // own card in front.
  export function chosenStep(e) {
    if (!S.helpOn || S.helpOn.key !== entryKey(e) || isShown(e, S.helpOn.rung)) return null;
    const t = helpTarget(e);
    return t && t.rung === S.helpOn.rung ? ladderFor(e).find((s) => s.key === S.helpOn.rung) || null : null;
  }
  const helpArm = (t) => t.asked ? t.rung + "-tell" : t.rung === "blocks" ? "blocks-" + t.step : t.rung;
  // Whether the question on the table has an answer ready to lock in: a word picked in the clue. A family chip is
  // its own answer (one tap), so a choice question never has one.
  export function lockReady(a) {
    if (!a || a.choices || !S.guessing) return false;
    return S.guessing.picked.length > 0;
  }
  // The picked words in clue order, cut with an ellipsis so the button fits a phone's width.
  const LOCK_WORDS_MAX = 26;
  function pickedWords(a) {
    const words = S.guessing.picked.slice().sort((x, y) => x - y)
      .map((i) => a.tokens[i].text).join(" ");
    return words.length > LOCK_WORDS_MAX ? words.slice(0, LOCK_WORDS_MAX - 1).trimEnd() + "\u2026" : words;
  }
  function tellHTML(e, t) {
    const name = esc(stepName(t.rung));
    const a = t.asked ? currentAsk() : null;
    // Free, so it never arms and carries no data-arm.
    if (lockReady(a)) {
      const label = `Lock in \u201C${esc(pickedWords(a))}\u201D`;
      return `<button id="guess-tell" class="small help-show lock-in${
        nuxPointsCheck(nuxAsk()) ? " walk-point" : ""}" aria-label="${label}">${label}</button>`;
    }
    const arm = helpArm(t);
    const armed = armedFor(e, arm);
    const price = rungCosts(e, t.rung, !!t.asked, t.step) ? " \u00b7 1 hint" : "";
    const text = armed ? ARMED_TEXT : (t.asked ? "Just tell me" : "Show me") + price;
    return `<button id="guess-tell" data-arm="${arm}" class="small help-show${armed ? " arm-cost" : ""}"`
      + ` aria-label="${t.asked ? "Just tell me" : "Show me"}: ${name}">${text}</button>`;
  }
  // A fixed id, so a tap on a clue word can rewrite just the button (repaintTell).
  const TELL_SLOT_RE = /(<p class="tell-row" id="tell-slot">)[\s\S]*?(<\/p>)/;
  export const tellSlotHTML = (e, t) => `<p class="tell-row" id="tell-slot">${tellHTML(e, t)}</p>`;
  // The card of a step with no question. `front` puts a step chosen on the track in the panel in front; otherwise
  // it is a plain card below the notes for the next step.
  export function nextCardHTML(e, t, front) {
    const steps = ladderFor(e);
    const at = steps.findIndex((s) => s.key === t.rung);
    // While the Pieces step is shut, its card carries its formula, as the question would (panelView's
    // formulaAsks), so its pieces can be picked even when none of them has a question to ask.
    const fm = t.rung === "blocks" && at >= 0 && steps[at].formula && !isShown(e, "blocks") && !groupSolved(e)
      ? formulaHTML(e, steps[at].formula, true) : "";
    // The words were tappable a moment ago, so the card says why they are not now. Not while they feed the wheel,
    // nor while the tour holds back a question this step does have.
    const noTaps = S.wheelOn !== entryKey(e) && !guessAsk(e, t.rung, t.step);
    // A right answer that led here still says so, as it does over a question.
    const carried = front && carriedFor(e, S.lastGuess, null)
      ? carriedResultHTML(S.lastGuess, stepName(S.lastGuess.rung)) : "";
    return `<div class="${front ? "hint-step guess" : "help-next"}" data-nonask>${carried}${
      at >= 0 ? `<span class="step-label">${stepNumber(steps, t.rung)} \u00b7 ${esc(steps[at].label)}</span>` : ""}
      ${front ? foundIndicatorsHTML(e, steps, t.rung) : ""}${
      noTaps ? `<p class="muted">Nothing to tap in the clue for this step.</p>` : ""}${tellSlotHTML(e, t)}${fm}</div>`;
  }
  // An open note is in front of a question, a chosen step or the letters: the way back to it. The question keeps
  // its picks.
  export const backHTML = (name) =>
    `<p class="tell-row"><button id="hint-back" class="small help-show">Back to ${esc(name)}</button></p>`;
  export function backTap() {
    const e = currentEntry();
    if (!e) return;
    tabPick.delete(tabKeyOf(e));
    focusHint("guess");
    renderHintPanel();
  }
  // Each indicator is a unit of its own on the ledger, but one chip and one panel on screen: the panel lists every
  // indicator open so far under one heading, and while any is left the chip asks for the next one.
  export function indicatorGroup(e, steps) {
    const units = steps.filter((s) => rungBase(s.key) === "indicators");
    return { units, shown: units.filter((s) => isShown(e, s.key)), left: units.filter((s) => !isShown(e, s.key)) };
  }
  export function indicatorsStep(e, steps) {
    const { shown } = indicatorGroup(e, steps);
    if (!shown.length) return null;
    const rules = [...new Set(shown.map((s) => s.rule).filter(Boolean))];
    return { ...shown[0], html: shown.map((s) => s.html).join(""), rule: rules.join("") || undefined };
  }
  export function foundIndicatorsHTML(e, steps, rung) {
    const m = rungBase(rung) === "indicators" && indicatorsStep(e, steps);
    return m ? `<div class="ind-found">${m.html}</div>` : "";
  }
  export function repaintTell() {
    const e = currentEntry();
    const slot = $("tell-slot");
    const t = e && helpTarget(e);
    if (!slot || !t) return;
    const html = tellHTML(e, t);
    slot.innerHTML = html;
    // setHTML compares the next render with the body's remembered markup, so that takes the same change: a render
    // that comes out as before the pick must still know the button has moved on.
    const body = $("hint-body");
    if (body._shown) body._shown = body._shown.replace(TELL_SLOT_RE, (m, a, b) => a + html + b);
    $("guess-tell").onclick = showMeTap;
    refreshMiss();
  }
  // Opens one step, or the next piece of Pieces, as handed over and not worked out. Shared by "Show me" and by a
  // step button whose step is free.
  export function openStep(on, rung, at) {
    S.guessing = null;
    S.helpOn = null;
    focusHint(rung);
    // One piece on sale is handed over and charged, and only that one. With none on sale Pieces opens on its
    // shape, free. A solved clue shows every piece already.
    const sold = rung === "blocks" && !groupSolved(on) && pieceSold(on, at);
    // A step that opens without a price here is on the screen already (the Clue type once Pieces names it): the
    // ledger records it as given.
    if (!rungCosts(on, rung, false, at)) giveStep(on, rung);
    showHint(on, rung);
    if (sold) {
      payPiece(on, at);
      settlePiece(on, at);
    }
  }
  // Reads the entry, the question and the picks at the moment of the tap (the setHTML rule), so which of its two
  // jobs the button does is decided here, not when drawn.
  export function showMeTap(ev) {
    const on = currentEntry();
    const t = on && helpTarget(on);
    if (!t) return;
    const a = t.asked ? currentAsk() : null;
    if (lockReady(a)) {
      finishGuess(gradeGuess(a), a);
      return;
    }
    // The second click of a double-click on "Lock in" lands on the "Just tell me" the answer left behind. It is
    // the same gesture, so it starts nothing.
    if (ev && ev.detail > 1 && !armedFor(on, helpArm(t))) return;
    if (t.asked) {
      if (rungCosts(on, t.rung, true, t.step) && !confirmBlock(on, helpArm(t), ev)) return;
      finishGuess(null, a);
      return;
    }
    if (rungCosts(on, t.rung, false, t.step) && !confirmBlock(on, helpArm(t), ev)) return;
    openStep(on, t.rung, t.step);
    advanceLadder(on);
    refreshAll();
  }
  function fillHTML(e) {
    const s = fillSpec(e, FILL_LABEL);
    return `<button id="hx-entry"${s.arm ? ` data-arm="${s.arm}"` : ""} class="ghost small${
      s.cls ? " " + s.cls : ""}">${s.text}</button>`;
  }
  function fillTap(ev) {
    const on = currentEntry();
    if (revealPrice(on) > 0 && !confirmBlock(on, "fill", ev)) return;
    fillAnswer();
  }

  // Arriving at a clue asks its first free question straight away, so its words are tappable with no button in
  // between. Only ever a free question (nextQuestion), so arriving cannot move the score. It may step over a step
  // that has no question; after that, standingQuestion keeps the step in front asked.
  export function arriveAt(e) {
    const key = e ? entryKey(e) : null;
    if (key === S.arrivedAt) return;
    S.arrivedAt = key;
    if (!e || S.guessing || tourHoldsQuestions()) return;
    advanceLadder(e);
  }
  // What the panel remembers is keyed by clue ("1-down"), and every puzzle has a 1 down, so openPuzzle drops all
  // of it.
  export function forgetPanel() {
    S.guessing = S.lastGuess = S.helpOn = helpMore = S.report = null;
    S.arrivedAt = S.hintFocus = S.drag = null;
    tabPick.clear();
    rulesOpen.clear();
    disarmBlock(false);
    forgetWheels();
  }
  // The tour's welcome and "these buttons are hints" lines are teaching the row, so no question is put over them.
  function tourHoldsQuestions() {
    const line = typeof nux === "number" ? NUX_LINES[nux] : null;
    return !!line && (line.id === "welcome" || line.id === "ladder");
  }
  // The step in front is never drawn as a paid "Show me" card while it has a free question. One rule where that
  // card is drawn, not a re-ask on every path that can leave nothing on the table: with no question up, the help
  // target is asked if it can be.
  export function standingQuestion(e) {
    if (!e || S.guessing || groupSolved(e) || tourHoldsQuestions()) return null;
    if (S.wheelOn === entryKey(e)) return null;
    const t = helpTarget(e);
    if (!t || t.asked || !GUESSABLE[rungBase(t.rung)]) return null;
    return guessAsk(e, t.rung, t.step) ? { rung: t.rung, step: t.step } : null;
  }

  // The help bar, under the panel: Reveal letter and "More". Drawn from what the panel decided (st). Handlers
  // re-read the current entry when they fire (the setHTML rule).
  export function drawHelpBar(e, st) {
    // Reveal answer stands in the row where the help button has no step left to give, else in "More". "More" is
    // always in the markup, only hidden, and a report being written keeps it open.
    const { key, ann, offerFill } = st;
    // Read now, not from the draw that made st: a repaint after the last letter must not keep a Reveal answer in
    // "More" for a clue that is done.
    const solved = isEntrySolved(e);
    const escape = $("hint-escape");
    if (helpMore && helpMore !== key) helpMore = null;
    const canReveal = canCheck() && !solved;
    // Solved: the help button goes; the steps still shut are free tabs on the track.
    const helpT = ann && !groupSolved(e) ? helpTarget(e) : null;
    const fill = offerFill ? fillHTML(e) : "";
    const moreOpen = helpMore === key || !!(S.report && S.report.key === key);
    const moreHTML = (helpT ? fill : "") + reportHTML() + blogLinkHTML(e, ann);
    const escapeHTML = (helpT ? "" : fill + (fill ? " " : ""))
      + (canReveal ? letterBtnHTML(e) + " " : "")
      + `<button id="hx-more" class="ghost small" aria-expanded="${moreOpen}" >${moreOpen ? "Less \u25B4" : "More \u25BE"}</button>`
      + `<div class="help-more"${moreOpen ? "" : " hidden"}>${moreHTML}</div>`;
    // Whether Reveal letter is offered changes with every letter typed, so the button is shown or hidden in place
    // and typing never rebuilds this row.
    const toggleLetter = () => { if (canReveal) $("hx-letter").hidden = !letterOffered(e); };
    const rebuilt = setHTML(escape, escapeHTML);
    toggleLetter();
    if (rebuilt) {
      if (canReveal) $("hx-letter").onclick = letterTap;
      if (fill) $("hx-entry").onclick = fillTap;
      $("hx-more").onclick = () => {
        const on = currentEntry();
        const k = on ? entryKey(on) : null;
        helpMore = helpMore === k ? null : k;
        // Closing "More" puts an unsent report away with it.
        if (!helpMore && S.report && S.report.phase !== "sent") S.report = null;
        renderHintPanel();
      };
      bindReport();
    }
  }
  // A tap on the Letters tab. The wheel's letters are picked off the clue's own words, so the question or the
  // chosen step steps aside for it, and a note tab picked earlier lets go: one front panel at a time.
  export function lettersTap() {
    const e = currentEntry();
    if (!e || !lettersTab(e, annOf(e))) return;
    S.wheelOn = entryKey(e);
    S.guessing = null;
    S.helpOn = null;
    tabPick.delete(tabKeyOf(e));
    // Focus first, so the ring's focus outline is on the first draw and the solver can type straight away.
    const ak = $("ana-kbd");
    if (ak) focusHidden(ak);
    renderHintPanel();
  }
