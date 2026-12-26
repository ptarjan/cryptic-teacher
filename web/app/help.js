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
  // One button with two jobs (Paul 11-20, "One button"), and it lives where
  // the solver is looking: inside the question card, right under the prompt
  // (Paul, iPad: "Clicking lock in feels weird like it's in a weird place";
  // he chose the question itself, naming his pick). While words are picked
  // for the question on the table it reads Lock in “<the picked words>” and
  // is free: picks never confirm themselves ("Pick, then confirm"), so this
  // tap is the answer. A right one opens the step as worked out; a wrong one
  // opens nothing and costs nothing: the same question stays up, the words just
  // tried still picked, with one plain "Not quite" line. No red, no "wrong".
  // Taking the picks off turns the button into "Just tell me", the one way to
  // pay. With nothing picked it reads "Just tell me" and its price: the one way to pay for the
  // explanation, which reveals the CURRENT step on two taps with the armed
  // text on itself. A family question's chips are their own answer, so it
  // only ever has "Just tell me".
  //
  // A step with no question on the table (Solution, a piece handed over, a
  // step chosen on the track that has nothing to ask) carries the same button
  // in its own card, reading "Show me" and its price (nextCardHTML). The help
  // bar under the panel keeps only Reveal letter and More.
  //
  // The current step, in order: the question on the table; else the step the
  // solver last chose that had no question to ask; else the next piece of an
  // open Pieces step; else the first step not yet open that the tiers allow.
  // helpTarget is the one decider of it, and of what the button does: the
  // question card and the step card only draw what tellHTML says for it.
  // `asked` says it is a live question, whose price is the "tell" price
  // (rungCosts) and whose verdict machinery (finishGuess) does the opening.
  //
  // The button keeps the id the question's own tell button had (#guess-tell):
  // the id is what the keyboard-focus restore and the checks find it by.
  // S.helpOn is the chosen step.
  let helpMore = null;   // the entry key whose "More" is open
  export const STEP_NAMES = { indicators: "Indicator", definition: "Definition",
                       type: "Clue type", blocks: "Pieces", walkthrough: "Solution" };
  // A question on a step that is already open has been answered some other way.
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
  // The step chosen on the track that is still to open and still the help
  // button's target (helpTarget), or null: what draws its own card in front.
  export function chosenStep(e) {
    if (!S.helpOn || S.helpOn.key !== entryKey(e) || isShown(e, S.helpOn.rung)) return null;
    const t = helpTarget(e);
    return t && t.rung === S.helpOn.rung ? ladderFor(e).find((s) => s.key === S.helpOn.rung) || null : null;
  }
  const helpArm = (t) => t.asked ? t.rung + "-tell" : t.rung === "blocks" ? "blocks-" + t.step : t.rung;
  // Whether the question on the table has an answer ready to lock in: a word
  // picked in the clue. A family
  // chip is its own answer (one tap), so a choice question never has one.
  export function lockReady(a) {
    if (!a || a.choices || !S.guessing) return false;
    return S.guessing.picked.length > 0;
  }
  // The picked words as the clue reads them, shortened with an ellipsis when
  // the pick is long enough to crowd the button off a phone's width.
  const LOCK_WORDS_MAX = 26;
  function pickedWords(a) {
    const words = S.guessing.picked.slice().sort((x, y) => x - y)
      .map((i) => a.tokens[i].text).join(" ");
    return words.length > LOCK_WORDS_MAX ? words.slice(0, LOCK_WORDS_MAX - 1).trimEnd() + "\u2026" : words;
  }
  function tellHTML(e, t) {
    const name = esc(stepName(t.rung));
    const a = t.asked ? currentAsk() : null;
    // Free, so it never arms and carries no data-arm: a free control never warns.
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
  // The button's slot: a fixed id so a tap on a clue word can rewrite just the
  // button (repaintTell) without rebuilding the card around it.
  const TELL_SLOT_RE = /(<p class="tell-row" id="tell-slot">)[\s\S]*?(<\/p>)/;
  export const tellSlotHTML = (e, t) => `<p class="tell-row" id="tell-slot">${tellHTML(e, t)}</p>`;
  // The card of a step with no question: the chosen step's panel, or, with
  // nothing chosen, the next step under the notes. `front` puts it in the
  // panel in front (a chosen step is the front panel); the other is a plain
  // card below the notes. Both carry the same button for the same target.
  export function nextCardHTML(e, t, front) {
    const steps = ladderFor(e);
    const at = steps.findIndex((s) => s.key === t.rung);
    // The Pieces step not yet open: its card is where its formula is, as the
    // question would carry it (renderHintPanel's formulaAsks), so its pieces
    // can be picked even when none of them has a question to ask.
    const fm = t.rung === "blocks" && at >= 0 && steps[at].formula && !isShown(e, "blocks") && !groupSolved(e)
      ? formulaHTML(e, steps[at].formula, true) : "";
    // A right answer that led here (a step with no question to ask) still says
    // so, as it does over a question.
    const carried = front && carriedFor(e, S.lastGuess, null)
      ? carriedResultHTML(S.lastGuess, stepName(S.lastGuess.rung)) : "";
    return `<div class="${front ? "hint-step guess" : "help-next"}" data-nonask>${carried}${
      at >= 0 ? `<span class="step-label">${stepNumber(steps, t.rung)} \u00b7 ${esc(steps[at].label)}</span>` : ""}
      ${front ? foundIndicatorsHTML(e, steps, t.rung) : ""}${tellSlotHTML(e, t)}${fm}</div>`;
  }
  // Each indicator is a unit of its own on the ledger (indicatorKey), but one
  // chip and one panel on screen: the panel lists every indicator open so far
  // under the step's one heading, and while any is left the chip asks for the
  // next one, with what was found above the question.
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
    // The body's remembered markup is what setHTML compares the next render
    // with, so it takes the same change: a render that comes out as it did
    // before the pick must still know the button on screen has moved on.
    const body = $("hint-body");
    if (body._shown) body._shown = body._shown.replace(TELL_SLOT_RE, (m, a, b) => a + html + b);
    $("guess-tell").onclick = showMeTap;
    refreshMiss();
  }
  // Opens one step, or the next piece of Pieces, as handed over rather than
  // worked out. Shared by "Show me" and by a step button whose step is free.
  export function openStep(on, rung, at) {
    S.guessing = null;
    S.helpOn = null;
    focusHint(rung);
    // One piece on sale is handed over and charged, and only that one. With
    // none on sale (every piece out, or only the one held for the Solution)
    // Pieces opens on its shape, free. A solved clue shows every piece already.
    const sold = rung === "blocks" && !groupSolved(on) && pieceSold(on, at);
    // A step that opens without a price here is on the screen already (the
    // Clue type once Pieces names it): the ledger records it as given.
    if (!rungCosts(on, rung, false, at)) giveStep(on, rung);
    showHint(on, rung);
    if (sold) {
      payPiece(on, at);
      settlePiece(on, at);
    }
  }
  // Never a dead end: being told is a legitimate answer to "do you know this
  // yet?", and it costs what the step has always cost. Reads the entry, the
  // question and the picks at the moment of the tap (the setHTML rule), so
  // which of its two jobs the button does is decided here, not when drawn.
  export function showMeTap(ev) {
    const on = currentEntry();
    const t = on && helpTarget(on);
    if (!t) return;
    const a = t.asked ? currentAsk() : null;
    if (lockReady(a)) {
      finishGuess(gradeGuess(a), a);
      return;
    }
    // The second click of a double-click on "Lock in" lands on the "Just tell
    // me" the answer left behind. It is the same gesture, so it starts nothing.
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

  // Paul 11-08: "I want to be able to select words right off the bat without a
  // click and then the definition without a click." Arriving at a clue asks the
  // ladder's first free question straight away, so its words are tappable with
  // no button in between. The same nextQuestion the right-answer chain uses, so
  // the same limits hold: only a question (asking is free and charges nothing,
  // so the "no hints" score cannot move), never a rung that costs, never the
  // walkthrough, never on a solved clue. It may step over a step that has no
  // question to a later one that has; after that, standingQuestion keeps the
  // step in front asked on every render.
  export function arriveAt(e) {
    const key = e ? entryKey(e) : null;
    if (key === S.arrivedAt) return;
    S.arrivedAt = key;
    if (!e || S.guessing || tourHoldsQuestions()) return;
    advanceLadder(e);
  }
  // What the panel remembers is keyed by clue ("1-down"), and every puzzle has
  // a 1 down. Carried into the next puzzle, a question about one clue's second
  // indicator would be asked of a clue that has only one, so openPuzzle drops
  // all of it.
  export function forgetPanel() {
    S.guessing = S.lastGuess = S.helpOn = helpMore = S.report = null;
    S.arrivedAt = S.hintFocus = S.drag = null;
    tabPick.clear();
    rulesOpen.clear();
    disarmBlock(false);
    forgetWheels();
  }
  // The tour's welcome and "these buttons are hints" lines are teaching the row,
  // and a question over them would answer a lesson that was not given.
  function tourHoldsQuestions() {
    const line = typeof nux === "number" ? NUX_LINES[nux] : null;
    return !!line && (line.id === "welcome" || line.id === "ladder");
  }
  // Paul 11-27 (genius-273 13A THEOREM, "Why can't I guess the pieces"): the
  // step in front is never drawn as a paid "Show me" card while it has a free
  // question. One rule at the one place that card is drawn, rather than a re-ask
  // on every path that can leave nothing on the table (a told step, a free step
  // opened from the track, the wheel put away, a reload, coming back to the
  // clue): with no question up, the help target is asked if it can be. A step
  // the solver chose on the track, or a formula chip with nothing to ask, has
  // no question, so it stays their card. A wrong answer keeps its question on
  // the table, so a miss moves nothing either.
  export function standingQuestion(e) {
    if (!e || S.guessing || groupSolved(e) || tourHoldsQuestions()) return null;
    if (S.wheelOn === entryKey(e)) return null;
    const t = helpTarget(e);
    if (!t || t.asked || !GUESSABLE[rungBase(t.rung)]) return null;
    return guessAsk(e, t.rung, t.step) ? { rung: t.rung, step: t.step } : null;
  }

  // The help bar, under the panel: Reveal letter and "More". Drawn by
  // renderHintPanel from what it decided (st). Handlers re-read the current
  // entry when they fire (the setHTML rule), so a skipped rewrite keeps
  // working ones. The help button (see helpTarget) is not in it: it is in the
  // question, or in the card of a step with no question.
  export function drawHelpBar(e, st) {
    // Reveal letter is available at any level;
    // no "(counts against your score)" rider, because the button's own armed
    // text already says "1 hint". Reveal answer stands in the row where there
    // is no step left to show (or no explanation at all), and waits in the
    // "More" while the help button still has something to give. "More" is in the
    // markup either way, only hidden: what it holds is never news, and a
    // report being written keeps it open.
    const { key, ann, offerFill } = st;
    // Read now, not from the draw that made st: a repaint after the last letter
    // must not keep a Reveal answer in "More" for a clue that is done.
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
    // Whether Reveal letter is offered changes with every letter typed. The
    // button stays in the markup and is shown or hidden in place, so typing
    // never rebuilds the escape row.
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
  // The Letters tab on the step track (lettersTab says when a clue has it).
  // Free, never a hint. The wheel's letters are picked off the clue's own
  // words, so the question on the table, or the step chosen on the track,
  // steps aside for it, and a note tab picked earlier lets go: one front panel
  // at a time.
  export function lettersTap() {
    const e = currentEntry();
    if (!e || !lettersTab(e, annOf(e))) return;
    S.wheelOn = entryKey(e);
    S.guessing = null;
    S.helpOn = null;
    tabPick.delete(tabKeyOf(e));
    // Focus first so the ring's focus outline is on the first draw and
    // the solver can type straight away, as a tap on the disc does.
    const ak = $("ana-kbd");
    if (ak) focusHidden(ak);
    renderHintPanel();
  }
