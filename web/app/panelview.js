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
    // A guess belongs to the clue it was asked about. Moving on abandons it —
    // carrying it would mean checking an answer against a different question.
    if (S.guessing && S.guessing.key !== key) S.guessing = null;
    if (S.lastGuess && S.lastGuess.key !== key) S.lastGuess = null;
    arriveAt(e);
    // The wheel and a question never share the clue's words. Every piece Pieces sells out
    // and the whole answer an anagram: the wheel opens holding the fodder,
    // once per clue, and the question or chosen step gives way. Otherwise a
    // question (a step, a formula chip, the next question once the dealt
    // wheel is finished) or a step chosen on the track while the wheel is
    // open puts the wheel away, since that step's card carries the help
    // button and the wheel would hide it; the Letters tab bringing the
    // wheel to the front puts both away (lettersTap).
    if (!isEntrySolved(e) && isShown(e, "blocks") && !piecesToSell(e) && !wheelDealt.has(key) && dealWheel(e, ann)) {
      S.guessing = null;
      S.helpOn = null;
    } else if (S.wheelOn === key && ((S.guessing && S.guessing.key === key) || chosenStep(e))) S.wheelOn = null;
    // Computed before the rungs are drawn, not after them: an earlier rung's
    // verdict has to know whether the clue line above is currently a set of
    // buttons, and that is only knowable from the question being asked now.
    let ask = S.guessing ? guessAsk(e, S.guessing.rung, S.guessing.step) : null;
    if (S.guessing && (!ask || staleAsk(e))) { S.guessing = null; ask = null; }
    const due = !groupSolved(e) && standingQuestion(e);
    if (due) {
      S.guessing = { key, rung: due.rung, step: due.step, picked: [] };
      ask = guessAsk(e, due.rung, due.step);
    }
    return ask;
  }

  // How much of an open step has been handed over, or null for a step shown whole. pacedStep draws it.
  //
  // The blocks rung as much of it as has been handed over. A solved clue
  // gets the lot: its score is settled, and the rest of the ladder is free
  // from that moment, so there is nothing left for the pacing to protect.
  function paceOf(e, steps, s, finished, formulaAsks) {
    // Each fact once: with the blocks listed above, the walkthrough keeps only
    // how they join, after the pieces Pieces has not shown (the one held
    // back for the Solution, and any not bought), so every piece is told
    // somewhere and none twice.
    if (s.key === "walkthrough" && s.afterBlocks && isShown(e, "blocks")) {
      const bs = steps.find((x) => x.key === "blocks");
      return { rest: finished || !bs || !bs.pieces ? [] : bs.pieces.filter((_, k) => !pieceOut(e, k)) };
    }
    // Once the blocks rung is open it draws the same formula, as taps.
    if (s.key === "type" && s.formula) return { picture: !isShown(e, "blocks") && !formulaAsks };
    if (s.key !== "blocks" || !s.pieces) return null;
    return {
      // The pieces that are out, in clue order, however they came out: the
      // count reaching them, or a chip in the formula taking them early.
      out: s.pieces.filter((_, k) => finished || pieceOut(e, k)),
      // The piece held back is the Solution's: a line says so, in its place.
      held: !finished && lastPiece(e) >= 0,
      // The type rung already named and explained the mechanism when it is open.
      mechanism: !isShown(e, "type") || !!s.leadAlways
    };
  }

  // The notes of the open steps.
  //
  // Revealed rungs always read in ladder order and keep their ladder
  // number, whatever order they were asked for in. The numbering is the
  // teaching sequence, not a click log — a solver who took 4 before 2 has
  // still met them as steps 2 and 4, and gaps in the numbers show what
  // they skipped.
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
        // The verdict reads above the rung it judged: you find out whether you
        // were right, and then you are told, in that order. It keeps the marked
        // clue with it, so what you pointed at and what was actually there can
        // be read side by side against the explanation, for as long as you like.
        verdict: !!S.lastGuess && keys.includes(S.lastGuess.rung),
        won: keys.every((k) => earnedRungs(e).indexOf(k) >= 0),
        rules: rulesOpen.has(entryKey(e) + "|" + s.key),
        // The verdict travels with the rung it judged, so the anchor goes round
        // both: you were told whether you were right, and then told why.
        focus: keys.includes(S.hintFocus)
      });
    });
    return notes;
  }

  // The track: every step this clue has, in step order. Open steps are
  // filled (starred when the solver worked them out), available ones are
  // outlined, later tiers are dim. The current step, the one "Show me"
  // acts on, wears the heavier outline. A step button only chooses: it
  // never spends, so it never arms (see setButtons).
  function trackOf(e, ann, steps, { finished, pendingFront, ask, chosen, target, wheel }) {
    const track = [];
    // Every unlocked rung is offered at once, not just the next one: wanting
    // the indicators shouldn't mean being handed the definition on the way,
    // since working out where the definition sits is most of the skill. The
    // recommended one still leads and still says "hint N", so the taught path
    // costs one obvious click and a sideways move costs one deliberate one.
    // Rungs from a later tier are shown but disabled rather than hidden — the
    // ladder has a shape and the solver should be able to see it coming.
    // A question on the table does not close the row. The rungs are not a
    // quiz, they are a ladder you are standing on, and a solver who wants a
    // different step is not cheating their way past this one — they have
    // decided this is not the question they needed. Taking another rung
    // abandons the guess and charges for the rung, which is what it would have
    // cost anyway; the abandoned question was never answered, so nothing is
    // earned by walking away from it.
    const open = steps.filter((s) => !isShown(e, s.key) && rungAvailable(e, steps, s.key));
    // The rest of the Pieces step is not a button: the blank chips in its
    // formula are, and "Show me" fills the current one (helpTarget).
    const left = !finished && isShown(e, "blocks") ? piecesToSell(e) : 0;
    const hue = { indicators: "ind", definition: "def", type: "typ", blocks: "blk", walkthrough: "sol" };
    // The step in front, as helpTarget picks it: a Clue type step the others
    // have made free (typeOnScreen) is a free tab, never the lead.
    const leadStep = open.find((s) => !(s.key === "type" && typeOnScreen(e)));
    const lead = leadStep ? leadStep.key : null;
    // The Letters tab sits after Clue type, ahead of Pieces and Solution
    // (or last, on a clue with neither). Selected while the wheel is the
    // front panel. Not a step: it opens nothing and costs nothing, so it is
    // never "avail", "open" or "locked".
    const lettersSel = pendingFront && !ask && !chosen && wheel;
    let letters = lettersTab(e, ann) ? { wheel: true, tab: true, sel: lettersSel,
      label: "Letters: shuffle the clue's letters on a wheel, free",
      cls: "step letters ltr" + (lettersSel ? " sel" : ""),
      title: "Free: shuffle the letters on a wheel", text: "Letters" } : null;
    // Every indicator unit is one chip (indicatorGroup): it stands for the
    // unit asked or chosen, else the first still shut, until all are open,
    // and then for the panel that lists them.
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
      // The accessible name is the rung's own, the same for every clue: only
      // the visible "+" says more remain, and only once one is bought.
      const label = s.label;
      // Open, however it opened (worked out or paid for): the same tick.
      if (isShown(e, s.key)) {
        const worked = earnedRungs(e).indexOf(s.key) >= 0;
        const tab = true, sel = !pendingFront && s.key === selectedStep(e);
        track.push({ note: s.key, tab, sel, label: s.label, cls: "step open" + (worked ? " worked" : "") + (sel ? " sel" : "") + tint,
          text: "\u2713 " + name,
          title: worked ? "Worked out: tap to see its note" : "Open: tap to see its note" });
        return;
      }
      // Solved: every step left is a free tab, the same as the open ones
      // beside it. Tapping it opens the step and shows it (openStep: a
      // solved clue's count is frozen, so nothing arms and nothing is asked).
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
    // The ladder is free, and asks nothing, only once the whole clue is in:
    // every leg of a linked one (groupSolved), the same test rungCosts prices
    // its steps by. One leg filled by its crossers leaves the steps paid, so
    // they keep their questions and their help button; free tabs there would
    // be taps that rungCosts still charges for, and nothing would open.
    const finished = groupSolved(e);
    const view = { key, steps, solved, finished, ask, silence: null, notes: [], track: [], question: null, card: null,
                   wheel: false, pendingFront: false, tapping: false, offerFill: false };
    if (!ann) {
      // Two different silences, and telling them apart is the whole point.
      // "Not annotated yet" promises a ladder that is coming; a clue the paper
      // printed blank has no ladder ever, because there is no clue. Say which,
      // or the reader hunts the grid for wordplay that was never printed.
      // clue.missing is written by the fetchers off has_words — see fetch_puzzle.
      // A blank clue printed on purpose still yields its answer, and saying
      // only "the space came through empty" leaves the reader staring at an
      // answer with no reason for it. clue.missingNote is where a person writes
      // that reason; the annotation queue cannot, having no words to read.
      view.silence = e.clue.redacted ? "redacted" : e.clue.missing ? "missing" : "unexplained";
      // Whether Reveal answer is on offer, drawn in the help bar.
      view.offerFill = canCheck() && !solved;
      return view;
    }
    const target = helpTarget(e);
    // The wheel is the Letters tab's panel and sits where the question would,
    // under whatever the ladder has shown: while it is open there is no
    // question (see settleAsk).
    const wheel = S.wheelOn === key && lettersTab(e, ann);
    // One panel at a time, like tabs. A question or the wheel on the table
    // is the front panel until a step's tab is picked; with nothing pending
    // the front panel is the picked step's note, else the last one opened.
    const chosenAt = !finished && !ask ? chosenStep(e) : null, chosen = chosenAt ? chosenAt.key : null;
    const pendingFront = !finished && !!(ask || wheel || chosen) && !pickedStep(e);
    const tapping = !!(ask && !ask.choices && holder === e && pendingFront);
    // Before the Pieces step is open, the card that leads to it carries the
    // formula itself, its blank chips the pieces to pick (one copy: the type
    // step's picture gives way to it). Whatever that card is: the question,
    // or, when no piece has a question to ask (the lone piece is all the
    // clue has left, so pointing at it is no question), the step's "Show
    // me" card. The pieces are there to pick either way.
    const frontRung = finished ? null : ask ? S.guessing.rung : (target || {}).rung;
    const formulaAsks = frontRung === "blocks" && !isShown(e, "blocks");
    Object.assign(view, { wheel, pendingFront, tapping });
    view.notes = notesOf(e, steps, { finished, pendingFront, formulaAsks });
    // A rung that has been asked for but not yet handed over: the solver is
    // being asked to point at the words first. It goes last in the body, under
    // everything they have already bought, because that is where the next
    // thing to do has always been.
    if (ask) {
      const { rung, step } = S.guessing, at = steps.findIndex((s) => s.key === rung);
      view.question = {
        rung, step, number: stepNumber(steps, rung), label: steps[at].label, inClue: holder === e,
        formula: (formulaAsks && steps[at].formula) || null,
        // How the last lock-in went heads the next question, whose panel is
        // now the one in front (carriedResultHTML).
        carried: carriedFor(e, S.lastGuess, S.guessing)
      };
    } else if (chosen) {
      // A step chosen on the track that has no question to ask: its panel is
      // its card, with the help button in it, since there is no note to read yet.
      if (!wheel) view.card = { target, front: true };
    } else if (!finished && target) {
      // No question and no chosen step: the current step still has its button,
      // in a card of its own under the notes (the only place it is drawn).
      view.card = { target, front: false };
    }
    view.track = trackOf(e, ann, steps, { finished, pendingFront, ask, chosen, target, wheel });
    // Offered once the building blocks are up, not only once the whole ladder
    // is: the blocks spell the answer out piece by piece, so a solver who has
    // just assembled it is being made to copy their own work into the grid
    // square by square. Still offered last, under the rungs,
    // because it is the way out of the clue rather than a step in it.
    view.offerFill = !ask && canCheck() && !solved && (steps.every((s) => isShown(e, s.key)) || isShown(e, "blocks"));
    return view;
  }
