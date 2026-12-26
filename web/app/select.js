import { S } from "./state.js";
import { $, CLUE_PHONE_MQ, isTouchPrimary } from "./dom.js";
import { entryId } from "./entry.js";
import { currentLight, stepLight } from "./model.js";
import { syncCursor } from "./grid.js";
import { cellConfirmed, focusKbd, keepKbd, movePage } from "./typing.js";
import { entryCells } from "./check.js";
import { refreshAll } from "./open.js";

  // ---------- selection & movement ----------
  // The clue being worked on: in a jigsaw the one picked off the list, anywhere
  // else the light under the cursor unless an off-grid clue was picked.
  export function currentEntry() { return S.jigsaw || (S.pick && S.pick.offGrid) ? S.pick : gridEntry(); }
  // The light under the cursor, which typing, checking and clearing act on.
  export function gridEntry() {
    const c = S.cells[S.cur.y] && S.cells[S.cur.y][S.cur.x];
    if (!c) return null;
    const dir = c[S.cur.dir] ? S.cur.dir : (S.cur.dir === "across" ? "down" : "across");
    let id = c[dir];
    const all = c.shares && c.shares[dir];
    if (all) id = sharedPick(all, sharedKeep, (i) => S.byId[i].position.x === c.x && S.byId[i].position.y === c.y);
    const e = id ? S.byId[id] : null;
    if (e) sharedKeep = id;
    // On a light that leads two answers, the one picked off the clue list.
    const v = S.leadPick && S.byId[S.leadPick];
    return v && e && v.base === id ? v : e;
  }
  // Answers of one direction that run into each other share squares (a
  // puzzle's sharedLights, Genius No 267: INFLUENC[ING]RATE). A shared square
  // means the answer being worked on if it is one of them (typing or stepping
  // along it carries on through the overlap), else the one starting there,
  // else the earlier one; the clue list picks either.
  let sharedKeep = null;
  function sharedPick(ids, keep, startsHere) {
    if (keep && ids.indexOf(keep) >= 0) return keep;
    return ids.find(startsHere) || ids[0];
  }

  // Choosing a clue should put the clue in front of you. On a phone the layout
  // is a single column — grid, toolbar, hint panel, then the clue lists — so
  // picking an entry updated a panel that was off the bottom of the screen if
  // you'd come from the grid and off the top if you'd come from the list, and
  // either way you had to go looking for it. block:"nearest" is what keeps
  // this from being annoying: it scrolls the least it can, and does nothing at
  // all when the panel is already visible, which is the desktop two-column
  // case. Typing and the arrow keys do not come through here — scrolling on
  // every keystroke would be intolerable.
  // A little air above the panel when it is scrolled to the top of the screen,
  // so it reads as the top of something rather than as a cut-off.
  const HINT_SCROLL_GAP = 8;
  // scrollIntoView({block:"nearest"}) would take two goes on an iPad in
  // portrait: one tap moves a little, the next moves the rest. Three rules
  // avoid that.
  //
  // Measure late. refreshAll() has just rewritten the panel and a
  // different clue is a different height — fewer rungs up, a longer clue, a
  // wider letter strip — so the page reflows and, on iOS, the smooth scroll in
  // flight gets clamped against a document that changed under it. Measure after
  // layout, never in the same tick as the tap.
  //
  // Place absolutely. "nearest" scrolls the least it can FROM WHERE YOU ARE,
  // so the same tap lands somewhere different depending on where you started,
  // which is what "a bit, then all the way" is. Computing one absolute target
  // makes the move idempotent: after it, the panel is fully on screen, so the
  // next tap takes the already-visible branch and the page holds still. That
  // branch is also what keeps the desktop's two columns from ever scrolling.
  //
  // Measure the screen the reader can see. iOS does NOT shrink window.innerHeight
  // when the soft keyboard comes up: the layout viewport stays its full height
  // and the keys sit on top of the bottom third of it, so a panel judged "fully
  // in view" against it can be parked behind them, on an iPad. visualViewport is
  // the part still showing — and since tapping a clue also raises the keyboard,
  // this is the ordinary case, not an edge one.
  //
  // The band of the page you can actually see, in the same client coordinates
  // getBoundingClientRect() speaks. offsetTop is where the visible part starts
  // inside the layout viewport (the keyboard can push it down as well as cut it
  // short). innerHeight is the fallback for browsers without visualViewport.
  // True when #hint-clue is the phone's sticky row on top of the hint panel
  // (CLUE_PHONE_MQ) and showing.
  export function clueIsPinned() {
    const c = $("hint-clue"), grid = $("grid-wrap");
    return !!(c && grid && window.matchMedia && matchMedia(CLUE_PHONE_MQ).matches
      && c.parentNode && c.parentNode === grid.parentNode && c.getBoundingClientRect
      && c.getClientRects && c.getClientRects().length);
  }
  function visibleBand() {
    const vv = window.visualViewport;
    const band = (vv && vv.height) ? { top: vv.offsetTop || 0, bottom: (vv.offsetTop || 0) + vv.height }
      : { top: 0, bottom: window.innerHeight || 0 };
    // The home-screen app's tab bar (appnav.js) covers the foot of the screen;
    // a panel parked under it is as hidden as one under the keyboard.
    const bar = document.querySelector && document.querySelector(".tabbar");
    const rect = bar && bar.getClientRects && bar.getClientRects().length && bar.getBoundingClientRect();
    if (rect && rect.height) band.bottom = Math.min(band.bottom, rect.top);
    // The pinned clue row (step 9) covers the top of the band once it sticks, and
    // sits right above the panel before that, so the panel's top is only in view
    // below it either way.
    if (clueIsPinned()) band.top += $("hint-clue").getBoundingClientRect().height || 0;
    return band;
  }
  // One tap, one move. Scrolling the moment the tap is handled and then
  // re-placing on every visualViewport resize is a fight a phone cannot win.
  // Three things go wrong at once, and all three are the same mistake:
  // SCROLLING BEFORE THE VIEWPORT HAS STOPPED MOVING.
  //
  //   down    the first measurement happens with the keyboard still on its way
  //           in, so the band is the whole screen and the panel gets bottom-
  //           aligned to a floor that is about to rise;
  //   back up once the keyboard lands, the panel is taller than what is left of
  //           the band, so the branch below flips from bottom-aligning to top-
  //           aligning it and the page walks back the other way;
  //   wiggle  every re-place issues a fresh smooth scrollTo that clamps the one
  //           still in flight, and on a phone (not an iPad) Safari collapses its
  //           URL bar AS WE SCROLL, which fires resize, which re-places, which
  //           scrolls. The loop only stops because the window times out.
  //
  // So wait for the viewport to hold still and then scroll exactly once. Each
  // resize pushes the placement back another settle; the deadline stops Safari's
  // toolbar from deferring it indefinitely. When the keyboard is already up
  // nothing resizes at all and the wait is one settle, which reads as instant.
  const HINT_SETTLE_MS = 90;
  const HINT_DEADLINE_MS = 600;
  // And one more look afterwards, because the deadline can fire while the
  // keyboard is STILL coming in — a cold keyboard, a predictive bar, a slow
  // first tap — and then we have measured a band that is about to shrink and we
  // never look again. That reads as "worked for some but not others" on an
  // iPhone: identical code, and whether it lands depends on whether the
  // keyboard beat the deadline.
  //
  // The trigger is deliberately NOT "does the panel look wrong now" — the smooth
  // scroll is very likely still in flight at this point, so the panel legitimately
  // looks wrong and re-scrolling on that is the wiggle again. It is whether the
  // keyboard is in a different state from when we placed (see
  // confirmHintPlacement). The target
  // is safe to recompute mid-flight: y + r.top is the panel's position in the
  // document, which scrolling does not change.
  const HINT_CONFIRM_MS = 450;
  // The first tap of a session is the slow one: the keyboard has never been
  // raised, so iOS builds it cold — keys, then the predictive bar — and the
  // resize can land well past deadline + one confirm.
  // Every later tap finds the keyboard already up, resizes nothing, and lands on
  // the first placement, which is why only the first one misses.
  //
  // So the confirming look WAITS for the viewport to go quiet instead of firing
  // at a fixed delay: a viewport event inside the watch window pushes it further
  // out, and the window bounds how long it can be pushed.
  //
  // The correction is gated on the keyboard, not on a count of moves (see
  // confirmHintPlacement). Our own smooth scroll moves the visual viewport,
  // which fires the same events the keyboard does, so a correction that fired on
  // any viewport event would be a loop feeding on its own output: a pan and a
  // keyboard both just move the band. Whether a keyboard is up does not change
  // under our own scroll, so a correction gated on it cannot loop.
  //
  // How long the correction stays available after the tap. A keyboard that
  // has not started coming up yet looks exactly like a viewport that is never
  // going to move — both are silence — so the placement goes ahead against the
  // band as it is, and this window is the room the keys have to arrive in and be
  // scrolled clear of. Long enough for a cold first keyboard, which is the slow
  // one; past it the page belongs to the reader again.
  const HINT_WATCH_MS = 5000;
  // Taller than any URL bar, shorter than any soft keyboard: the two are an order
  // of magnitude apart, so nothing hinges on where in the gap this sits.
  const KEYBOARD_MIN_PX = 100;
  export function keyboardUp() {
    const vv = window.visualViewport;
    const ih = window.innerHeight || 0;
    return !!(vv && vv.height && ih && ih - vv.height >= KEYBOARD_MIN_PX);
  }
  // Nothing is ever waited for. A tap CANNOT know whether a keyboard is coming:
  // an iPad with a hardware keyboard, or one whose keyboard was dismissed with
  // the chevron, looks exactly like a phone about to raise one, so any rule
  // for guessing it holds the page still for a second on the devices where the
  // keys were never coming.
  // So: place on the settle, always, and if a keyboard does turn up it is a
  // viewport change like any other and confirmHintPlacement re-places for it.
  // A tap that guessed right costs one move; the phone that raises keys pays for
  // the correction, which is the way round it should be.
  let settleTimer = null, settleBy = 0, confirmTimer = null, placedKeys = null,
      watchUntil = 0;
  // What this tap is bringing into view. The panel itself for a new clue; the
  // rung that just opened for a tap on the ladder, because a panel taller than
  // the screen is placed by its TOP and the new rung is at the bottom, so
  // "scroll the panel into view" shows a solver everything except the thing
  // they just asked for.
  // And the panel it belongs to: the thing that has to be on the page for any of
  // this to mean anything, and what the target falls back to. Defaulting both to
  // the hint panel keeps every existing caller saying what it said; the finish
  // box passes its own, because the viewport rules here are the VIEWPORT'S —
  // a keyboard covers a scoreline exactly the way it covers a hint.
  // And where the target ends, when it is a run of the panel rather than one
  // box: the letter strip's tap targets the clue down to the strip, because
  // that is what someone typing reads. Both are on screen when the strip is
  // tapped, so nothing moves until the keys cover them, and then once.
  let placeTargetId = "hint-panel", placeOwnerId = "hint-panel", placeEndId = null;
  export function scrollToHintPanel(targetId, ownerId, endId) {
    placeTargetId = targetId || "hint-panel";
    placeOwnerId = ownerId || "hint-panel";
    placeEndId = endId || null;
    const now = Date.now();
    settleBy = now + HINT_DEADLINE_MS;
    watchUntil = now + HINT_WATCH_MS;
    if (confirmTimer) { clearTimeout(confirmTimer); confirmTimer = null; }
    armHintPlacement();
  }
  function armHintPlacement() {
    if (settleTimer) clearTimeout(settleTimer);
    // The settle, or what is left of the deadline if a resize has already eaten
    // most of it: long enough for the layout this tap caused to flush, and short
    // enough that the travel reads as the answer to the tap.
    const left = Math.max(0, settleBy - Date.now());
    settleTimer = setTimeout(() => {
      placeHintPanel();
      armConfirm(HINT_CONFIRM_MS);
    }, Math.min(HINT_SETTLE_MS, left));
  }
  // Re-arming only ever postpones the one confirm this tap is allowed; it never
  // buys another.
  function armConfirm(delay) {
    if (confirmTimer) clearTimeout(confirmTimer);
    confirmTimer = setTimeout(confirmHintPlacement, delay);
  }
  // The correction fires on the keyboard, not on the band. The band cannot say
  // who moved it: OUR OWN SMOOTH SCROLL moves it, because iOS pans the visual
  // viewport under a scroll and slides the URL bar away as well, so a
  // correction keyed on the band would give every well-placed panel a second
  // move — down, then up a little, on iOS.
  //
  // The keyboard can say. It is the one thing we were unsure about when we
  // measured, it is the only thing that can invalidate the placement, and at a
  // hundred pixels it is out of reach of a pan or a toolbar. So: re-place only
  // if the keyboard is not in the state it was in when we placed. A tap that
  // measured the truth costs exactly one move; the correction is left for the
  // tap that guessed.
  // What bounds the correction is the KEYBOARD, not a budget: our own smooth
  // scroll, a URL bar sliding away and a pan all cost nothing and cannot feed
  // the wiggle, because none of them changes whether a keyboard is up. A counted
  // allowance could not tell those apart — whichever event fired first would
  // spend it, and the keys would then come up over the clue with nothing left
  // to move it. Every transition inside the watch window is corrected for —
  // keys up and keys away, however many times either happens — and once the
  // window is past the page belongs to the reader again.
  function confirmHintPlacement() {
    confirmTimer = null;
    if (placedKeys === null || Date.now() > watchUntil) return;
    if (keyboardUp() === placedKeys) return;
    placeHintPanel();
  }
  // Only ever called off that timer, so layout has long since flushed and there
  // is nothing to measure a frame later for.
  function placeHintPanel() {
    settleTimer = null; settleBy = 0;
    const panel = $(placeOwnerId);
    if (!panel || panel.classList.contains("hidden")) return;
    // Falls back to the whole panel whenever the target is not on screen — a
    // rung that this clue does not have, or a render that dropped it.
    let p = (placeTargetId !== placeOwnerId && $(placeTargetId)) || panel;
    if (!p.getBoundingClientRect) return;
    let r = p.getBoundingClientRect();
    if (!r.height && p !== panel) { p = panel; r = panel.getBoundingClientRect(); }
    const end = p !== panel && placeEndId && $(placeEndId);
    const er = end && end.getBoundingClientRect();
    if (er && er.height && er.bottom > r.bottom) {
      r = { top: r.top, bottom: er.bottom, height: er.bottom - r.top };
    }
    const band = visibleBand();
    const vh = band.bottom - band.top;
    if (vh <= 0 || !r.height) return;
    // What we were unsure about when we measured, for confirmHintPlacement to
    // compare against. Recorded even when we decide not to scroll: "already in
    // view" measured against a band the keyboard is still eating is the same
    // wrong answer as any other.
    placedKeys = keyboardUp();
    if (r.top >= band.top && r.bottom <= band.bottom) return;   // all there already
    // A run only decides WHETHER to move. Once it must, the whole panel goes if
    // it fits, so the rungs being typed from stay on screen with it.
    if (end) {
      const pr = panel.getBoundingClientRect();
      if (pr.height <= vh - HINT_SCROLL_GAP) r = pr;
    }
    const y = window.pageYOffset || 0;
    // Too tall to fit, or hanging off the top: line its top up with the top of
    // the band. Otherwise it is below, so pull its bottom up to the band's floor.
    const top = (r.height > vh - HINT_SCROLL_GAP || r.top < band.top)
      ? y + r.top - band.top - HINT_SCROLL_GAP
      : y + r.bottom - band.bottom + HINT_SCROLL_GAP;
    // Smooth: the travel is how the reader keeps their place.
    movePage(top);
  }
  // settleBy and watchUntil are the whole guard: a resize matters only while a tap
  // is waiting to land, or while the keyboard it asked for could still be on its
  // way in. A keyboard raised for something else, a dismissal, a rotation or the
  // URL bar sliding away under an ordinary scroll must not yank the page out from
  // under someone who is reading.
  // Both events, because the keyboard does not always resize the band: when the
  // page cannot scroll any further iOS PANS the visual viewport instead, which
  // moves offsetTop and fires scroll only. Measuring through that gap gives a
  // band starting at 0 when it really starts sixty pixels down.
  if (window.visualViewport && window.visualViewport.addEventListener) {
    const settling = () => {
      if (settleBy) armHintPlacement();
      // Confirm on the CONFIRM delay, not the shorter settle one: our own smooth
      // scroll makes a phone's URL bar slide away, which fires here, and looking
      // 90ms in means measuring mid-flight and re-scrolling on it — the wiggle.
      else if (Date.now() < watchUntil) armConfirm(HINT_CONFIRM_MS);
    };
    window.visualViewport.addEventListener("resize", settling);
    window.visualViewport.addEventListener("scroll", settling);
    window.visualViewport.addEventListener("resize", syncCursor);
  }
  if (document.addEventListener) {
    document.addEventListener("focusin", () => setTimeout(syncCursor, 300));
    document.addEventListener("focusout", () => setTimeout(syncCursor, 300));
  }
  // A keyboard raised for another field is that field's, so focus landing
  // anywhere but the hidden inputs ends the tap's watch: the picker's search
  // box must not drag the page back down to the clue.
  if (document.addEventListener) document.addEventListener("focusin", (ev) => {
    const id = ev.target && ev.target.id;
    if (id === "kbd" || id === "ana-kbd") return;
    watchUntil = 0; settleBy = 0;
    if (settleTimer) { clearTimeout(settleTimer); settleTimer = null; }
    if (confirmTimer) { clearTimeout(confirmTimer); confirmTimer = null; }
  });

  // Every tap on the grid brings the clue to you, including a tap on the entry
  // already selected: 1-across is selected before you touch anything, so
  // starting the puzzle by tapping its first square must still bring the clue
  // into view.
  //
  // Nothing needs gating on the selection changing: typing and the arrow keys
  // do not come through here, and placeHintPanel already does nothing when the
  // panel is fully in the visible band. A tap is a deliberate act; treat every
  // one the same.
  export function onCellClick(c) {
    S.leadPick = null;
    if (!S.jigsaw) S.pick = null;
    if (S.cur.x === c.x && S.cur.y === c.y) {
      const other = S.cur.dir === "across" ? "down" : "across";
      if (c[other]) S.cur.dir = other;
    } else {
      S.cur.x = c.x; S.cur.y = c.y;
      if (!c[S.cur.dir]) S.cur.dir = c.across ? "across" : "down";
    }
    // Picking a square picks a CLUE and does not raise the keyboard: the first
    // thing the ladder does with a clue you have just picked is ask you a
    // question you answer by tapping, and a keyboard over the bottom half of
    // the screen buries it. The letter strip under the clue
    // is where typing starts, and it is the only thing that summons one.
    // A jigsaw's square picks no clue, so tapping one is a decision to type.
    if (S.jigsaw) focusKbd(); else keepKbd();
    S.hintFocus = S.jigsaw ? S.hintFocus : null;
    refreshAll();
    if (!S.jigsaw && currentEntry()) followPick();
  }
  // A touch screen has to be taken to the clue and its letter strip, because
  // that strip is where a soft keyboard is summoned. With a mouse and a
  // keyboard the letters go straight into the grid (the document keydown
  // handler), so a pick leaves the page where it is. CT_PANEL_SCROLL: test
  // harnesses that predate this keep the old behaviour (tools/fake_dom.js).
  function followPick() {
    if (isTouchPrimary() || window.CT_PANEL_SCROLL) scrollToHintPanel();
  }

  // Picking a clue off the list. A jigsaw's clue, and an off-grid one, stays off the grid.
  export function selectEntry(e, jumpToStart) {
    if (!S.jigsaw && !e.offGrid) { moveToEntry(e, jumpToStart); return; }
    S.hintFocus = null;
    S.pick = e;
    refreshAll();
    scrollToHintPanel();
  }

  function moveToEntry(e, jumpToStart) {
    S.hintFocus = null;
    S.leadPick = e.vid || null;
    if (!S.jigsaw) S.pick = null;
    sharedKeep = e.vid ? e.base : entryId(e);
    S.cur.dir = e.direction;
    if (jumpToStart || !cellInEntry(S.cur.x, S.cur.y, e)) {
      // jump to first empty cell of the entry, else its start
      let target = null;
      for (let i = 0; i < e.length; i++) {
        const c = cellAt(e, i);
        if (!c.letter && !target) target = c;
      }
      const c0 = target || cellAt(e, 0);
      S.cur.x = c0.x; S.cur.y = c0.y;
    }
    refreshAll();
    followPick();
  }

  export const cellAt = (e, i) => S.cells[e.position.y + (e.direction === "down" ? i : 0)][e.position.x + (e.direction === "across" ? i : 0)];
  export const cellInEntry = (x, y, e) =>
    (e.direction === "across" && y === e.position.y && x >= e.position.x && x < e.position.x + e.length) ||
    (e.direction === "down" && x === e.position.x && y >= e.position.y && y < e.position.y + e.length);

  export function moveInEntry(delta) {
    const e = gridEntry();
    if (!e) { stepLight(delta); return; }
    const i = e.direction === "across" ? S.cur.x - e.position.x : S.cur.y - e.position.y;
    const j = Math.min(e.length - 1, Math.max(0, i + delta));
    const c = cellAt(e, j);
    S.cur.x = c.x; S.cur.y = c.y;
  }

  export function moveSpatial(dx, dy) {
    let { x, y } = S.cur;
    const { rows, cols } = S.P.dimensions;
    for (;;) {
      x += dx; y += dy;
      if (x < 0 || y < 0 || x >= cols || y >= rows) return;
      if (S.cells[y][x]) break;
    }
    S.cur.x = x; S.cur.y = y;
    const c = S.cells[y][x];
    const wantDir = dx !== 0 ? "across" : "down";
    if (c[wantDir]) S.cur.dir = wantDir;
    else S.cur.dir = c.across ? "across" : "down";
  }

  // After typing, land on the next square that still needs a letter — squares
  // already filled by a crossing entry are not worth stopping on. If everything
  // ahead is filled, fall back to a plain one-square step so the cursor still
  // moves (and typing over a letter stays possible).
  // Overtyping: when the square just typed in already held a letter, the cursor
  // goes to the very next square in the entry even if that one is filled, so a
  // filled word can be retyped straight through. Only locked squares are skipped.
  export function advanceToGap(overtype) {
    const e = gridEntry();
    const light = e ? entryCells(e) : currentLight();
    const i = light ? light.findIndex((c) => c && c.x === S.cur.x && c.y === S.cur.y) : -1;
    if (overtype && light && i >= 0) {
      const nxt = light.slice(i + 1).find((c) => c && !cellConfirmed(c));
      if (nxt) { S.cur.x = nxt.x; S.cur.y = nxt.y; return; }
    }
    if (!e) {
      const gap = light && light.slice(i + 1).find((c) => !c.letter);
      if (gap) { S.cur.x = gap.x; S.cur.y = gap.y; } else stepLight(1);
      return;
    }
    for (let j = i + 1; j < e.length; j++) {
      const c = cellAt(e, j);
      if (!c.letter) { S.cur.x = c.x; S.cur.y = c.y; return; }
    }
    moveInEntry(1);
  }

  export function stepEntry(delta) {
    const e = gridEntry();
    const lights = S.entries.filter((g) => !g.offGrid);
    let i = lights.indexOf(e);
    i = (i + delta + lights.length) % lights.length;
    moveToEntry(lights[i], true);
  }
