// The hint panel.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc } from "./text.js";
import { linesOffered, annOf, entryKey, halved, holderOf, lettered, nameless, shownName } from "./entry.js";
import { clueText, plainClueHTML } from "./marks.js";
import { headLine, headOf, lineGoes, linesOf } from "./parts.js";
import { nuxDraw } from "./newcomer.js";
import { voteRowHTML, voteTarget, wireVotes } from "./votes.js";
import { paperHides } from "./paper.js";
import { currentLight, rightIn } from "./model.js";
import { clueMarks, linesHTML, offeredHTML } from "./clues.js";
import { hintsBadge } from "./badges.js";
import { currentEntry } from "./select.js";
import { focusHidden } from "./typing.js";
import { enteredHTML } from "./walkthrough.js";
import { canCheck, isEntrySolved, noHintsSolve } from "./check.js";
import { formulaHTML } from "./steps.js";
import { ladderFor } from "./ladder.js";
import { letterBtnHTML, letterOffered, letterTap } from "./ledger.js";
import { dealRing, playRingFlip, ring, ringTileRects, tapRingTile, toggleRingWord, wheelHTML } from "./wheel.js";
import { gradeChoice, pickableClueHTML, tokensOfClue } from "./ask.js";
import {
  carriedResultHTML, finishGuess, guessHTML, hintStepHTML, paintPicked, patternHTML, verdictHTML
} from "./guess.js";
import { setButtons, setHTML } from "./redraw.js";
import {
  backHTML, backTap, currentAsk, drawHelpBar, foundIndicatorsHTML, helpTarget, nextCardHTML, showMeTap, stepName,
  tellSlotHTML
} from "./help.js";
import { panelView, settleAsk } from "./panelview.js";

  // The marks the clue line was last drawn with: see the entrance animation in drawPanel.
  let lastMarkSig = null;
  // The blogger's own write-up, where a clue's hints are read off a blog or it has none of ours.
  export function blogLinkHTML(e, ann) {
    if (!S.P.blog || (ann && !ann.fromBlog) || e.clue.missing) return "";
    return `<a class="blog-link small" href="${esc(S.P.blog.url)}" target="_blank" rel="noopener">Full explanation on ${esc(S.P.blog.name)} →</a>`;
  }
  // Credits the blog with what it marked and nothing else: what is read off the letters (ann.inferred,
  // block.inferred) is said to be ours, and a clue whose hints are all ours does not get the blog's name.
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
    // Provisional: once we annotate the clue, with_blog_facts drops the blog's facts and our own ladder takes this
    // one's place.
    return ` <span class="badge auto blog" title="We haven't explained this clue ourselves yet. These hints are ${what}. Our own full hint replaces them once we write it.">hints via ${name} · ours to come</span>`;
  }

  // renderHintPanel works in three parts, in this order: settleAsk and panelView (panelview.js) say what the panel shows
  // and touch no page; drawPanel writes it; bindPanel gives the new markup its handlers.

  // ---------- its HTML ----------

  // What stands above the clue's words: its number, and a mark once it is solved.
  function clueHeadHTML(e, holder) {
    // A standing mark, not a timed one: the tint on the grid is easily missed by a solver reading the clue. The
    // same glyph and the same two tiers as the clue list: a star for a solve with no hints, a check for the rest.
    const line = (l) => esc(l.label || "Clue") + (l.nth ? ` · answer ${l.nth}` : "");
    let clueLine = nameless(e) ? "" : `<span class="entry-tag">${e.offGrid ? (S.P.looseClues ? line(e) : "Off the grid") : shownName(e)}</span>`;
    if (isEntrySolved(e)) {
      const clean = noHintsSolve(e);
      clueLine += `<span class="clue-done${clean ? " clean" : ""}" title="${
        clean ? "Solved with no hints at all" : "Solved"}">${clean ? "★" : "✓"}</span>`;
    }
    const goes = e.offGrid && !isEntrySolved(e) && S.P.numberedParts ? lineGoes(e) : "";
    if (goes) clueLine += `<span class="muted">(${esc(goes)}) </span>`;
    // A light with a clue of its own that a line names too (Listener 1429's 33) is said to answer both.
    if (!e.offGrid && !e.clue.lines && linesHTML(e)) clueLine += `<span class="muted">(also in ${linesHTML(e)}) </span>`;
    if (holder !== e && !nameless(e)) clueLine += `<span class="muted">(one answer whose letters are divided between ${shownName(e)} and ${shownName(holder)}; its clue is printed at ${shownName(holder)} and shown here) </span>`;
    return clueLine;
  }

  // The clue lines of a light's name, in a grid of several diagrams that have lights of one name; or of its list, where that
  // clues some of a diagram's rows in order (`clued`).
  function likeNamed(e, lines) {
    const said = lines.map((o) => `<br>${o.label ? `<b>${esc(o.label)}</b> ` : ""}${plainClueHTML(o)}`).join("");
    if (!lines[0].label) {
      return `The page clues some of these ${e.direction === "across" ? "rows" : "columns"}, in order, and does not say which. ${
        lines.length === 1 ? "This clue may be for this light, or none is" : "One of these clues may be for this light, or none is"}:${said}`;
    }
    return lines.length === 1 && lines[0].answers > 1
      ? `One clue leads to the answers of ${lines[0].answers} lights of this name, and which goes here is part of the puzzle:${said}`
      : `${lines.length === 1 ? "This clue is for this light or another" : `One of these ${lines.length} clues may be for this light`
      }, and finding which is part of the puzzle:${said}`;
  }

  // A light whose clue is lettered as the square at the head of its row or column (`headLetters`): that clue, once the solver has
  // a letter there.
  function headedHTML(e) {
    const line = headLine(e), row = e.direction === "across" ? "row" : "column", letter = esc(headOf(e).letter);
    return line ? `You have ${letter} at the head of this ${row}, so this light is one of the ${line.answers} answers of its clue, and which one is part of the puzzle:<br><b>${
      esc(line.label)}</b> ${plainClueHTML(line)}`
      : letter ? `You have ${letter} at the head of this ${row}, and no clue has that letter.`
      : `This light’s clue is lettered as the square at the head of its ${row}, which the numbered clues fill.`;
  }

  // Where the answer of a clue line with squares of its own goes.
  const ownSquaresHTML = (e) => (e.ownSquares ? `<div class="hint-step"><p class="muted">This answer goes in the ${e.ownSquares.length} squares marked in the grid${
    e.jumbled ? ", its letters in another order: which order is for you to find" : ""}${
    e.unseen ? ". One of its letters is on a face the page does not show" : ""}.</p></div>` : "");

  // A clue with no hints of ours: why.
  function silenceHTML(e, silence) {
    return ownSquaresHTML(e) + silenceOf(e, silence);
  }
  function silenceOf(e, silence) {
    return silence === "redacted"
        ? `<div class="hint-step"><p class="muted">This clue is redacted by the puzzle’s own device
        (see the preamble), so there is no wordplay to explain.
        ${canCheck() ? "You can reveal the answer below." : ""}</p></div>`
        : silence === "unsourced"
        ? `<div class="hint-step"><p class="muted">The paper printed a clue here, but no copy we have found has
        its words, so we have neither the clue nor its answer.${canCheck() ? " You can still check and reveal every other clue." : ""}</p></div>`
        : silence === "loose"
        ? `<div class="hint-step"><p class="muted">${linesHTML(e) ? `This light answers: ${linesHTML(e)}`
          : linesOf(e).length ? likeNamed(e, linesOf(e))
          : S.P.openGrid && S.P.openGrid.way === "value"
          ? "Each square takes one letter, worked out from the two answers of the clue with its number."
          : offeredHTML(e) && linesOffered(e, S.P).every((o) => o.answers > 1) ? `This clue is ${linesOffered(e, S.P)[0].answers} run together, and one of its answers goes here: ${offeredHTML(e)}. Which one is for you to find.`
          : offeredHTML(e) ? `This light answers one of these clues: ${offeredHTML(e)}. Which one is for you to find.`
          : S.P.openGrid && S.P.openGrid.way === "heading"
          ? `A row holds letters of several answers. Each clue’s answer starts at its number and runs right or down${S.P.openGrid.moved ? ", but for the down answers that the preamble moves" : ""}; where it stops is for you to find.`
          : S.P.headLetters ? headedHTML(e)
          : (S.P.offGrid || []).every((o) => o.notEntered) ? "The page prints no clue for this light: working out what goes in it is part of the puzzle."
          : "The page ties no clue to this light: finding which of the lines under Clues it answers is part of the puzzle."}</p>${isEntrySolved(e) ? enteredHTML({ alteration: e.alteration, entered: e.solution }) : ""}</div>`
        : silence === "missing" && e.unnumbered
        ? `<div class="hint-step"><p class="muted">The page prints neither a clue nor a name for this light: working out what goes in it is part of the puzzle.
        ${canCheck() ? "You can reveal the answer below." : ""}</p></div>`
        : silence === "missing" && lettered(e)
        ? `<div class="hint-step"><p class="muted">The page prints no clue for this light, only its ${halved(e) ? "number in the grid." : `letter in the grid, by which other
        clues may call it.`} ${canCheck() ? "You can reveal the answer below." : ""}</p></div>`
        : silence === "missing"
        ? `<div class="hint-step"><p class="muted">The paper printed this clue blank —
        the space was empty in every copy, not just yours. ${e.clue.missingNote
          ? esc(e.clue.missingNote)
          : "Nothing was left to solve with, so there is no wordplay to explain."}
        ${canCheck() ? "You can reveal the answer below." : ""}</p></div>`
        : `<div class="hint-step"><p class="muted">This clue hasn’t been explained yet
        (${hintsBadge(canCheck() ? "answers" : "none")}), so it has no hints.
        ${canCheck() ? "You can still check your letters and reveal the answer below."
          : `We don’t have ${S.entries.some((x) => x.solution) ? "all of " : ""}this puzzle’s answers yet, so there is nothing to check your letters against.`}</p></div>`;
  }

  // An open step with as much of it as has been handed over (paceOf).
  function pacedStep(e, s, pace) {
    if (!pace) return s;
    if (pace.rest) {
      const head = pace.rest.length === 1 ? "Last piece" : "Pieces not shown yet";
      return { ...s, html: (s.source || "") + (pace.rest.length ? `<div class="wt-pieces"><b class="wt-part">${head}</b><ul>${pace.rest.join("")}</ul></div>` : "")
        + s.afterBlocks };
    }
    // After the rung's own line and its rule chip, not inside them.
    if (s.key === "type") return { ...s, formula: undefined, after: pace.picture ? formulaHTML(e, s.formula, false) : "" };
    const held = pace.held ? `<li class="muted last-piece">Last piece: that's the Solution.</li>` : "";
    return { ...s, html: (pace.mechanism ? s.lead : s.source || "") + `<ul>${pace.out.join("")}${held}</ul>`,
             after: s.formula ? formulaHTML(e, s.formula, true) : "" };
  }
  // What a tap brings into view (S.hintFocus) stands in #hint-focus.
  const focused = (on, html) => (on ? `<div id="hint-focus">${html}</div>` : html);

  function panelBodyHTML(e, view) {
    if (view.silence) return silenceHTML(e, view.silence);
    const { steps, ask, question: q, card, pendingFront } = view;
    let bodyHTML = view.notes.map((n) => focused(n.focus, hintStepHTML(pacedStep(e, n.step, n.pace), n.number, n.won, n.rules,
      { hidden: n.hidden, verdict: n.verdict ? verdictHTML(S.lastGuess, view.tapping) : "" }))).join("");
    let pendingHTML = "";
    if (q) {
      const carried = q.carried ? carriedResultHTML(S.lastGuess,
        S.lastGuess.rung === "blocks" ? "That piece" : stepName(S.lastGuess.rung)) : "";
      pendingHTML += focused(S.hintFocus === "guess", carried + guessHTML(ask, q.number, q.label, q.inClue,
        q.formula ? formulaHTML(e, q.formula, true) : "", tellSlotHTML(e, helpTarget(e)), foundIndicatorsHTML(e, steps, q.rung)));
    }
    if (view.wheel) pendingHTML += wheelHTML(e, annOf(e));
    else if (card && card.front) pendingHTML += focused(S.hintFocus === "guess", nextCardHTML(e, card.target, true));
    if (pendingHTML) bodyHTML += `<div class="hint-pending" role="tabpanel"${pendingFront ? "" : " hidden"}>${pendingHTML}</div>`;
    if (card && !card.front) bodyHTML += nextCardHTML(e, card.target, false);
    if (view.back) bodyHTML += backHTML(view.back);
    if (view.allOpen) bodyHTML += `<p class="muted">That’s every step. Type the answer when you have it.</p>`;
    return bodyHTML;
  }

  // Writes the panel, and says whether any of the markup with controls in it is new, so bindPanel has work to do.
  function drawPanel(e, view) {
    const ann = annOf(e), holder = holderOf(e), { key, solved, tapping, offerFill } = view;
    // Built before the clue's words: drawing the wheel puts this clue's ring on the table, and the words light by
    // it.
    const bodyHTML = panelBodyHTML(e, view);
    // The clue's words are the targets while a question is being asked of them. A linked clue is the exception:
    // the words asked about are this entry's own, and the ones on display belong to the entry it is linked with.
    // Chip-wrapped either way (pickableClueHTML), so starting to pick never changes this element's box. The words
    // feed the wheel only while its tab is in front: behind a note they would add letters out of sight.
    const clueLine = clueHeadHTML(e, holder) + (tapping
      ? pickableClueHTML(e, view.ask, S.guessing.picked, S.guessing.rung)
      : pickableClueHTML(holder, null, [], null, view.wheel && view.pendingFront && holder === e ? (ring.words || {}) : null));
    // The marks fade in only when a mark arrives. Picking words rewrites the clue too, so every <mark> comes back
    // as a new element and would replay the fade, and setHTML's comparison cannot tell the two apart. So the
    // animation is gated on a class decided by the MARKS. Set before the write: that write creates the elements
    // that animate, and a class arriving afterwards would start a fade and then cancel it.
    const markSig = clueText(holder) + "\n" + JSON.stringify(clueMarks(holder));
    $("hint-clue").classList.toggle("marks-new", markSig !== lastMarkSig);
    lastMarkSig = markSig;
    const clueWrote = setHTML($("hint-clue"), clueLine);
    // Only for the flash when picking begins (.hint-clue.picking in web/app.css). Set on the element, not in the
    // markup, or the flash would replay on every re-render. Gated on `tapping`: the markup has "guess-clue" in it
    // at rest too.
    $("hint-clue").classList.toggle("picking", tapping);

    setHTML($("hint-meter"), ann && ann.fromBlog ? blogHintsBadge(ann) : "");
    setButtons($("hint-track"), view.track);

    const bodyWrote = setHTML($("hint-body"), bodyHTML);

    // The vote has its own slot at the foot of the panel: at the end of #hint-body it would move with however many
    // steps were open.
    const voteWrote = setHTML($("hint-vote"),
      solved && ann ? voteRowHTML(voteTarget(e), "Good clue?", "Yes", "Not really") : "");

    drawHelpBar(e, { key, ann, solved, offerFill });

    return bodyWrote || clueWrote || voteWrote;
  }

  // ---------- its controls ----------

  function bindPanel(ask) {
    // In the body, so a rewrite of the body replaced it.
    if ($("guess-tell")) $("guess-tell").onclick = showMeTap;
    if ($("hint-back")) $("hint-back").onclick = backTap;
    bindQuestion(ask);
    const panel = $("hint-panel");
    wireVotes(panel, renderHintPanel);
    bindRing(panel);
  }

  // The question's own controls: its choices, or the words of the clue.
  function bindQuestion(ask) {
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
          // A drag ends in a click on the word it started from, which the drag has already answered.
          if (S.swallowClick) { S.swallowClick = false; return; }
          const a = currentAsk();
          if (!a) return;
          const j = S.guessing.picked.indexOf(i);
          if (j >= 0) S.guessing.picked.splice(j, 1); else S.guessing.picked.push(i);
          // Repainted in place, as a drag is. Rebuilding the panel would rebind every word under the finger that
          // had just tapped, and on a phone that is slow enough to read as a missed tap.
          paintPicked(a);
          nuxDraw();
        };
        if (el.addEventListener) {
          el.addEventListener("pointerdown", (ev) => {
            // swallowClick is set on pointerup for the click that follows, but a drag that lifts off the words
            // sends no click. Uncleared, it would eat the next tap.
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
  }

  // The anagram ring. The handlers only touch `ring`, so a redraw is the whole update.
  // A TILE MUST NOT TAKE FOCUS, nor may Shuffle. #ana-kbd's blur handler redraws the ring, so a tap that steals
  // focus destroys the button it is a tap on before the click is dispatched. Refusing the default mousedown (iOS
  // synthesises one before click) keeps both the focus and the tile.
  function bindRing(panel) {
    const keepFocus = (ev) => ev.preventDefault();
    panel.querySelectorAll("button.ana-tile").forEach((b) => {
      b.onmousedown = keepFocus;
      b.onclick = () => {
        const i = b.getAttribute("data-ana");
        if (ring) {
          tapRingTile(i);
          // The solver may type next. Focused before the redraw, so the focus outline is drawn with it.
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
    // Struck letters stay WHERE THEY ARE, and so do those ringPins() holds at their answer position. Only the
    // positions still in play trade places.
    if (shuffle) shuffle.onmousedown = keepFocus;
    if (shuffle && ring) shuffle.onclick = () => {
      const prevRects = ringTileRects();
      const free = [];
      ring.order.forEach((idx, pos) => {
        if (!ring.struck[idx] && (ring.pins || {})[pos] === undefined) free.push(pos);
      });
      ring.order = dealRing(ring.order, free);
      renderHintPanel();
      playRingFlip(prevRects);
    };
    // Clicking the disc itself starts typing: #ana-kbd is a real input, so it takes a hardware keyboard and raises
    // a soft one on a phone. The redraw then shows the focus outline (ringKbdFocused) at once.
    const disc = panel.querySelector(".ana-disc");
    if (disc && ring) disc.onclick = () => {
      const ak = $("ana-kbd");
      if (ak) focusHidden(ak);
      renderHintPanel();
    };
  }

  // A square only an unclued light covers has no clue to hint at, but it can still reveal a letter.
  function renderUnclued(panel) {
    S.arrivedAt = null;
    const light = currentLight();
    if (!light) { panel.classList.add("hidden"); return; }
    panel.classList.remove("hidden");
    S.guessing = null;
    ["hint-pattern", "hint-meter", "hint-body", "hint-vote"].forEach((id) => setHTML($(id), ""));
    const row = S.P.annex && S.P.unclued[S.unclued.indexOf(light)].note;  // a second grid's rows are told apart by name alone
    setHTML($("hint-clue"), `<span class="entry-tag">${esc(row || "Unclued")}</span>`);
    setButtons($("hint-track"), []);
    const open = canCheck() && !paperHides() && light.some((c) => !rightIn(c, c.sol));
    if (setHTML($("hint-escape"), open ? letterBtnHTML(null) : "") && open) {
      $("hx-letter").onclick = letterTap;
    }
    if (open) $("hx-letter").hidden = !letterOffered(null);
  }

  // On paper the panel is the clue and its letters, and nothing that could say whether they are right: no meter,
  // no ladder, no reveal, no vote.
  function renderOnPaper(e, holder) {
    S.guessing = null;
    S.arrivedAt = entryKey(e);
    setHTML($("hint-clue"), clueHeadHTML(e, holder) + pickableClueHTML(holder, null, [], null));
    ["hint-meter", "hint-body", "hint-escape", "hint-vote"].forEach((id) => setHTML($(id), ""));
    setButtons($("hint-track"), []);
  }

  export function renderHintPanel() {
    const e = currentEntry();
    const panel = $("hint-panel");
    if (!e) { renderUnclued(panel); return; }
    panel.classList.remove("hidden");

    // The clue's squares with the grid's letters in them. Not in a jigsaw, where it would say where the answer
    // goes.
    setHTML($("hint-pattern"), S.jigsaw || e.offGrid ? "" : patternHTML(e));
    if (paperHides()) { renderOnPaper(e, holderOf(e)); return; }

    // A report is about the clue it was started on, and moving on abandons it, as it does a guess.
    if (S.report && S.report.key !== entryKey(e)) S.report = null;
    // The ladder is read before the question is settled: a clue-type question about to be put away keeps its step
    // in this drawing (ladderFor).
    const steps = ladderFor(e), ask = settleAsk(e, annOf(e));
    if (drawPanel(e, panelView(e, steps, ask))) bindPanel(ask);
  }
