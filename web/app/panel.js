// The hint panel.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc } from "./text.js";
import { annOf, entryKey, holderOf, tag } from "./entry.js";
import { lastPiece, pieceOut, piecesToSell } from "./pieces.js";
import { clueText } from "./marks.js";
import { nuxFreeRung, spotlightDraw } from "./newcomer.js";
import { voteRowHTML, voteTarget, wireVotes } from "./votes.js";
import { paperHides } from "./paper.js";
import { currentLight } from "./model.js";
import { clueMarks } from "./clues.js";
import { currentEntry } from "./select.js";
import { focusHidden } from "./typing.js";
import { canCheck, groupSolved, isEntrySolved, noHintsSolve } from "./check.js";
import {
  ANSWER_RUNG, formulaHTML, isShown, pickedStep, rulesOpen, rungAvailable, rungBase, selectedStep, shownRungs,
  stepNumber, typeOnScreen
} from "./steps.js";
import { ladderFor } from "./ladder.js";
import { letterBtnHTML, letterOffered, letterTap } from "./ledger.js";
import {
  dealRing, dealWheel, lettersTab, playRingFlip, ring, ringTileRects, tapRingTile, toggleRingWord, wheelDealt,
  wheelHTML
} from "./wheel.js";
import { gradeChoice, guessAsk, pickableClueHTML, tokensOfClue } from "./ask.js";
import {
  carriedFor, carriedResultHTML, earnedRungs, finishGuess, guessHTML, hintStepHTML, paintPicked, patternHTML,
  verdictHTML
} from "./guess.js";
import { setButtons, setHTML } from "./redraw.js";
import {
  arriveAt, chosenStep, currentAsk, drawHelpBar, foundIndicatorsHTML, helpTarget, indicatorGroup, indicatorsStep,
  nextCardHTML, showMeTap, staleAsk, standingQuestion, STEP_NAMES, stepName, tellSlotHTML
} from "./help.js";

  // The marks the clue line was last drawn with — see the entrance animation in
  // renderHintPanel.
  let lastMarkSig = null;
  // Where a clue's hints are read off a blog, or it has none of ours at all,
  // the blogger's own write-up is one tap away, beside the other ways out of a
  // clue. The badge says whose marks the rungs were built from, the way
  // "unverified answers" says whose answers the checker uses.
  export function blogLinkHTML(e, ann) {
    if (!S.P.blog || (ann && !ann.fromBlog) || e.clue.missing) return "";
    return `<a class="blog-link small" href="${esc(S.P.blog.url)}" target="_blank" rel="noopener">Full explanation on ${esc(S.P.blog.name)} →</a>`;
  }
  // Credits the blog with what it marked and nothing else: a definition, a type,
  // indicators or a block read off the letters (ann.inferred, block.inferred) are
  // said to be ours, and a clue whose hints are all ours is not badged with the blog's name.
  function blogHintsBadge(ann) {
    const name = esc(S.P.blog.name);
    const ours = (ann.inferred || []).includes("type");
    const ourDef = (ann.inferred || []).includes("definitions");
    const ourInds = (ann.inferred || []).includes("indicators");
    const ourBlocks = ann.blocks.some((b) => b.inferred);
    const theirs = !!(((ann.definitions || []).length && !ourDef) || (ann.indicators.length && !ourInds) || ann.blocks.some((b) => !b.inferred) || (ann.type.length && !ours));
    const items = [ourDef && "definition", ours && "clue type", ourInds && "indicators", ourBlocks && (ann.blocks.every((b) => b.inferred) ? "pieces" : "some pieces")].filter(Boolean);
    const which = (items.length > 1 ? items.slice(0, -1).join(", ") + " and " + items[items.length - 1] : items[0]) || "clue type";
    const are = ourBlocks || ourInds || items.length > 1 ? "are" : "is";
    if (!theirs) return ` <span class="badge auto letters" title="We haven't explained this clue ourselves yet, and ${name} marked nothing in it. Its ${which} ${are} worked out from the letters of the clue and the answer.">hints from the letters</span>`;
    const what = ourDef || ours || ourInds || ourBlocks ? `what ${name} marked in its write-up, put into our own words. The ${which} ${are} not ${name}'s: worked out from the letters of the clue and the answer`
      : `the definition and clue type that ${name} marked in its write-up, put into our own words`;
    // Provisional, and says so: once we annotate the clue, with_blog_facts drops
    // the blog's facts and our own ladder takes this one's place.
    return ` <span class="badge auto blog" title="We haven't explained this clue ourselves yet. These hints are ${what}. Our own full hint replaces them once we write it.">hints via ${name} · ours to come</span>`;
  }

  export function renderHintPanel() {
    const e = currentEntry();
    const panel = $("hint-panel");
    if (!e) {
      S.arrivedAt = null;
      // A square only an unclued light covers has no clue to hint at, but it
      // still has the escape hatch.
      const light = currentLight();
      if (!light) { panel.classList.add("hidden"); return; }
      panel.classList.remove("hidden");
      S.guessing = null;
      ["hint-pattern", "hint-meter", "hint-body", "hint-vote"].forEach((id) => setHTML($(id), ""));
      setHTML($("hint-clue"), `<span class="entry-tag">Unclued</span>`);
      setButtons($("hint-track"), []);
      setButtons($("hint-next"), []);
      const open = canCheck() && !paperHides() && light.some((c) => c.letter !== c.sol);
      if (setHTML($("hint-escape"), open ? letterBtnHTML(null) : "") && open) {
        $("hx-letter").onclick = letterTap;
      }
      if (open) $("hx-letter").hidden = !letterOffered(null);
      return;
    }
    panel.classList.remove("hidden");

    const holder = holderOf(e);
    const ann = annOf(e);
    const key = entryKey(e);
    const level = shownRungs(e).filter((r) => r !== ANSWER_RUNG).length;

    const solved = isEntrySolved(e);
    // The ladder is free, and asks nothing, only once the whole clue is in:
    // every leg of a linked one (groupSolved), the same test rungCosts prices
    // its steps by. One leg filled by its crossers leaves the steps paid, so
    // they keep their questions and their help button; free tabs there would
    // be taps that rungCosts still charges for, and nothing would open.
    const finished = groupSolved(e);
    // The nod lands beside the clue as well as on the grid. celebrateSolve tints
    // the cells for 450ms, which is a thing you miss entirely if you were reading
    // the clue while you typed the last letter into it.
    // So this one does not expire: it is a standing mark that
    // the clue is out, and arriving late still finds it. A clue solved with
    // nothing bought gets the gold star, anything else the green check — the
    // same glyph and the same two tiers the clue list uses, so one mark means
    // one thing wherever it is drawn.
    let clueLine = S.jigsaw ? "" : `<span class="entry-tag">${e.offGrid ? "Off the grid" : tag(e)}</span>`;
    if (solved) {
      const clean = noHintsSolve(e);
      clueLine += `<span class="clue-done${clean ? " clean" : ""}" title="${
        clean ? "Solved with no hints at all" : "Solved"}">${clean ? "★" : "✓"}</span>`;
    }
    if (holder !== e && !S.jigsaw) clueLine += `<span class="muted">(one answer whose letters are divided between ${tag(e)} and ${tag(holder)}; its clue is printed at ${tag(holder)} and shown here) </span>`;
    // The strip shows the grid's letters in the clue's squares: in a jigsaw,
    // where the answer goes.
    setHTML($("hint-pattern"), S.jigsaw || e.offGrid ? "" : patternHTML(e));
    // On paper the panel is the clue and its letters, and nothing that could
    // say whether they are right: no meter, no ladder, no reveal, no vote.
    if (paperHides()) {
      S.guessing = null;
      S.arrivedAt = key;
      setHTML($("hint-clue"), clueLine + pickableClueHTML(holder, null, [], null));
      ["hint-meter", "hint-body", "hint-escape", "hint-vote"].forEach((id) => setHTML($(id), ""));
      setButtons($("hint-track"), []);
      setButtons($("hint-next"), []);
      return;
    }

    // A report is about the clue it was started on, and moving on abandons it —
    // the same rule the guess follows, for the same reason.
    if (S.report && S.report.key !== key) S.report = null;
    // The meter sentence is gone: the track shows which steps are open and
    // worked out, and the score bar carries the hint count. What was a hint
    // in this clue's own words (a revealed letter, a charged step) is summed
    // there, so the panel does not say it a second time.
    const trackSpec = [];

    const body = $("hint-body");
    const next = $("hint-next");
    let bodyHTML = "", pendingHTML = "", pendingFront = false;
    let ask = null, tapping = false, chosen = null;
    // Whether Reveal answer is on offer: decided below, drawn in the help bar.
    let offerFill = false;

    if (!ann) {
      S.arrivedAt = key;
      // Two different silences, and telling them apart is the whole point.
      // "Not annotated yet" promises a ladder that is coming; a clue the paper
      // printed blank has no ladder ever, because there is no clue. Say which,
      // or the reader hunts the grid for wordplay that was never printed.
      // clue.missing is written by the fetchers off has_words — see fetch_puzzle.
      // A blank clue printed on purpose still yields its answer, and saying
      // only "the space came through empty" leaves the reader staring at an
      // answer with no reason for it. clue.missingNote is where a person writes
      // that reason; the annotation queue cannot, having no words to read.
      bodyHTML = e.clue.redacted
        ? `<div class="hint-step"><p class="muted">This clue is redacted by the puzzle’s own device
        (see the preamble), so there is no wordplay to explain.
        ${canCheck() ? "You can reveal the answer below." : ""}</p></div>`
        : e.clue.missing
        ? `<div class="hint-step"><p class="muted">The paper printed this clue blank —
        the space was empty in every copy, not just yours. ${e.clue.missingNote
          ? esc(e.clue.missingNote)
          : "Nothing was left to solve with, so there is no wordplay to explain."}
        ${canCheck() ? "You can reveal the answer below." : ""}</p></div>`
        : `<div class="hint-step"><p class="muted">This clue hasn’t been explained yet
        (<span class="badge auto">answers only</span>), so it has no hints.
        You can still check your letters${canCheck() ? " and reveal the answer below" : ""}.</p></div>`;
      offerFill = canCheck() && !solved;
    } else {
      // Revealed rungs always read in ladder order and keep their ladder
      // number, whatever order they were asked for in. The numbering is the
      // teaching sequence, not a click log — a solver who took 4 before 2 has
      // still met them as steps 2 and 4, and gaps in the numbers show what
      // they skipped.
      const steps = ladderFor(e);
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
      if (!solved && isShown(e, "blocks") && !piecesToSell(e) && !wheelDealt.has(key) && dealWheel(e, ann)) {
        S.guessing = null;
        S.helpOn = null;
      } else if (S.wheelOn === key && ((S.guessing && S.guessing.key === key) || chosenStep(e))) S.wheelOn = null;
      // Computed before the rungs are drawn, not after them: an earlier rung's
      // verdict has to know whether the clue line above is currently a set of
      // buttons, and that is only knowable from the question being asked now.
      ask = S.guessing ? guessAsk(e, S.guessing.rung, S.guessing.step) : null;
      if (S.guessing && (!ask || staleAsk(e))) { S.guessing = null; ask = null; }
      const due = !finished && standingQuestion(e);
      if (due) {
        S.guessing = { key, rung: due.rung, step: due.step, picked: [] };
        ask = guessAsk(e, due.rung, due.step);
      }
      // One panel at a time, like tabs. A question or the wheel on the table
      // is the front panel until a step's tab is picked; with nothing pending
      // the front panel is the picked step's note, else the last one opened.
      chosen = !finished && !ask ? chosenStep(e) : null;
      pendingFront = !finished && !!(ask || (S.wheelOn === key && lettersTab(e, ann)) || chosen) && !pickedStep(e);
      tapping = !!(ask && !ask.choices && S.guessing && holder === e && pendingFront);
      // The blocks rung as much of it as has been handed over. A solved clue
      // gets the lot: its score is settled, and the rest of the ladder is free
      // from that moment, so there is nothing left for the pacing to protect.
      // Before the Pieces step is open, the card that leads to it carries the
      // formula itself, its blank chips the pieces to pick (one copy: the type
      // step's picture gives way to it). Whatever that card is: the question,
      // or, when no piece has a question to ask (the lone piece is all the
      // clue has left, so pointing at it is no question), the step's "Show
      // me" card. The pieces are there to pick either way.
      const frontRung = finished ? null : ask ? S.guessing.rung : (helpTarget(e) || {}).rung;
      const formulaAsks = frontRung === "blocks" && !isShown(e, "blocks");
      const paced = (s) => {
        // Each fact once: with the blocks listed above, the walkthrough keeps only
        // how they join, after the pieces Pieces has not shown (the one held
        // back for the Solution, and any not bought), so every piece is told
        // somewhere and none twice.
        if (s.key === "walkthrough" && s.afterBlocks && isShown(e, "blocks")) {
          const bs = steps.find((x) => x.key === "blocks");
          const rest = finished || !bs || !bs.pieces ? [] : bs.pieces.filter((_, k) => !pieceOut(e, k));
          const head = rest.length === 1 ? "Last piece" : "Pieces not shown yet";
          return { ...s, html: (s.source || "") + (rest.length ? `<div class="wt-pieces"><b class="wt-part">${head}</b><ul>${rest.join("")}</ul></div>` : "")
            + s.afterBlocks };
        }
        if (s.key === "type" && s.formula) {
          // After the rung's own line and its rule chip, not inside them.
          // Once the blocks rung is open it draws the same formula, as taps.
          return isShown(e, "blocks") || formulaAsks
            ? { ...s, formula: undefined, after: "" }
            : { ...s, after: formulaHTML(e, s.formula, false) };
        }
        if (s.key !== "blocks" || !s.pieces) return s;
        const formula = s.formula ? formulaHTML(e, s.formula, true) : "";
        // The pieces that are out, in clue order, however they came out: the
        // count reaching them, or a chip in the formula taking them early.
        const out = s.pieces.filter((_, k) => finished || pieceOut(e, k));
        // The piece held back is the Solution's: a line says so, in its place.
        const held = finished ? -1 : lastPiece(e);
        if (held >= 0) out.push(`<li class="muted last-piece">Last piece: that's the Solution.</li>`);
        // The type rung already named and explained the mechanism when it is open.
        const lead = isShown(e, "type") && !s.leadAlways ? s.source || "" : s.lead;
        return { ...s, html: lead + `<ul>${out.join("")}</ul>`,
                 after: formula };
      };
      steps.forEach((step) => {
        if (!isShown(e, step.key)) return;
        // The indicators open so far are one panel, drawn at the first of them.
        let s = step, keys = [step.key];
        if (rungBase(step.key) === "indicators") {
          s = indicatorsStep(e, steps);
          if (s.key !== step.key) return;
          keys = indicatorGroup(e, steps).shown.map((x) => x.key);
        }
        // The verdict reads above the rung it judged: you find out whether you
        // were right, and then you are told, in that order. It keeps the marked
        // clue with it, so what you pointed at and what was actually there can
        // be read side by side against the explanation, for as long as you like.
        let chunk = "";
        const verdict = S.lastGuess && keys.includes(S.lastGuess.rung) ? verdictHTML(S.lastGuess, tapping) : "";
        const fold = { hidden: pendingFront || !keys.includes(selectedStep(e)), verdict };
        chunk += hintStepHTML(paced(s), stepNumber(steps, s.key), keys.every((k) => earnedRungs(e).indexOf(k) >= 0),
          rulesOpen.has(entryKey(e) + "|" + s.key), fold);
        // The verdict travels with the rung it judged, so the anchor goes round
        // both: you were told whether you were right, and then told why.
        bodyHTML += keys.includes(S.hintFocus) ? `<div id="hint-focus">${chunk}</div>` : chunk;
      });
      // A rung that has been asked for but not yet handed over: the solver is
      // being asked to point at the words first. It goes last in the body, under
      // everything they have already bought, because that is where the next
      // thing to do has always been.
      if (ask) {
        const at = steps.map((s) => s.key).indexOf(S.guessing.rung);
        const fm = formulaAsks && steps[at].formula ? formulaHTML(e, steps[at].formula, true) : "";
        // How the last lock-in went heads the next question, whose panel is
        // now the one in front (carriedResultHTML).
        const carried = carriedFor(e, S.lastGuess, S.guessing) ? carriedResultHTML(S.lastGuess,
          S.lastGuess.rung === "blocks" ? "That piece" : stepName(S.lastGuess.rung)) : "";
        const q = carried + guessHTML(ask, stepNumber(steps, S.guessing.rung), steps[at].label, holder === e, fm,
          tellSlotHTML(e, helpTarget(e)), foundIndicatorsHTML(e, steps, S.guessing.rung));
        pendingHTML += S.hintFocus === "guess" ? `<div id="hint-focus">${q}</div>` : q;
      }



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
      const togo = steps.map((s, i) => ({ s, n: i + 1 })).filter(({ s }) => !isShown(e, s.key));
      const open = togo.filter(({ s }) => rungAvailable(e, steps, s.key));
      // The rest of the Pieces step is not a button: the blank chips in its
      // formula are, and "Show me" fills the current one (helpTarget).
      const left = !finished && isShown(e, "blocks") ? piecesToSell(e) : 0;
      // The track: every step this clue has, in step order. Open steps are
      // filled (starred when the solver worked them out), available ones are
      // outlined, later tiers are dim. The current step, the one "Show me"
      // acts on, wears the heavier outline. A step button only chooses: it
      // never spends, so it never arms (see setButtons).
      const trackNames = STEP_NAMES;
      const target = helpTarget(e);
      const hue = { indicators: "ind", definition: "def", type: "typ", blocks: "blk", walkthrough: "sol" };
      // The step in front, as helpTarget picks it: a Clue type step the others
      // have made free (typeOnScreen) is a free tab, never the lead.
      const leadStep = open.find(({ s }) => !(s.key === "type" && typeOnScreen(e)));
      const lead = leadStep ? leadStep.s.key : null;
      // The Letters tab sits after Clue type, ahead of Pieces and Solution
      // (or last, on a clue with neither). Selected while the wheel is the
      // front panel. Not a step: it opens nothing and costs nothing, so it is
      // never "avail", "open" or "locked".
      const lettersSel = pendingFront && !ask && !chosen && S.wheelOn === key;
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
          const busy = [ask && S.guessing.rung, chosen && chosen.key, target && target.rung]
            .find((r) => same(r, "indicators") && !isShown(e, r));
          s = inds.left.find((x) => x.key === busy) || inds.left[0] || inds.shown[0];
          // Some open and some left: the chip says more remain, never how many.
          if (inds.shown.length && inds.left.length) more = " more";
        }
        if (letters && (s.key === "blocks" || s.key === "walkthrough")) { trackSpec.push(letters); letters = null; }
        const name = (trackNames[rungBase(s.key)] || s.label) + (more ? " +" : "");
        const tint = (hue[rungBase(s.key)] ? " " + hue[rungBase(s.key)] : "") + more;
        // The accessible name is the rung's own, the same for every clue: only
        // the visible "+" says more remain, and only once one is bought.
        const label = s.label;
        // Open, however it opened (worked out or paid for): the same tick.
        if (isShown(e, s.key)) {
          const worked = earnedRungs(e).indexOf(s.key) >= 0;
          const tab = true, sel = !pendingFront && s.key === selectedStep(e);
          trackSpec.push({ note: s.key, tab, sel, label: s.label, cls: "step open" + (worked ? " worked" : "") + (sel ? " sel" : "") + tint,
            text: "\u2713 " + name,
            title: worked ? "Worked out: tap to see its note" : "Open: tap to see its note" });
          return;
        }
        // Solved: every step left is a free tab, the same as the open ones
        // beside it. Tapping it opens the step and shows it (openStep: a
        // solved clue's count is frozen, so nothing arms and nothing is asked).
        if (finished) {
          trackSpec.push({ rung: s.key, label, tab: true, sel: false,
            cls: "step avail" + tint, text: name, title: "Free now: tap to see this step" });
          return;
        }
        if (open.some((o) => o.s.key === s.key)) {
          trackSpec.push({ rung: s.key, label, tab: true,
            sel: pendingFront && (ask ? S.guessing.rung === s.key : !!chosen && chosen.key === s.key),
            cls: "step avail" + tint + (same(s.key, lead) && !left ? " lead" : "")
              + (target && same(target.rung, s.key) ? " cur" + (pendingFront && (ask ? S.guessing.rung === s.key : chosen && chosen.key === s.key) ? " sel" : "") : "")
              + (same(s.key, lead) && !left && nuxFreeRung(e, s.key, finished) ? " rung-point" : ""),
            text: name });
          return;
        }
        trackSpec.push({ label, cls: "step locked" + tint, disabled: true, text: "– " + name,
          title: "Open the hints above first — this one would give them away" });
      });
      if (letters) trackSpec.push(letters);
      // Offered once the building blocks are up, not only once the whole ladder
      // is: the blocks spell the answer out piece by piece, so a solver who has
      // just assembled it is being made to copy their own work into the grid
      // square by square. Still offered last, under the rungs,
      // because it is the way out of the clue rather than a step in it.
      if (!S.guessing && canCheck() && !solved && (!togo.length || isShown(e, "blocks"))) offerFill = true;
    }
    // The wheel is the Letters tab's panel and sits where the question would,
    // under whatever the ladder has shown: while it is open there is no
    // question (see arriveAt above).
    const wheelOpen = S.wheelOn === key && lettersTab(e, ann);
    if (wheelOpen) pendingHTML += wheelHTML(e, ann);
    else if (chosen && !ask) {
      // A step chosen on the track that has no question to ask: its panel is
      // its card, with the help button in it, since there is no note to read yet.
      const card = nextCardHTML(e, helpTarget(e), true);
      pendingHTML += S.hintFocus === "guess" ? `<div id="hint-focus">${card}</div>` : card;
    }
    if (pendingHTML) bodyHTML += `<div class="hint-pending" role="tabpanel"${pendingFront ? "" : " hidden"}>${pendingHTML}</div>`;
    // No question and no chosen step: the current step still has its button,
    // in a card of its own under the notes (the only place it is drawn).
    const tellT = ann && !finished && !ask && !chosen ? helpTarget(e) : null;
    if (tellT) bodyHTML += nextCardHTML(e, tellT, false);
    // Written last, because whether its words are targets is decided by whether a
    // question ended up being asked. A linked clue is the exception and keeps the
    // second copy: the words being asked about are this entry's own clue, and the
    // one on display belongs to the entry it is linked with.
    //
    // Chip-wrapped either way — see pickableClueHTML — so tapping starting or
    // ending never changes this element's own box, only the colour of the
    // border round each word. The words feed the wheel only while its tab is
    // the one in front: behind a note they would add letters out of sight.
    clueLine += tapping
      ? pickableClueHTML(e, ask, S.guessing.picked, S.guessing.rung)
      : pickableClueHTML(holder, null, [], null, wheelOpen && pendingFront && holder === e ? (ring.words || {}) : null);
    // The marks fade in, which is an arrival: it must play when a mark arrives
    // and at no other time. Picking words rewrites the clue too — the picked
    // word's class is in the markup — so every <mark> comes back as a new element
    // on every tap and would replay the fade. setHTML's markup comparison
    // cannot tell those apart, because the markup really did change.
    //
    // So the animation is gated on a class, like .picking below, and the class
    // is decided by the MARKS. Set before the write, not after: the elements
    // that animate are created by that write, and a class arriving afterwards
    // would start a fade and then cancel it.
    const markSig = clueText(holder) + "\n" + JSON.stringify(clueMarks(holder));
    $("hint-clue").classList.toggle("marks-new", markSig !== lastMarkSig);
    lastMarkSig = markSig;
    const clueWrote = setHTML($("hint-clue"), clueLine);
    // Only for the reveal flash (see .hint-clue.picking in web/app.css) — the
    // clue's own size is fixed regardless of which form is in it, so this
    // class carries no metric that setHTML's markup comparison would need to
    // catch. Set on the element rather than baked into the markup, or the
    // flash would replay every re-render mid-guess instead of firing once.
    // Gated on tapping itself, not on the markup containing "guess-clue" —
    // that substring is in the resting render too since both forms share the
    // same chip markup, so it cannot tell picking apart from reading.
    $("hint-clue").classList.toggle("picking", tapping);

    setHTML($("hint-meter"), ann && ann.fromBlog ? blogHintsBadge(ann) : "");
    setButtons($("hint-track"), trackSpec);

    const bodyWrote = setHTML(body, bodyHTML);
    setButtons(next, []);

    // And once the answer is out, what did you make of it? Its own slot at the
    // foot of the panel, not the end of #hint-body: appended to the body it would
    // sit wherever the body happened to end, directly under the clue on a clue
    // solved cold and a screen further down with four rungs taken. The thing
    // you do when you have finished is last in the panel,
    // and last is a place that does not move.
    const voteWrote = setHTML($("hint-vote"),
      solved && ann ? voteRowHTML(voteTarget(e), "Good clue?", "Yes", "Not really") : "");

    drawHelpBar(e, { key, ann, solved, offerFill });

    if (!bodyWrote && !clueWrote && !voteWrote) return;

    // The help button is in the body (the question or a step's card), so it is
    // bound with the body's other controls: a rewrite replaced it.
    if ($("guess-tell")) $("guess-tell").onclick = showMeTap;
    if (ask && ask.choices) {
      ask.choices.forEach((c, i) => {
        $("gc-" + i).onclick = () => {
          const a = currentAsk();
          if (a && a.choices) finishGuess(gradeChoice(a, c), a);
        };
      });
    } else if (ask) {
      // Only the words in play have a button to bind: a settled one is a span.
      ask.tokens.forEach((t, i) => {
        if (ask.known.indexOf(i) >= 0) return;
        const el = $("gw-" + i);
        el.onclick = () => {
          // A drag ends in a click on the word it started from. That click has
          // already been answered by the drag.
          if (S.swallowClick) { S.swallowClick = false; return; }
          const a = currentAsk();
          if (!a) return;
          const j = S.guessing.picked.indexOf(i);
          if (j >= 0) S.guessing.picked.splice(j, 1); else S.guessing.picked.push(i);
          // Repainted in place, exactly as a drag across the same words already
          // is. A tap changes which words are lit and whether the help button
          // reads Lock in or "Just tell me", and nothing else on the page says either — so rebuilding
          // the panel to report it would mark the clue up again, rewrite three
          // blocks of HTML and rebind every word, under the finger that had
          // just tapped. On a phone that is long enough to read as a tap that
          // missed.
          paintPicked(a);
          spotlightDraw();
        };
        if (el.addEventListener) {
          el.addEventListener("pointerdown", (ev) => {
            // A new gesture starts clean. swallowClick is set on pointerup and
            // read by the click that follows it, and a drag whose finger lifts
            // off the words sends no click at all — so without this it would stay
            // set until the next tap, which it would then eat.
            S.swallowClick = false;
            const a = currentAsk();
            if (a) {
              S.drag = { base: S.guessing.picked.slice(), from: i, moved: false, ask: a,
                       x: (ev && ev.clientX) || 0, y: (ev && ev.clientY) || 0 };
            }
          });
        }
      });
    }
    wireVotes(panel, renderHintPanel);

    // The anagram ring. Both handlers only ever touch `ring`, so a redraw is
    // the whole update — the tiles are where the letters are, not what they are.
    //
    // A TILE MUST NOT TAKE FOCUS. #ana-kbd's blur handler redraws the ring (so
    // the focus outline goes away), and a tap that steals focus therefore
    // destroys the very button it is a tap on before the click can be
    // dispatched: the keyboard would drop and the letter would never be
    // crossed off. Refusing the default
    // mousedown — the synthesised one iOS sends before click — is what keeps
    // the focus, and the tile, where they were. Shuffle needs it for the same
    // reason.
    const keepFocus = (ev) => ev.preventDefault();
    panel.querySelectorAll("button.ana-tile").forEach((b) => {
      b.onmousedown = keepFocus;
      b.onclick = () => {
        const i = b.getAttribute("data-ana");
        if (ring) {
          tapRingTile(i);
          // A tap on a tile is also "I might type next" — #ana-kbd is focused
          // first so the ring's focus ring is already drawn on the redraw that
          // follows, the same order addRingLetter/removeLastRingLetter use.
          const ak = $("ana-kbd");
          if (ak) focusHidden(ak);
          renderHintPanel();
        }
      };
    });
    $("hint-clue").querySelectorAll("button.gw[data-aw]").forEach((b) => {
      b.onmousedown = keepFocus;
      b.onclick = () => {
        // The word comes from the clue itself, not read back out of the DOM.
        const cur = currentEntry();
        const t = cur && tokensOfClue(cur)[Number(b.getAttribute("data-aw"))];
        const w = t && t.text.replace(/[^A-Za-z]/g, "");
        if (w) toggleRingWord(b.getAttribute("data-aw"), w.toUpperCase());
      };
    });
    const shuffle = document.getElementById("ana-shuffle");
    // Struck letters survive a shuffle: they are the ones already on the grid,
    // and dealing again is a fresh look at what is LEFT.
    //
    // Surviving means staying WHERE THEY ARE, not merely staying crossed out:
    // a solver who has placed three letters must not watch their own three
    // answers scatter along with the question. Only the positions still in play
    // trade places — the unstruck ones that ringPins() does not hold at their
    // answer position.
    if (shuffle) shuffle.onmousedown = keepFocus;
    if (shuffle && ring) shuffle.onclick = () => {
      const prevRects = ringTileRects();
      const free = [];
      ring.order.forEach((idx, pos) => {
        if (!ring.struck[idx] && (ring.pins || {})[pos] === undefined) free.push(pos);
      });
      ring.order = dealRing(ring.letters, ring.forbidden, ring.order, free);
      renderHintPanel();
      playRingFlip(prevRects);
    };
    // Clicking the disc itself (not a tile) is how a mouse/touch user starts
    // typing: focus #ana-kbd — a real input, so it takes a hardware keyboard
    // directly and raises a soft one on a phone — then redraw so the focus
    // ring (ringKbdFocused() in wheelHTML) appears immediately rather than on
    // whatever render happens to come next.
    const disc = panel.querySelector(".ana-disc");
    if (disc && ring) disc.onclick = () => {
      const ak = $("ana-kbd");
      if (ak) focusHidden(ak);
      renderHintPanel();
    };
  }
