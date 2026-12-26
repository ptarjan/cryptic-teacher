import { S } from "./state.js";
import { $ } from "./dom.js";
import { beacon, SYNC_RESERVED } from "./count.js";
import { store } from "./store.js";
import { annOf, entryKey } from "./entry.js";
import { piecesToSell } from "./pieces.js";
import { builtLetters } from "./formula.js";
import { currentEntry } from "./select.js";
import { movePage } from "./typing.js";
import { isEntrySolved } from "./check.js";
import { ANSWER_RUNG, isShown, rungBase, shownRungs } from "./steps.js";
import { ladderFor } from "./ladder.js";
import { GUESSABLE, guessAsk } from "./ask.js";
import { refreshAll } from "./open.js";

  /* ---------- new faces, or the same ones ----------
     A count of openings cannot tell a hundred visitors from one visitor who came
     a hundred times, and the two ask for opposite work: a site people return to
     needs more puzzles, a site they see once needs a better first five minutes.

     The tally is kept in this browser and only a bucket ever leaves it, once a
     day. So the device remembers that it has been here and the server does not:
     two visit events still cannot be put back together into a visitor, which is
     the same line every other event holds. It counts BROWSERS, not people — a
     second device or a cleared store starts again at new, and that is the honest
     limit of a report that keeps no identifier. */
  function hasAnySave() {
    // No storage: treated as a browser with nothing in it.
    return store.keys().some((k) => k.indexOf("ct:") === 0 && !SYNC_RESERVED[k.slice(3)]);
  }

  const isFirstVisit = (seen) => (seen ? seen.days === 1 : !hasAnySave());
  export function reportVisit() {
    // UTC, because the Worker dates the key in UTC and a visit that counted
    // itself on one day and was filed under another would double on the seam.
    const today = new Date().toISOString().slice(0, 10);
    const seen = store.get("ct:seen", null);
    // Decided ABOVE the once-a-day gate, and from the tally rather than from
    // reaching this line: the gate exists to send one beacon a day, so a browser
    // that has already loaded the site today would never be offered the
    // first-visit lines if they hung off it — including on the reload that
    // is how anyone checks. A tally of one is a browser on its first ever day,
    // however many times it opens the grid; a browser with grids already in it
    // has plainly been here before, whatever the tally says.
    const first = isFirstVisit(seen);
    nuxSeed(first);
    // Only once the page has a reader (reader.js): the tally is written then
    // too, so a page nobody read does not turn tomorrow's first visit into a
    // "return".
    if (window.CTReader) window.CTReader.when(() => {
      const seenNow = store.get("ct:seen", null);
      if (seenNow && seenNow.last === today) return;
      const days = (seenNow ? seenNow.days : (hasAnySave() ? 1 : 0)) + 1;
      store.set("ct:seen", { last: today, days });
      beacon(days === 1 ? "visit-new" : days < 5 ? "visit-return" : "visit-regular");
    });
  }

  /* ---------- the first grid ----------
     A new arrival lands on a full 15x15 and nothing on it says that every clue
     is written up: the ladder is the point of the site and it is a row of
     buttons under a grid, which is what a crossword with a "reveal" looks like.
     These are the sentences that say otherwise. One at a time, in the hint
     panel, beside the buttons they are about.

     Not a tour and not a panel to dismiss before you may start. A tour is read
     in the wrong order, out of reach of the thing it describes, and forgotten
     before that thing comes up; a line sitting on the control at the moment you
     reach it is read while it is still true. Each is spent by the solver doing
     the thing it asked for, so the site teaches itself and then shuts up.

     Only for a browser whose FIRST EVER visit this is — the same fact reportVisit
     just worked out, taken from it rather than asked again, because a browser
     with grids already in it has plainly been here before and must not be
     taught the site.

     A cursor, not a set of flags: the lines are strictly ordered, exactly one is
     on screen, and everything that spends one advances the same integer. Nothing
     can show two, show them out of order, or bring one back. */
  const NUX_KEY = "ct:nux";
  export const NUX_LINES = [
    // Step one is a dialog, not a line, and it is the only modal on the site.
    // The lines below it are read beside the control they are about, which is
    // the right place for everything EXCEPT the sentence that has to arrive
    // before the grid does: on a phone the hint panel they live in starts two
    // screens down, so a newcomer met the crossword and nothing else. Its text
    // is in index.html (#welcome) because it is a worked example with markup in
    // it, not a sentence.
    { id: "welcome", modal: true },
    { id: "ladder",
      text: "Stuck? Every clue is explained here, one step at a time. Tap the words a step asks for, or tap Just tell me for a hint.",
      // The one line that outlives its first press. A newcomer who takes a rung
      // has learned what one button does, not what the row is for, so the light
      // moves down the ladder with them and the sentence changes to the thing
      // that is still worth saying. Spent by the last rung or by solving.
      again: "That step is open. Keep going, and stop as soon as you can see the answer." },
  ];
  // An integer index into NUX_LINES, or null for a browser that is owed none of
  // them. undefined until the first visit this code has seen, which is the only
  // time the question can still be asked.
  export let nux = store.get(NUX_KEY, undefined);
  let nuxDrawn = null;   // the id currently on screen, so a keystroke redraws nothing
  // The sentence the walk is saying right now, "" for none. It is held here
  // rather than in the element because there are two places it can be said —
  // the line in the panel, or the caption beside the spotlight — and the node
  // that is not saying it has to be EMPTY. Left in both and hidden in CSS, one
  // stale stylesheet is all it takes for the solver to read the same
  // instruction twice.
  let nuxSaid = "";
  // Whether this browser has taken a rung since the ladder line went up, which
  // is the difference between the two wordings of that line.
  let nuxWalked = false;
  // The first screen is the #tap-hint line, with the dialog behind its link.
  // typedYet hides the line once a letter is typed.
  let introOpen = false, typedYet = false;

  function nuxSeed(first) {
    if (nux !== undefined) return;
    nux = first ? 0 : null;
    store.set(NUX_KEY, nux);
  }

  // Spends the current line, whichever it is. One rule for every line: taking a
  // hint or solving a clue is the solver doing the thing the site was trying to
  // get them to do, so the sentence asking for it has done its job.
  export function nuxAdvance() {
    if (typeof nux !== "number" || nux >= NUX_LINES.length) return;
    nux += 1;
    store.set(NUX_KEY, nux);
    nuxDraw();
  }


  // What taking a rung does to the cursor. Every line but the ladder one is
  // spent by the first thing that answers it; the ladder line is about a row of
  // buttons and is spent by the last of them, so until then the press only
  // clears the scrim, which the next row build puts back over the next rung.
  export function nuxRungTaken(e) {
    if (!nuxPointsAtRung()) { nuxAdvance(); return; }
    nuxWalked = true;
    const steps = ladderFor(e);
    if (steps.every((st) => isShown(e, st.key))) { nuxAdvance(); return; }
    nuxDraw();
  }

  // Whether the rung the welcome dialog just promised should be pointed at. Read
  // by renderHintPanel as it builds the row: "take the first one" is no use to
  // someone looking at five identical buttons for the first time.
  function nuxPointsAtRung() {
    return typeof nux === "number" && NUX_LINES[nux] && NUX_LINES[nux].id === "ladder";
  }

  // Which rung the lesson is allowed to light. A rung that simply hands its
  // hint over costs score, and marching a newcomer into that teaches them the
  // ladder is a shop. A rung that asks before it tells is free to anyone who
  // answers it, and every rung is free once the clue is solved; those are the
  // ones worth walking someone through. When the lead rung is not one of them
  // the light goes out and the walk waits, rather than spending their score
  // for them.
  export function nuxFreeRung(e, key, solved) {
    if (!nuxPointsAtRung()) return false;
    if (solved) return true;
    return !!(GUESSABLE[rungBase(key)] && guessAsk(e, key, 0));
  }

  // The last move of the walk. Once the pieces are on the table, the thing
  // still worth teaching is not another rung: it is that you work the answer
  // out and type it in yourself, which is the one way of finishing a clue that
  // charges nothing. What is left in the row by then is the full walkthrough,
  // which charges, so the light leaves the ladder and the grid takes it.
  export function nuxTypeIt(e) {
    if (S.jigsaw || !nuxPointsAtRung() || !e || isEntrySolved(e)) return false;
    const steps = ladderFor(e);
    if (!steps.length) return false;
    // A rung taken in pieces is not finished until its last piece is out.
    if (isShown(e, "blocks") && piecesToSell(e)) return false;
    // Not before they have been taught anything: a clue with no askable rung at
    // all would otherwise open the walk by demanding the answer.
    if (!shownRungs(e).some((r) => r !== ANSWER_RUNG)) return false;
    return steps.every((st) => isShown(e, st.key) || !nuxFreeRung(e, st.key, false));
  }

  // The one thing about this site a newcomer cannot get by pressing buttons:
  // that pointing at the right words yourself opens the rung for nothing. So
  // while the walk has a question on the table, the thing that would answer it
  // takes the same pulse the rung itself wore — the tour points, it does not
  // read the answer out, because what has to be learned is the gesture and a
  // sentence naming the words teaches only this one clue.
  export function nuxPointing() { return nuxPointsAtRung() && !!S.guessing; }

  // The question the walk is pointing inside, if there is anything in it to
  // point at. A question with nothing pointable is left alone and the line goes
  // on saying what it was saying.
  export function nuxAsk() {
    if (!nuxPointing()) return null;
    const e = currentEntry();
    if (!e || entryKey(e) !== S.guessing.key) return null;
    const ask = guessAsk(e, S.guessing.rung, S.guessing.step);
    if (!ask) return null;
    if (ask.choices) return ask.answer ? ask : null;
    return (ask.target || []).length ? ask : null;
  }

  // Whether word `i` of the clue is what the walk is pointing at. A word
  // already picked stops pulsing: the pulse is an instruction, and an
  // instruction that has been carried out is noise.
  export function nuxPointsWord(ask, i, picked) {
    return !!(ask && nuxPointing() && (ask.target || []).indexOf(i) >= 0
              && (picked || []).indexOf(i) < 0);
  }

  // Whether the walk has moved on to the check button: the question is one the
  // button grades, and everything it pointed at inside the question is done —
  // every pointed word picked. Selecting the words
  // is half the gesture; a light that stays on the question block leaves the
  // newcomer looking for what to press next.
  export function nuxPointsCheck(ask) {
    if (!ask || ask.choices || !nuxPointing()) return false;
    const picked = S.guessing.picked || [];
    return picked.length > 0 && (ask.target || []).every((i) => picked.indexOf(i) >= 0);
  }

  // The dialog is spent by starting, like every line is spent by doing. Going on
  // leaves the cursor on the ladder line, which is the sentence the dialog just
  // promised and the rung it points at; saying you have solved cryptics before
  // spends the lot, because everything left is the same lesson.
  // Called from the page's one keydown handler (boot.js): a second document
  // listener would sit ahead of it and shift every index into that list.
  export function nuxTyped(ev) {
    if (!typedYet && /^[a-zA-Z]$/.test(ev.key)) { typedYet = true; nuxDraw(); }
  }

  export function bindWelcome() {
    const go = $("welcome-go"), skip = $("welcome-skip"), open = $("intro-open");
    if (!go) return;
    if (open) open.onclick = () => { introOpen = true; nuxDraw(); };
    go.onclick = () => {
      introOpen = false;
      nuxAdvance();
      // The rung row was built while the dialog was still up, so it carries no
      // mark: the thing the dialog promised to point at only becomes pointable
      // the moment the cursor moves off it.
      refreshAll();
      beacon("nux-start");
      // The panel it just sent them to is below the fold on a phone, which is
      // the whole reason this dialog exists; landing them back at the top of the
      // grid would rebuild the problem one step later.
      const panel = $("hint-panel");
      if (panel) movePage(panel, { block: "center" });
    };
    if (skip) skip.onclick = () => { introOpen = false; nux = NUX_LINES.length; store.set(NUX_KEY, nux); nuxDraw(); beacon("nux-skip"); };
  }

  // Named, because the walk both says it and acts on it: saying it is what
  // sends the eye to the grid, so the two cannot be allowed to drift apart.
  // The tour hands over the answer itself: the lesson at this step is where the
  // answer goes and that typing it costs nothing, not whether a newcomer can
  // assemble their first clue unaided.
  function typeItLine(e) {
    const ann = annOf(e) || {};
    // The pieces make the word; an altered entry (alteration) is then entered as something else.
    const word = String(builtLetters(ann) || "").trim();
    return (word ? "You have every piece now, and they make " + word
                     + (ann.entered && ann.entered !== word ? ", entered as " + ann.entered : "") + ". Type it"
                   : "You have every piece now. Put them together and type the answer")
      + " into the highlighted squares — typing it in yourself finishes a clue without using a hint.";
  }

  // Drawn from refreshAll, after the panel it sits in. Every line is about the
  // row of rung buttons, so every one waits for that row to exist: a clue with no
  // annotation has no ladder to explain, and an unannotated puzzle must not
  // start the lesson.
  export function nuxDraw() {
    const el = $("nux");
    if (!el) return;
    const line = (typeof nux === "number") ? NUX_LINES[nux] : null;
    const modal = $("welcome");
    // Toggled above the redraw guard below: the dialog and the line are two
    // states of one cursor, and whichever is not current has to be gone.
    if (modal) modal.classList.toggle("hidden", !(line && line.modal && introOpen));
    // First visit: no dialog in the way, just one line beside the grid.
    const tap = $("tap-hint");
    if (tap) tap.classList.toggle("hidden", !(line && line.modal && !introOpen && !typedYet));
    const live = !!line && !line.modal
                 && !$("hint-panel").classList.contains("hidden")
                 && ($("hint-track").childElementCount + $("hint-next").childElementCount) > 0;
    const typeIt = !nuxAsk() && nuxTypeIt(currentEntry());
    const telling = nuxAsk()
      ? "Answer this question yourself and the hint costs you nothing \u2014 tap what is lit up."
      : typeIt
      ? typeItLine(currentEntry())
      : "";
    const text = telling || ((line && line.again && nuxWalked) ? line.again : (line ? line.text : ""));
    // The id alone is not the identity of what is on screen: the ladder line
    // stays current across the whole walk and rewords itself twice under it,
    // once per question it answers and once for the rest of the climb.
    const want = live ? line.id + "/" + text : null;
    // Outside the guard, and before the draw below: the words are the same on
    // a redraw that changes nothing, and spotlightDraw is what puts them on
    // screen either way.
    nuxSaid = live ? text : "";
    // The funnel: one name per tour line, the first time it is actually on screen.
    if (live) beacon("nux-" + line.id);
    if (nuxDrawn !== want) {
      nuxDrawn = want;
      el.classList.toggle("hidden", !live);
      // The step that needs a different part of the panel in view: the strip
      // is at the top of it, while the last rung press left the eye at the
      // bottom of the row.
      const strip = live && typeIt ? $("hint-pattern") : null;
      if (strip) {
        movePage(strip, { block: "center" });
      }
    }
    // Outside the redraw guard: the sentence does not change while it is up, but
    // the button it is about moves under every scroll.
    spotlightDraw();
  }

  /* The spotlight. A sentence beside five identical buttons still leaves a
     newcomer choosing, so for every step of the walk the rest of the page goes
     behind a scrim and the thing the line is talking about keeps the light:
     the rung to press, the question to answer, or the squares to type into.
     The scrim never goes down mid-walk — a lightbox that comes and goes reads
     as a bug, and the step it skipped is the step with nothing pointing at it.

     The hole is put over whatever already carries the pulse, rather than over
     "the first rung": one answer to "which thing", read by both, so they
     cannot come apart. It is measured in viewport space and re-measured on
     every scroll and resize, because the dialog hands off with a smooth scroll
     and the rect is stale before the page has stopped moving. Nothing here is
     clickable — the scrim lets taps through — so a solver who wants to ignore
     it is not trapped by it. */
  function nuxRung() {
    if (!nuxPointsAtRung()) return null;
    for (const id of ["hint-track", "hint-next"]) {
      const row = $(id);
      if (!row) continue;
      for (let i = 0; i < row.children.length; i += 1) {
        if (/\brung-point\b/.test(row.children[i].className || "")) return row.children[i];
      }
    }
    return null;
  }

  // What the walk is pointing at, in the order the page has it. One hole covers
  // all of it, and one hole is enough for every step because #nux sits between
  // the hint body and the rungs: whatever is being pointed at, the sentence
  // asking for it is inside the same block. The row of rungs is below the line,
  // so a step that is not about a rung leaves the whole ladder dark — nothing
  // that charges is ever inside the light.
  function walkTargets() {
    const on = currentEntry();
    const body = $("hint-body");
    const out = [];
    // Branched in the same order as the sentence beside it, off the same two
    // tests: the hole and the line are one instruction, so a hole that decided
    // for itself would sooner or later point at something the line is not
    // talking about. The panel's own markup says whether a question is up:
    // `S.guessing` outlives the question it asked, so it cannot be the test.
    // A step chosen with nothing to ask shows its "Show me" card under the
    // same marker; that is not a question, so it opens no hole.
    const open = !!(body && /class="hint-step guess"/.test(body.innerHTML || "")
      && !(body.innerHTML || "").includes("data-nonask"));
    const ask = nuxAsk();
    if (ask || (open && !nuxTypeIt(on))) {
      // The words being pointed at, and nothing else. A hole around the whole
      // clue lights every word in it, which is the opposite of pointing at one
      // — and the clue stretches the hole across the question below it too, so the light
      // ends up over most of the panel. Picked off the same predicate that
      // painted the pulse, so the hole and the pulse cannot name different
      // words, and the light moves to the question below the moment the last
      // pointed word is taken.
      const lit = (ask && ask.target ? ask.target : [])
        .filter((i) => nuxPointsWord(ask, i, (S.guessing && S.guessing.picked) || []))
        .map((i) => $("gw-" + i)).filter((el) => !!el);
      if (lit.length) return lit;
      // Then "Lock in", the help button that grades it, off the class it is wearing, so the
      // hole and the pulse cannot disagree about whether it is time to press.
      const check = $("guess-tell");
      if (check && /\bwalk-point\b/.test(check.className || "")) return [check];
      // The question itself, not the whole panel. Everything already bought sits
      // in the same box above it, and a hole big enough to hold that lights the
      // part of the lesson that is over. The question is written last into the
      // body, so it is the body's last child.
      const kids = (body && body.children) || [];
      if (body) out.push(kids[kids.length - 1] || body);
      // A question asked in the clue has to light the clue words it is about,
      // not only itself: a hole that stops at the question leaves the words it
      // asks for dimmed behind the scrim. Reached whenever the walk is not
      // pointing at specific words, so the clue's own asking row decides.
      const row = $("hint-clue") && $("hint-clue").querySelector
        ? $("hint-clue").querySelector(".guess-clue.ask") : null;
      if (row) out.unshift(row);
    } else if (nuxTypeIt(on)) {
      // Type it in: the letter strip in the panel and nothing else. The line
      // gives the answer, so the pieces it was worked out from need no light,
      // and the strip types into the same entry the grid does.
      const strip = $("hint-pattern");
      if (!strip) return [];
      out.push(strip);
    } else {
      const rung = nuxRung();
      if (!rung) return [];
      // The rung and nothing else: the step being pointed at is the one thing
      // to act on, and the rungs already climbed are behind the scrim with the
      // rest of the page.
      out.push(rung);
    }
    return out;
  }

  // Puts the walk's current sentence in ONE of the two places it can be said,
  // and empties the other. `say` is the caption beside the hole when there is a
  // hole; `lit` is false when there is no hole and the line in the panel has to
  // say it, which empties the caption rather than leaving last step's words in
  // a node that is only hidden. Also
  // the write guard: this runs on every scroll event, and rewriting text that
  // has not changed is a layout on every frame of a phone scroll.
  function sayIt(line, say, lit) {
    const inSpot = !!(lit && nuxSaid && say);
    const words = { line: inSpot ? "" : nuxSaid, say: inSpot ? nuxSaid : "" };
    if (line) {
      line.classList.toggle("in-spot", inSpot);
      if (line.textContent !== words.line) line.textContent = words.line;
    }
    if (say && say.textContent !== words.say) say.textContent = words.say;
  }

  export function spotlightDraw() {
    const spot = $("spotlight");
    if (!spot) return;
    // nuxDrawn, not nux: the line and the light are the same instruction, so the
    // scrim is up exactly when the sentence explaining it is on screen.
    const els = nuxDrawn ? walkTargets() : [];
    if (!els.length) {
      spot.classList.add("hidden");
      sayIt($("nux"), $("spot-say"), false);
      return;
    }
    const boxes = els.map((e) => e.getBoundingClientRect());
    const pad = 6;
    const top = Math.min.apply(null, boxes.map((b) => b.top)) - pad;
    const left = Math.min.apply(null, boxes.map((b) => b.left)) - pad;
    // Page coordinates: the rects come back in viewport space, and the hole is
    // placed in the page so that scrolling moves the two together.
    const sy = window.pageYOffset || 0;
    const sx = window.pageXOffset || 0;
    spot.style.setProperty("top", Math.round(top + sy) + "px");
    spot.style.setProperty("left", Math.round(left + sx) + "px");
    spot.style.setProperty("width",
      Math.round(Math.max.apply(null, boxes.map((b) => b.right)) - left + pad) + "px");
    const bottom = Math.max.apply(null, boxes.map((b) => b.bottom)) + pad;
    spot.style.setProperty("height", Math.round(bottom - top) + "px");
    // The sentence rides the spotlight instead of sitting inside the hole. The
    // hole is then only ever the thing to tap, which is the point of darkening
    // the page at all: a hole stretched to reach the line in the panel is most
    // of a phone screen, and lights nothing.
    // Below the hole, unless the hole is near the foot of the window.
    // The caption is measured, not assumed: its words and the hole's width both
    // change its height, and the margin between it and the hole goes with it.
    // The scroll and resize listeners below redraw as the page moves, so the
    // side it lands on is always a fact about the window as it is now.
    const sayEl = $("spot-say");
    sayIt($("nux"), sayEl, true);
    spot.classList.remove("hidden");
    const sayH = sayEl ? sayEl.offsetHeight + 8 : 0;
    spot.classList.toggle("say-above", bottom + sayH > (window.innerHeight || document.documentElement.clientHeight));
  }

  if (window.addEventListener) {
    window.addEventListener("scroll", spotlightDraw);
    window.addEventListener("resize", spotlightDraw);
  }
