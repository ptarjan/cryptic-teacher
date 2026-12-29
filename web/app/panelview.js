// What the hint panel shows, as plain data: panel.js draws it. Nothing here touches the page.
import { S } from "./state.js";
import { annOf, entryKey, holderOf } from "./entry.js";
import { lastPiece, pieceOut, piecesToSell } from "./pieces.js";
import { nuxFreeRung } from "./newcomer.js";
import { canCheck, groupSolved, isEntrySolved } from "./check.js";
import {
  isShown, pickedStep, rulesOpen, rungAvailable, rungBase, selectedStep, stepNumber, typeOnScreen
} from "./steps.js";
import { dealWheel, lettersTab, wheelDealt } from "./wheel.js";
import { guessAsk } from "./ask.js";
import { carriedFor, earnedRungs } from "./guess.js";
import {
  arriveAt, chosenStep, helpTarget, indicatorGroup, indicatorsStep, staleAsk, standingQuestion, STEP_NAMES
} from "./help.js";

  // Which question is on the table for this clue: the one asked and still good, or the one the step in front asks
  // (its guessAsk), or null. It changes what the app remembers (S), and draws nothing.
  export function settleAsk(e, ann) {
    const key = entryKey(e);
    if (!ann) { S.arrivedAt = key; return null; }
    // A guess belongs to the clue it was asked about: kept, it would check an answer against a different question.
    if (S.guessing && S.guessing.key !== key) S.guessing = null;
    if (S.lastGuess && S.lastGuess.key !== key) S.lastGuess = null;
    arriveAt(e);
    // The wheel and a question never share the clue's words. Once Pieces has nothing left to sell on an anagram of
    // the whole answer, the wheel opens, once per clue, and the question or chosen step gives way. Otherwise a
    // question, or a step chosen on the track, puts an open wheel away, since the wheel would hide its help
    // button. The Letters tab puts both away (lettersTap).
    if (!isEntrySolved(e) && isShown(e, "blocks") && !piecesToSell(e) && !wheelDealt.has(key) && dealWheel(e, ann)) {
      S.guessing = null;
      S.helpOn = null;
    } else if (S.wheelOn === key && ((S.guessing && S.guessing.key === key) || chosenStep(e))) S.wheelOn = null;
    let ask = S.guessing ? guessAsk(e, S.guessing.rung, S.guessing.step) : null;
    if (S.guessing && (!ask || staleAsk(e))) { S.guessing = null; ask = null; }
    const due = !groupSolved(e) && standingQuestion(e);
    if (due) {
      S.guessing = { key, rung: due.rung, step: due.step, picked: [] };
      ask = guessAsk(e, due.rung, due.step);
    }
    return ask;
  }

  // How much of an open step has been handed over, or null for a step shown whole. pacedStep draws it. A solved
  // clue gets the lot: its score is settled.
  function paceOf(e, steps, s, finished, formulaAsks) {
    // Each fact once: with the blocks listed in their own step, the walkthrough keeps how they join, after only
    // the pieces Pieces has not shown.
    if (s.key === "walkthrough" && s.afterBlocks && isShown(e, "blocks")) {
      const bs = steps.find((x) => x.key === "blocks");
      return { rest: finished || !bs || !bs.pieces ? [] : bs.pieces.filter((_, k) => !pieceOut(e, k)) };
    }
    // Once the blocks step is open, or its card is up, that draws the same formula, as taps.
    if (s.key === "type" && s.formula) return { picture: !isShown(e, "blocks") && !formulaAsks };
    if (s.key !== "blocks" || !s.pieces) return null;
    return {
      // The pieces that are out, in clue order, however they came out: the count reaching them, or a chip in the
      // formula taking them early.
      out: s.pieces.filter((_, k) => finished || pieceOut(e, k)),
      // The piece held back is the Solution's: a line says so, in its place.
      held: !finished && lastPiece(e) >= 0,
      // When the type step is open it has already named and explained the mechanism.
      mechanism: !isShown(e, "type") || !!s.leadAlways
    };
  }

  // The notes of the open steps, always in ladder order and with their ladder number, whatever order they were
  // asked for in: the numbering is the teaching sequence, not a click log.
  function notesOf(e, steps, { finished, pendingFront, formulaAsks }) {
    const notes = [];
    steps.forEach((step) => {
      if (!isShown(e, step.key)) return;
      // The indicators open so far are one panel, drawn at the first of them.
      let s = step, keys = [step.key];
      if (rungBase(step.key) === "indicators") {
        s = indicatorsStep(e, steps);
        if (s.key !== step.key) return;
        keys = indicatorGroup(e, steps).shown.map((x) => x.key);
      }
      notes.push({
        step: s, keys, number: stepNumber(steps, s.key),
        pace: paceOf(e, steps, s, finished, formulaAsks),
        hidden: pendingFront || !keys.includes(selectedStep(e)),
        // The verdict reads above the step it judged: whether you were right, and then why.
        verdict: !!S.lastGuess && keys.includes(S.lastGuess.rung),
        won: keys.every((k) => earnedRungs(e).indexOf(k) >= 0),
        rules: rulesOpen.has(entryKey(e) + "|" + s.key),
        // The scroll anchor goes round both the verdict and the note.
        focus: keys.includes(S.hintFocus)
      });
    });
    return notes;
  }

  // The track: every step this clue has, in step order. Open steps are filled, available ones outlined, later
  // tiers dim. The current step, the one the help button acts on, wears the heavier outline. A step button only
  // chooses: it never spends, so it never arms (see setButtons).
  function trackOf(e, ann, steps, { finished, pendingFront, ask, chosen, target, wheel }) {
    const track = [];
    // Every unlocked step is offered at once, not just the next one: wanting the indicators should not mean being
    // handed the definition on the way. Steps from a later tier are shown disabled, not hidden, so the solver can
    // see them coming. A question on the table does not close the row: choosing another step abandons it, and
    // nothing is earned by that.
    const open = steps.filter((s) => !isShown(e, s.key) && rungAvailable(e, steps, s.key));
    // The rest of the Pieces step is not a button here: the blank chips in its formula are, and "Show me" fills
    // the current one (helpTarget).
    const left = !finished && isShown(e, "blocks") ? piecesToSell(e) : 0;
    const hue = { indicators: "ind", definition: "def", type: "typ", blocks: "blk", walkthrough: "sol" };
    // The step in front, as helpTarget picks it: a Clue type step the others have made free (typeOnScreen) is a
    // free tab, never the lead.
    const leadStep = open.find((s) => !(s.key === "type" && typeOnScreen(e)));
    const lead = leadStep ? leadStep.key : null;
    // The Letters tab sits ahead of Pieces and Solution (or last, on a clue with neither). It is not a step: it
    // opens nothing and costs nothing, so it is never "avail", "open" or "locked".
    const lettersSel = pendingFront && !ask && !chosen && wheel;
    let letters = lettersTab(e, ann) ? { wheel: true, tab: true, sel: lettersSel,
      label: "Letters: shuffle the clue's letters on a wheel, free",
      cls: "step letters ltr" + (lettersSel ? " sel" : ""),
      title: "Free: shuffle the letters on a wheel", text: "Letters" } : null;
    // Every indicator unit is one chip (indicatorGroup): it stands for the unit asked or chosen, else the first
    // still shut, and once all are open for the panel that lists them.
    const same = (a, b) => a === b || (!!a && !!b && rungBase(a) === "indicators" && rungBase(b) === "indicators");
    const inds = indicatorGroup(e, steps);
    steps.forEach((step) => {
      let s = step, more = "";
      if (rungBase(step.key) === "indicators") {
        if (step.key !== inds.units[0].key) return;
        const busy = [ask && S.guessing.rung, chosen, target && target.rung]
          .find((r) => same(r, "indicators") && !isShown(e, r));
        s = inds.left.find((x) => x.key === busy) || inds.left[0] || inds.shown[0];
        // Some open and some left: the chip says more remain, never how many.
        if (inds.shown.length && inds.left.length) more = " more";
      }
      if (letters && (s.key === "blocks" || s.key === "walkthrough")) { track.push(letters); letters = null; }
      const name = (STEP_NAMES[rungBase(s.key)] || s.label) + (more ? " +" : "");
      const tint = (hue[rungBase(s.key)] ? " " + hue[rungBase(s.key)] : "") + more;
      // The accessible name is the step's own: only the visible "+" says more remain, and only once one is open.
      const label = s.label;
      // The same tick however it opened, worked out or paid for.
      if (isShown(e, s.key)) {
        const worked = earnedRungs(e).indexOf(s.key) >= 0;
        const tab = true, sel = !pendingFront && s.key === selectedStep(e);
        track.push({ note: s.key, tab, sel, label: s.label, cls: "step open" + (worked ? " worked" : "") + (sel ? " sel" : "") + tint,
          text: "\u2713 " + name,
          title: worked ? "Worked out: tap to see its note" : "Open: tap to see its note" });
        return;
      }
      // Solved: every step left is a free tab. Tapping it opens the step (openStep), and nothing arms or is asked.
      if (finished) {
        track.push({ rung: s.key, label, tab: true, sel: false,
          cls: "step avail" + tint, text: name, title: "Free now: tap to see this step" });
        return;
      }
      if (open.includes(s)) {
        const front = pendingFront && (ask ? S.guessing.rung === s.key : chosen === s.key);
        track.push({ rung: s.key, label, tab: true,
          sel: front, cls: "step avail" + tint + (same(s.key, lead) && !left ? " lead" : "")
            + (target && same(target.rung, s.key) ? " cur" + (front ? " sel" : "") : "")
            + (same(s.key, lead) && !left && nuxFreeRung(e, s.key, finished) ? " rung-point" : ""),
          text: name });
        return;
      }
      track.push({ label, cls: "step locked" + tint, disabled: true, text: "– " + name,
        title: "Open the hints above first — this one would give them away" });
    });
    if (letters) track.push(letters);
    return track;
  }

  // Everything the panel shows for a clue that is not on paper: `steps` its ladder and `ask` its question (settleAsk).
  // It only reads, and what it returns is data: no element, no handler.
  export function panelView(e, steps, ask) {
    const key = entryKey(e), ann = annOf(e), holder = holderOf(e), solved = isEntrySolved(e);
    // The ladder is free, and asks nothing, only once every leg of a linked clue is in (groupSolved), the same
    // test rungCosts prices its steps by. With one leg filled the steps still cost, so they keep their questions
    // and their help button.
    const finished = groupSolved(e);
    const view = { key, steps, solved, finished, ask, silence: null, notes: [], track: [], question: null, card: null,
                   wheel: false, pendingFront: false, tapping: false, offerFill: false,
                   back: null, allOpen: false };
    if (!ann) {
      // Three different silences: "not annotated yet" promises a ladder that is coming, but a redacted clue, or
      // one the paper printed blank, never gets one. clue.missing is written by the fetchers off has_words
      // (tools/puzzle_io.py); clue.unsourced marks one it did print, whose words and answer we do not have. clue.missingNote is where a person writes why a clue was left blank.
      view.silence = e.clue.redacted ? "redacted" : e.clue.unsourced ? "unsourced" : e.clue.missing ? "missing" : e.clue.lines ? "loose" : "unexplained";
      view.offerFill = canCheck() && !solved && !e.clue.unsourced;
      return view;
    }
    const target = helpTarget(e);
    // The wheel is the Letters tab's panel and sits where the question would: while it is open there is no
    // question (settleAsk).
    const wheel = S.wheelOn === key && lettersTab(e, ann);
    // One panel at a time, like tabs. A question, the wheel or a chosen step is the front panel until a note's tab
    // is picked; with none of them, it is the picked step's note, else the last one opened.
    const chosenAt = !finished && !ask ? chosenStep(e) : null, chosen = chosenAt ? chosenAt.key : null;
    const pendingFront = !finished && !!(ask || wheel || chosen) && !pickedStep(e);
    const tapping = !!(ask && !ask.choices && holder === e && pendingFront);
    // Before the Pieces step is open, the card that leads to it (its question, or its "Show me" card when no piece
    // can be asked about) carries the formula, its blank chips the pieces to pick. The type step's picture then
    // gives way, so there is one copy.
    const frontRung = finished ? null : ask ? S.guessing.rung : (target || {}).rung;
    const formulaAsks = frontRung === "blocks" && !isShown(e, "blocks");
    Object.assign(view, { wheel, pendingFront, tapping });
    view.notes = notesOf(e, steps, { finished, pendingFront, formulaAsks });
    if (ask) {
      const { rung, step } = S.guessing, at = steps.findIndex((s) => s.key === rung);
      view.question = {
        rung, step, number: stepNumber(steps, rung), label: steps[at].label, inClue: holder === e,
        formula: (formulaAsks && steps[at].formula) || null,
        // How the last lock-in went heads the next question, now the panel in front (carriedResultHTML).
        carried: carriedFor(e, S.lastGuess, S.guessing)
      };
    } else if (chosen) {
      // A chosen step with no question to ask: its panel is its card, with the help button in it.
      if (!wheel) view.card = { target, front: true };
    } else if (!finished && target) {
      // The current step still has its button, in a card of its own under the notes.
      view.card = { target, front: false };
    }
    // The words of the clue take no taps behind a note, and none once every step is open: the panel says what is
    // next. `back` names the tab the note is in front of.
    if (!finished && !pendingFront && (ask || wheel || chosen)) {
      view.back = ask || !wheel ? STEP_NAMES[rungBase(ask ? S.guessing.rung : chosen)] : "Letters";
    }
    view.allOpen = !finished && !solved && !ask && !wheel && !target;
    view.track = trackOf(e, ann, steps, { finished, pendingFront, ask, chosen, target, wheel });
    // Offered once the pieces are up, not only the whole ladder: a solver who has just assembled the answer should
    // not have to copy it in square by square.
    view.offerFill = !ask && canCheck() && !solved && (steps.every((s) => isShown(e, s.key)) || isShown(e, "blocks"));
    return view;
  }
