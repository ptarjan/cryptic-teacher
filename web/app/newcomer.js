import { S } from "./state.js";
import { $ } from "./dom.js";
import { arrived, beacon, SYNC_RESERVED } from "./count.js";
import { store } from "./store.js";
import { annOf, entryKey } from "./entry.js";
import { BY_ID } from "./ids.js";
import { loadPuzzle } from "./index.js";
import { savedProgress } from "./progress.js";
import { paper, paperHides } from "./paper.js";
import { piecesToSell } from "./pieces.js";
import { builtLetters } from "./formula.js";
import { currentEntry, selectEntry } from "./select.js";
import { movePage } from "./typing.js";
import { groupSolved, isEntrySolved } from "./check.js";
import { ANSWER_RUNG, isShown, rungBase, shownRungs } from "./steps.js";
import { ladderFor } from "./ladder.js";
import { GUESSABLE, guessAsk } from "./ask.js";
import { openHas, openPuzzle, refreshAll } from "./open.js";

  /* ---------- new or returning visitors ----------
     The tally is kept in this browser and only a bucket leaves it, once a day, so the server cannot join two
     visits into one visitor. It counts browsers, not people: a second device or a cleared store is new again. */
  function hasAnySave() {
    // No storage: treated as a browser with nothing in it.
    return store.keys().some((k) => k.indexOf("ct:") === 0 && !SYNC_RESERVED[k.slice(3)]);
  }

  const isFirstVisit = (seen) => (seen ? seen.days === 1 : !hasAnySave());
  export function reportVisit() {
    // UTC, because the Worker dates the key in UTC.
    const today = new Date().toISOString().slice(0, 10);
    const seen = store.get("ct:seen", null);
    // Decided above the once-a-day gate, and from the tally: a browser that has already loaded the site today
    // must still be offered the first-visit lines, for instance after a reload.
    const first = isFirstVisit(seen);
    nuxSeed(first);
    // Only once the page has a reader (reader.js). The tally is written then too, so a page nobody read does
    // not turn tomorrow's first visit into a "return".
    if (window.CTReader) window.CTReader.when(() => {
      const seenNow = store.get("ct:seen", null);
      if (seenNow && seenNow.last === today) return;
      const days = (seenNow ? seenNow.days : (hasAnySave() ? 1 : 0)) + 1;
      store.set("ct:seen", { last: today, days });
      beacon(days === 1 ? "visit-new" : days < 5 ? "visit-return" : "visit-regular");
    });
  }

  /* ---------- the first grid ----------
     Lines that teach a new arrival the hint ladder, one at a time, in the hint panel beside the buttons they are
     about. Each is spent by the solver doing what it asks for. Only a browser whose first ever visit this is gets
     them (reportVisit).

     A cursor, not a set of flags: exactly one line is current and everything that spends one advances the same
     integer, so nothing can show two, show them out of order or bring one back. */
  const NUX_KEY = "ct:nux";
  const NUX_LINES = [
    // The first step is a dialog, not a line: on a phone the hint panel the lines live in starts two screens
    // down. Its text is in index.html (#welcome) because it holds markup.
    { id: "welcome", modal: true },
    // The walk. It outlives its first press, and what it says is `moment`'s; spent by the last rung or by solving.
    { id: "ladder" },
  ];
  // An integer index into NUX_LINES, or null for a browser that is owed none of them. undefined until the
  // first visit this code has seen, which is the only time the question can be asked.
  let nux = store.get(NUX_KEY, undefined);
  let nuxDrawn = null;   // the sentence currently on screen, so a keystroke redraws nothing
  // The sentence the walk is saying now, "" for none. It can be said in two places, the line in the panel or the
  // caption beside the spotlight, and the node not saying it must be EMPTY: hiding it in CSS alone would show the
  // instruction twice under a stale stylesheet.
  let nuxSaid = "";
  // Each sentence of the walk is said once. It stays up while the walk stands at the place it was said (`here`, with
  // the sentences said there in `now`), and is in `said` for good once the walk has left that place. Kept for the
  // tab, so a reload says again only the sentence it interrupted.
  const SAID_KEY = "ct:nux-said";
  const said = new Set(store.session.get(SAID_KEY, []));
  const now = new Set();
  let here = null;
  // The tour asked for again from the menu: it is no newcomer's, so nothing of it is counted, and a reload ends it.
  let replay = false;
  // The first screen is the #tap-hint box above the puzzle, with the dialog behind its button.
  // typedYet hides the line once a letter is typed.
  let introOpen = false, typedYet = false;
  // The home page's easy puzzle links here with &walk=1 (tools/page_home.py). Read once, as the page starts: opening
  // the puzzle rewrites the address without it.
  let fromHome = typeof location !== "undefined" && new URLSearchParams(location.search).has("walk");

  function nuxSeed(first) {
    if (nux !== undefined) return;
    nux = first ? 0 : null;
    store.set(NUX_KEY, nux);
    if (first && !fromHome) arrived("seen", "box");
  }

  // Spends the current line, whichever it is: taking a hint or solving a clue is what every line asks for.
  export function nuxAdvance() {
    if (typeof nux !== "number" || nux >= NUX_LINES.length) return;
    setNux(nux + 1);
  }
  function setNux(n) {
    nux = n;
    store.set(NUX_KEY, replay ? NUX_LINES.length : n);
  }

  // What taking a rung does to the cursor. The ladder line is about the whole row, so only its last rung
  // spends it; any other line is spent at once. Nothing is drawn here: the redraw that follows a rung knows the
  // next question, and a sentence drawn before it would be spent unseen.
  export function nuxRungTaken(e) {
    if (!nuxPointsAtRung() || ladderFor(e).every((st) => isShown(e, st.key))) nuxAdvance();
  }

  // Whether the ladder line is current, so a rung should be pointed at.
  function nuxPointsAtRung() {
    return typeof nux === "number" && NUX_LINES[nux] && NUX_LINES[nux].id === "ladder";
  }

  // Which rung the lesson may light: one that asks before it tells, so that opening it can be free. Any other costs
  // score, and the walk must not spend a newcomer's score, so the light goes out and waits.
  const asksFirst = (e, key) => !!(GUESSABLE[rungBase(key)] && guessAsk(e, key, 0));

  // The last move of the walk: once the pieces are out, typing the answer yourself is the free way to finish,
  // and what is left in the row charges. So the light leaves the ladder.
  function nuxTypeIt(e) {
    if (S.jigsaw || !nuxPointsAtRung() || !e || isEntrySolved(e)) return false;
    const steps = ladderFor(e);
    if (!steps.length) return false;
    // A rung taken in pieces is not finished until its last piece is out.
    if (isShown(e, "blocks") && piecesToSell(e)) return false;
    // Not before they have taken a hint: a clue with no askable rung would otherwise open the walk by demanding
    // the answer.
    if (!shownRungs(e).some((r) => r !== ANSWER_RUNG)) return false;
    return steps.every((st) => isShown(e, st.key) || !asksFirst(e, st.key));
  }

  // The question the walk is inside, or null when there is none or it holds nothing to point at.
  function standingAsk(e) {
    if (!S.guessing || entryKey(e) !== S.guessing.key) return null;
    const ask = guessAsk(e, S.guessing.rung, S.guessing.step);
    if (!ask) return null;
    if (ask.choices) return ask.answer ? ask : null;
    return (ask.target || []).length ? ask : null;
  }
  const allPicked = (ask) => ask.target.every((i) => (S.guessing.picked || []).indexOf(i) >= 0);

  // What the walk is about now: `key` names its sentence, and `place` changes with the clue, the steps open and the
  // question. `fresh` is whether that sentence is still to be said here; all the walk shows goes by it (the sentence,
  // the light and the pulse), so the page is never dark, and no word is pointed at, without words.
  // It only reads: the panel asks it while it is being drawn, and nuxDraw notes what was said.
  function moment() {
    const e = nuxPointsAtRung() ? currentEntry() : null;
    if (!e || groupSolved(e)) return null;
    const ask = standingAsk(e), typeIt = !ask && nuxTypeIt(e), open = shownRungs(e).length;
    const key = ask ? (ask.choices ? "choice" : "words") : typeIt ? "type" : open ? "again" : "start";
    const place = [entryKey(e), typeIt ? key : open, ...(ask ? [S.guessing.rung, S.guessing.step] : [])].join("|");
    const spent = place === here ? said : new Set([...said, ...now]);
    // "start" introduces the hints, so it is only ever the first thing said.
    return { e, ask, key, place, fresh: !spent.has(key) && !(key === "start" && spent.size) };
  }
  const telling = () => { const at = moment(); return at && at.fresh ? at : null; };

  // What answers the question wears the pulse the rung wore. It points and does not name the words, because the
  // gesture is the lesson. After the first question it goes: lighting the words gives the next answer away.
  export function nuxAsk() {
    const at = telling();
    return at && at.ask;
  }
  export const nuxPointing = () => !!nuxAsk();
  export const nuxPointsRung = (e, key) => !!telling() && asksFirst(e, key);
  export const nuxPointsStrip = () => (telling() || {}).key === "type";

  // Whether word `i` of the clue is what the walk is pointing at. A word already picked stops pulsing.
  export function nuxPointsWord(ask, i, picked) {
    return !!(ask && (ask.target || []).indexOf(i) >= 0
              && (picked || []).indexOf(i) < 0 && nuxPointing());
  }

  // Whether the walk has moved on to the button that grades the question: every pointed word is picked.
  export const nuxPointsCheck = (ask) => !!ask && !ask.choices && allPicked(ask);

  // The words themselves. Why it is worth doing comes after what to do, and once.
  function wordsFor({ key, ask, e }) {
    const why = said.has("why") ? "" : " Working out a step yourself is free.";
    if (key === "words" && allPicked(ask)) return "Now tap the \u201CLock in\u201D button to check your answer.";
    return key === "words" ? `Tap the lit-up word${ask.target.length > 1 ? "s" : ""} in the clue.` + why
      : key === "choice" ? "Tap the lit-up choice." + why
      : key === "type" ? typeItLine(e)
      : key === "again" ? "That step is open. Keep going, and stop as soon as you can see the answer."
      : "Stuck? Every clue is explained here, one step at a time. Tap the words a step asks for, or tap Just tell me for a hint.";
  }

  // Called from the page's one keydown handler (keys.js), not a second document listener, which would sit ahead
  // of it and shift every index into the list of listeners.
  export function nuxTyped(ev) {
    if (!typedYet && /^[a-zA-Z]$/.test(ev.key)) { typedYet = true; nuxDraw(); }
  }

  // The clue a walk can begin on: unsolved, with no step open and a free question to ask. The one on screen if it
  // will do. None on paper, where there are no hints.
  function freshClue() {
    if (S.jigsaw || paperHides()) return null;
    return [currentEntry(), ...S.entries].find((e) => e && !e.offGrid && annOf(e) && !groupSolved(e)
      && !shownRungs(e).length && ladderFor(e).some((st) => asksFirst(e, st.key))) || null;
  }

  // Starting leaves the cursor on the ladder line, the one the dialog just promised.
  function startWalk() {
    introOpen = false;
    const e = freshClue();
    if (e && e !== currentEntry()) selectEntry(e, true);
    nuxAdvance();
    // The rung row was built before the walk began, so it carries no mark until it is redrawn.
    refreshAll();
    if (!replay) {
      beacon("nux-start");
      arrived("walk");
    }
    // On a phone the panel is below the fold.
    const panel = $("hint-panel");
    if (panel) movePage(panel, { block: "center" });
  }

  // The home page's easy puzzle, for the tour when the open one has no clue for it. Its address is in the home page's
  // button (tools/page_home.py), which is in this same document. Not one already begun, nor when it would open on
  // paper.
  function easyPuzzle() {
    const link = document.querySelector(".front-start a");
    const id = link && new URL(link.href, location.href).searchParams.get("p");
    return id && BY_ID[id] && !paper.on && id !== S.P.id && !savedProgress()[id] ? id : null;
  }
  export const canTour = () => !!(easyPuzzle() || freshClue());

  // "show the tour again", in the puzzle's menu.
  export function tourAgain() {
    const begin = () => {
      replay = true;
      [said, now].forEach((s) => s.clear());
      here = S.guessing = S.arrivedAt = S.wheelOn = S.helpOn = null;
      setNux(0);
      startWalk();
    };
    if (freshClue()) { begin(); return; }
    const id = easyPuzzle();
    if (id) loadPuzzle(id, () => { if (window.CRYPTIC_PUZZLES[id]) { openPuzzle(id); begin(); } });
  }

  // Closing the dialog or the walk spends every line, so neither comes back.
  function endWalk() {
    introOpen = false;
    setNux(NUX_LINES.length);
    // Takes the pulse off the step or word the walk was pointing at, too.
    refreshAll();
    if (!replay) beacon("nux-skip");
  }

  // The home page's easy puzzle begins the walk by itself, with no dialog. Whoever has begun or closed it before
  // just gets the puzzle.
  export function nuxFromHome() {
    if (!fromHome) return;
    fromHome = false;
    if (nux !== 0) return;
    arrived("easy", "home");
    startWalk();
  }

  export function bindWelcome() {
    const go = $("welcome-go"), skip = $("welcome-skip"), open = $("intro-open");
    if (!go) return;
    if (open) open.onclick = () => { introOpen = true; nuxDraw(); };
    go.onclick = startWalk;
    if (skip) skip.onclick = endWalk;
    // Beside the walk's sentence, in whichever of its two places that is.
    for (const close of [$("spot-close"), $("nux-close")]) {
      if (!close) continue;
      close.onclick = endWalk;
      // Keeps the focus, and with it a phone's keyboard, where it is.
      close.onmousedown = (ev) => ev.preventDefault();
    }
  }

  // The tour gives the answer itself: the lesson here is where it goes and that typing it costs nothing.
  function typeItLine(e) {
    const ann = annOf(e) || {};
    // The pieces make the word; an altered entry (alteration) is then entered as something else.
    const word = String(builtLetters(ann) || "").trim();
    return (word ? "You have every piece now, and they make " + word
                     + (ann.entered && !ann.shares && ann.entered !== word ? ", entered as " + ann.entered : "") + ". Type it"
                   : "You have every piece now. Put them together and type the answer")
      + " into the highlighted squares — typing it in yourself finishes a clue without using a hint.";
  }

  // Drawn from refreshAll, after the panel it sits in. Every line waits for the row of rungs to exist: a clue with
  // no annotation has no ladder to explain.
  export function nuxDraw() {
    const el = $("nux");
    if (!el) return;
    const line = (typeof nux === "number") ? NUX_LINES[nux] : null;
    const modal = $("welcome");
    // Above the redraw guard below: the dialog and the line are two states of one cursor, and whichever is not
    // current has to go.
    if (modal) modal.classList.toggle("hidden", !(line && line.modal && introOpen));
    // First visit: no dialog in the way, just the box above the puzzle.
    const tap = $("tap-hint");
    if (tap) tap.classList.toggle("hidden", !(line && line.modal && !introOpen && !typedYet));
    const stuck = $("tap-stuck");
    if (stuck) {
      const said = S.meta && ["answers", "none"].includes(openHas()) ? "This one has no hints yet, but most here do." : "Stuck? Every clue has hints.";
      if (stuck.textContent !== said) stuck.textContent = said;
    }
    const live = !!line && !line.modal
                 && !$("hint-panel").classList.contains("hidden")
                 && $("hint-track").childElementCount > 0;
    // The funnel: one name per tour line, the first time it is actually on screen.
    if (live && !replay) beacon("nux-" + line.id);
    const at = live ? moment() : null;
    if (at && at.place !== here) {
      now.forEach((k) => said.add(k));
      now.clear();
      here = at.place;
      store.session.set(SAID_KEY, [...said]);
    }
    // Outside the guard: spotlightDraw puts the words on screen on every redraw.
    nuxSaid = at && at.fresh ? wordsFor(at) : "";
    if (nuxSaid) now.add(at.key);
    if (nuxSaid && at.ask) now.add("why");
    const want = nuxSaid || null;
    if (nuxDrawn !== want) {
      nuxDrawn = want;
      el.classList.toggle("hidden", !want);
      // The strip is at the top of the panel, and the last rung press left the eye at the bottom of the row.
      const strip = want && at.key === "type" ? $("hint-pattern") : null;
      if (strip) movePage(strip, { block: "center" });
    }
    // Outside the redraw guard: the target can move while the sentence stays the same.
    spotlightDraw();
  }

  /* The spotlight: the rest of the page goes behind a scrim and what the line is about keeps the light. With
     nothing to point at, the scrim is down.

     The hole goes over whatever already carries the pulse, so the two cannot disagree. It is re-measured on every
     scroll and resize, because the dialog hands off with a smooth scroll and the rect is stale before the page
     stops moving. The scrim lets taps through, so a solver can ignore it. */
  function nuxRung() {
    if (!nuxPointsAtRung()) return null;
    const row = $("hint-track");
    return (row && [...row.children].find((c) => /\brung-point\b/.test(c.className || ""))) || null;
  }

  // What the walk is pointing at, for one hole to cover. Nothing that charges is ever inside the light.
  function walkTargets() {
    const on = currentEntry();
    const body = $("hint-body");
    const out = [];
    // Branched on the same two tests as the sentence, in the same order, so the hole and the line agree. The
    // panel's own markup says whether a question is up: `S.guessing` outlives its question, so it cannot be the
    // test. A step with nothing to ask shows its "Show me" card under the same class, marked data-nonask; that
    // opens no hole.
    const open = !!(body && /class="hint-step guess"/.test(body.innerHTML || "")
      && !(body.innerHTML || "").includes("data-nonask"));
    const ask = nuxAsk();
    if (ask || (open && !nuxTypeIt(on))) {
      // Only the words being pointed at: a hole round the whole clue would light every word in it. Picked by the
      // predicate that paints the pulse, so the two cannot name different words.
      const lit = (ask && ask.target ? ask.target : [])
        .filter((i) => nuxPointsWord(ask, i, (S.guessing && S.guessing.picked) || []))
        .map((i) => $("gw-" + i)).filter((el) => !!el);
      if (lit.length) return lit;
      const choice = ask && ask.choices && $("gc-" + ask.choices.indexOf(ask.answer));
      if (choice) return [choice];
      // Then "Lock in", the help button that grades it, found by the class that makes it pulse.
      const check = $("guess-tell");
      if (check && /\bwalk-point\b/.test(check.className || "")) return [check];
      // Then the question itself, not the whole panel, which also holds the steps already taken. The question is
      // written last into the body, so it is the body's last child.
      const kids = (body && body.children) || [];
      if (body) out.push(kids[kids.length - 1] || body);
      // A question asked in the clue lights the clue words it is about too, or they would be dimmed.
      const row = $("hint-clue") && $("hint-clue").querySelector
        ? $("hint-clue").querySelector(".guess-clue.ask") : null;
      if (row) out.unshift(row);
    } else if (nuxTypeIt(on)) {
      // Type it in: only the letter strip, which types into the same entry the grid does.
      const strip = $("hint-pattern");
      if (!strip) return [];
      out.push(strip);
    } else {
      const rung = nuxRung();
      if (!rung) return [];
      // Only the rung: the ones already climbed stay behind the scrim.
      out.push(rung);
    }
    return out;
  }

  // Puts the walk's sentence in ONE of the two places it can be said and empties the other: the caption `say` when
  // there is a hole (`lit`), else the line in the panel. Text is written only when it changed, because this runs
  // on every scroll event and each rewrite costs a layout.
  function sayIt(line, say, lit) {
    const inSpot = !!(lit && nuxSaid && say);
    const words = { line: inSpot ? "" : nuxSaid, say: inSpot ? nuxSaid : "" };
    if (line) {
      line.classList.toggle("in-spot", inSpot);
      if (line.textContent !== words.line) line.textContent = words.line;
    }
    if (say && say.textContent !== words.say) say.textContent = words.say;
  }

  // The panel can move with no scroll, resize or redraw of its own: on a wide screen it settles under the clue lists
  // after the puzzle opens. So while the light is up, each frame checks that its target is still where it was drawn.
  let drawn = null;    // { els, at }: what the hole was last drawn over, and where that was on the page
  let following = false;
  function pagePlace(els) {
    return els.map((el) => {
      const b = el.getBoundingClientRect();
      return [b.left + (window.pageXOffset || 0), b.top + (window.pageYOffset || 0), b.width, b.height]
        .map(Math.round).join(",");
    }).join(" ");
  }
  function follow() {
    if (following || !drawn || !window.requestAnimationFrame) return;
    following = true;
    window.requestAnimationFrame(() => {
      following = false;
      if (drawn && pagePlace(drawn.els) !== drawn.at) spotlightDraw();
      follow();
    });
  }

  function spotlightDraw() {
    const spot = $("spotlight");
    if (!spot) return;
    // nuxDrawn, not nux: the scrim is up only while the sentence explaining it is on screen.
    const els = nuxDrawn ? walkTargets() : [];
    drawn = els.length ? { els: els, at: pagePlace(els) } : null;
    follow();
    if (!els.length) {
      spot.classList.add("hidden");
      sayIt($("nux"), $("spot-say"), false);
      return;
    }
    const boxes = els.map((e) => e.getBoundingClientRect());
    const pad = 6;
    const top = Math.min.apply(null, boxes.map((b) => b.top)) - pad;
    const left = Math.min.apply(null, boxes.map((b) => b.left)) - pad;
    // Page coordinates, so that scrolling moves the hole with the page; the rects are in viewport space.
    const sy = window.pageYOffset || 0;
    const sx = window.pageXOffset || 0;
    spot.style.setProperty("top", Math.round(top + sy) + "px");
    spot.style.setProperty("left", Math.round(left + sx) + "px");
    spot.style.setProperty("width",
      Math.round(Math.max.apply(null, boxes.map((b) => b.right)) - left + pad) + "px");
    const bottom = Math.max.apply(null, boxes.map((b) => b.bottom)) + pad;
    spot.style.setProperty("height", Math.round(bottom - top) + "px");
    // The sentence sits beside the hole, not inside it: a hole stretched to reach the panel's line would light
    // most of a phone screen. The caption is measured because its words change its height.
    sayIt($("nux"), $("spot-say"), true);
    spot.classList.remove("hidden");
    const card = $("spot-card");
    // It starts at the hole's left edge, moved back as far as it takes to stay in the window.
    // The page's width, not innerWidth, which on a phone grows with whatever sticks out.
    const room = (document.documentElement ? document.documentElement.clientWidth : window.innerWidth || 0) - 12;
    if (card) card.style.setProperty("left", Math.round(Math.min(0, room - (card.offsetWidth || 0) - left)) + "px");
    // Above the hole where there is no room below. Then held inside what the solver can see, whatever the page is
    // scrolled to and with a keyboard up: it holds the way out, which must be on screen while the page is dark.
    const seen = window.visualViewport || { offsetTop: 0, height: window.innerHeight };
    const gap = 8, tall = (card && card.offsetHeight) || 0;
    const first = seen.offsetTop + gap, last = seen.offsetTop + seen.height - tall - gap;
    const y = bottom + gap <= last ? bottom + gap : top - gap - tall;
    if (card) card.style.setProperty("top", Math.round(Math.max(first, Math.min(y, last)) - top) + "px");
  }

  if (window.addEventListener) {
    window.addEventListener("scroll", spotlightDraw);
    window.addEventListener("resize", spotlightDraw);
    if (window.visualViewport) ["scroll", "resize"].forEach((t) => window.visualViewport.addEventListener(t, spotlightDraw));
  }
