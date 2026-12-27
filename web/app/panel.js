// The hint panel.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc } from "./text.js";
import { annOf, entryKey, holderOf, tag } from "./entry.js";
import { clueText } from "./marks.js";
import { spotlightDraw } from "./newcomer.js";
import { voteRowHTML, voteTarget, wireVotes } from "./votes.js";
import { paperHides } from "./paper.js";
import { currentLight } from "./model.js";
import { clueMarks } from "./clues.js";
import { currentEntry } from "./select.js";
import { focusHidden } from "./typing.js";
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
  currentAsk, drawHelpBar, foundIndicatorsHTML, helpTarget, nextCardHTML, showMeTap, stepName, tellSlotHTML
} from "./help.js";
import { panelView, settleAsk } from "./panelview.js";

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

  // renderHintPanel works in three parts, in this order: settleAsk and panelView (panelview.js) say what the panel shows
  // and touch no page; drawPanel writes it; bindPanel gives the new markup its handlers.

  // ---------- its HTML ----------

  // What stands above the clue's words: its number, and the nod once it is solved.
  function clueHeadHTML(e, holder) {
    // The nod lands beside the clue as well as on the grid. celebrateSolve tints
    // the cells for 450ms, which is a thing you miss entirely if you were reading
    // the clue while you typed the last letter into it.
    // So this one does not expire: it is a standing mark that
    // the clue is out, and arriving late still finds it. A clue solved with
    // nothing bought gets the gold star, anything else the green check — the
    // same glyph and the same two tiers the clue list uses, so one mark means
    // one thing wherever it is drawn.
    let clueLine = S.jigsaw ? "" : `<span class="entry-tag">${e.offGrid ? "Off the grid" : tag(e)}</span>`;
    if (isEntrySolved(e)) {
      const clean = noHintsSolve(e);
      clueLine += `<span class="clue-done${clean ? " clean" : ""}" title="${
        clean ? "Solved with no hints at all" : "Solved"}">${clean ? "★" : "✓"}</span>`;
    }
    if (holder !== e && !S.jigsaw) clueLine += `<span class="muted">(one answer whose letters are divided between ${tag(e)} and ${tag(holder)}; its clue is printed at ${tag(holder)} and shown here) </span>`;
    return clueLine;
  }

  // A clue with no hints of ours: why.
  function silenceHTML(e, silence) {
    return silence === "redacted"
        ? `<div class="hint-step"><p class="muted">This clue is redacted by the puzzle’s own device
        (see the preamble), so there is no wordplay to explain.
        ${canCheck() ? "You can reveal the answer below." : ""}</p></div>`
        : silence === "missing"
        ? `<div class="hint-step"><p class="muted">The paper printed this clue blank —
        the space was empty in every copy, not just yours. ${e.clue.missingNote
          ? esc(e.clue.missingNote)
          : "Nothing was left to solve with, so there is no wordplay to explain."}
        ${canCheck() ? "You can reveal the answer below." : ""}</p></div>`
        : `<div class="hint-step"><p class="muted">This clue hasn’t been explained yet
        (<span class="badge auto">answers only</span>), so it has no hints.
        You can still check your letters${canCheck() ? " and reveal the answer below" : ""}.</p></div>`;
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
    return bodyHTML;
  }

  // Writes the panel, and says whether any of the markup with controls in it is new, so bindPanel has work to do.
  function drawPanel(e, view) {
    const ann = annOf(e), holder = holderOf(e), { key, solved, tapping, offerFill } = view;
    // Built before the clue's words: drawing the wheel is what puts this clue's ring on the table, and the words light by it.
    const bodyHTML = panelBodyHTML(e, view);
    // Written last, because whether its words are targets is decided by whether a
    // question ended up being asked. A linked clue is the exception and keeps the
    // second copy: the words being asked about are this entry's own clue, and the
    // one on display belongs to the entry it is linked with.
    //
    // Chip-wrapped either way — see pickableClueHTML — so tapping starting or
    // ending never changes this element's own box, only the colour of the
    // border round each word. The words feed the wheel only while its tab is
    // the one in front: behind a note they would add letters out of sight.
    const clueLine = clueHeadHTML(e, holder) + (tapping
      ? pickableClueHTML(e, view.ask, S.guessing.picked, S.guessing.rung)
      : pickableClueHTML(holder, null, [], null, view.wheel && view.pendingFront && holder === e ? (ring.words || {}) : null));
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

    // The meter sentence is gone: the track shows which steps are open and
    // worked out, and the score bar carries the hint count. What was a hint
    // in this clue's own words (a revealed letter, a charged step) is summed
    // there, so the panel does not say it a second time.
    setHTML($("hint-meter"), ann && ann.fromBlog ? blogHintsBadge(ann) : "");
    setButtons($("hint-track"), view.track);

    const bodyWrote = setHTML($("hint-body"), bodyHTML);
    setButtons($("hint-next"), []);

    // And once the answer is out, what did you make of it? Its own slot at the
    // foot of the panel, not the end of #hint-body: appended to the body it would
    // sit wherever the body happened to end, directly under the clue on a clue
    // solved cold and a screen further down with four rungs taken. The thing
    // you do when you have finished is last in the panel,
    // and last is a place that does not move.
    const voteWrote = setHTML($("hint-vote"),
      solved && ann ? voteRowHTML(voteTarget(e), "Good clue?", "Yes", "Not really") : "");

    drawHelpBar(e, { key, ann, solved, offerFill });

    return bodyWrote || clueWrote || voteWrote;
  }

  // ---------- its controls ----------

  function bindPanel(ask) {
    // The help button is in the body (the question or a step's card), so it is
    // bound with the body's other controls: a rewrite replaced it.
    if ($("guess-tell")) $("guess-tell").onclick = showMeTap;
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
  }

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
  function bindRing(panel) {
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

  // A square only an unclued light covers has no clue to hint at, but it
  // still has the escape hatch.
  function renderUnclued(panel) {
    S.arrivedAt = null;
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
  }

  // On paper the panel is the clue and its letters, and nothing that could
  // say whether they are right: no meter, no ladder, no reveal, no vote.
  function renderOnPaper(e, holder) {
    S.guessing = null;
    S.arrivedAt = entryKey(e);
    setHTML($("hint-clue"), clueHeadHTML(e, holder) + pickableClueHTML(holder, null, [], null));
    ["hint-meter", "hint-body", "hint-escape", "hint-vote"].forEach((id) => setHTML($(id), ""));
    setButtons($("hint-track"), []);
    setButtons($("hint-next"), []);
  }

  export function renderHintPanel() {
    const e = currentEntry();
    const panel = $("hint-panel");
    if (!e) { renderUnclued(panel); return; }
    panel.classList.remove("hidden");

    // The strip shows the grid's letters in the clue's squares: in a jigsaw,
    // where the answer goes.
    setHTML($("hint-pattern"), S.jigsaw || e.offGrid ? "" : patternHTML(e));
    if (paperHides()) { renderOnPaper(e, holderOf(e)); return; }

    // A report is about the clue it was started on, and moving on abandons it —
    // the same rule the guess follows, for the same reason.
    if (S.report && S.report.key !== entryKey(e)) S.report = null;
    // The ladder is read before the question is settled: a clue-type question about to be put away keeps its step in
    // this drawing (ladderFor).
    const steps = ladderFor(e), ask = settleAsk(e, annOf(e));
    if (drawPanel(e, panelView(e, steps, ask))) bindPanel(ask);
  }
