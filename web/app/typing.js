import { S } from "./state.js";
import { $, reduceMotion, softKeyboardPossible } from "./dom.js";
import { squareKey } from "./text.js";
import { beacon } from "./count.js";
import { saveState } from "./progress.js";
import { advanceToGap, keyboardUp, moveInEntry, moveSpatial, stepEntry } from "./select.js";
import { checkSolvedEntries, entryCells, isEntrySolved, pulseCells } from "./check.js";
import { refreshAll } from "./open.js";

  // ---------- typing ----------
  // A word this puzzle has confirmed is not yours to unmake. Every letter in it
  // is right and the grid has said so, so there is nothing a keystroke on one
  // can be except an accident — including the accident of backspacing through it
  // from the crossing entry you are actually typing in, which is the same letter
  // seen from the side.
  // Typing over a letter is a delete with a letter on the end of it, so it is
  // refused in the same place. Clearing the whole puzzle still clears it: that
  // is asked for, by name, and this is only ever about the accidents.
  // A lock nobody can see is a keyboard that reads as broken, so every refusal
  // answers on the square it was refused on: the letter pulses, and the cursor
  // moves the way the keystroke was asking it to. The grid itself stays unpainted
  // — a standing tint on finished words is noise across a filling grid.
  function confirmedCells() {
    const s = new Set();
    S.entries.forEach((e) => {
      if (isEntrySolved(e)) entryCells(e).forEach((c) => { if (c && c.letter) s.add(c); });
    });
    return s;
  }
  export function cellConfirmed(c) { return !!c && !!c.letter && (c.printed || confirmedCells().has(c)); }

  export function typeLetter(ch) {
    const c = S.cells[S.cur.y][S.cur.x];
    if (!c) return;
    if (cellConfirmed(c)) { pulseCells([c]); advanceToGap(true); refreshAll(); return; }
    const overtype = !!c.letter;
    beacon("letter");
    c.letter = ch; c.wrong = false; c.revealed = false;
    checkSolvedEntries(true);
    advanceToGap(overtype);
    refreshAll(); saveState();
  }

  export function clearCell(c) {
    if (!c) return;
    if (cellConfirmed(c)) { pulseCells([c]); return; }
    c.letter = ""; c.wrong = false;
  }

  // A locked letter is not yours to delete, but Backspace on one still has to
  // move: the square before it is the one that was being reached for, and a
  // cursor that stays put reads as a dead key. It moves one square per press,
  // the mirror of typing's advance, and deletes nothing on the way — the letter
  // behind the lock was not the one under the cursor.
  export function backspace() {
    const c = S.cells[S.cur.y][S.cur.x];
    if (cellConfirmed(c)) { pulseCells([c]); moveInEntry(-1); refreshAll(); return; }
    if (c && c.letter) clearCell(c);
    else { moveInEntry(-1); clearCell(S.cells[S.cur.y][S.cur.x]); }
    refreshAll(); saveState();
  }

  export function onKey(ev) {
    if ($("app").classList.contains("hidden")) return;
    // A key on the grid hands the clue back from an off-grid one to the cursor's.
    if (!S.jigsaw && S.pick) { S.pick = null; refreshAll(); }
    const k = ev.key;
    if (squareKey(k)) { typeLetter(k.toUpperCase()); ev.preventDefault(); }
    else if (k === "Backspace") { backspace(); ev.preventDefault(); }
    else if (k === "Delete") { clearCell(S.cells[S.cur.y][S.cur.x]); refreshAll(); saveState(); ev.preventDefault(); }
    else if (k === "ArrowLeft") { moveSpatial(-1, 0); refreshAll(); ev.preventDefault(); }
    else if (k === "ArrowRight") { moveSpatial(1, 0); refreshAll(); ev.preventDefault(); }
    else if (k === "ArrowUp") { moveSpatial(0, -1); refreshAll(); ev.preventDefault(); }
    else if (k === "ArrowDown") { moveSpatial(0, 1); refreshAll(); ev.preventDefault(); }
    else if (k === "Tab") { stepEntry(ev.shiftKey ? -1 : 1); ev.preventDefault(); }
    else if (k === "Enter" || k === " ") {
      const c = S.cells[S.cur.y][S.cur.x];
      if (c) { const other = S.cur.dir === "across" ? "down" : "across"; if (c[other]) { S.cur.dir = other; refreshAll(); } }
      ev.preventDefault();
    }
  }

  export function focusKbd() {
    focusHidden($("kbd"));
  }
  // WHY THE HIDDEN INPUTS' VALUE IS NEVER CLEARED WHILE THEY HAVE FOCUS: iOS
  // applies autocapitalize="characters" only until a script writes to the value
  // of a focused input (WebKit bug 220430); after that the soft keyboard falls
  // back to lowercase. So the inputs keep what was typed, and each `input`
  // event is read as the change since the last one (softKeyInput). The value
  // is reset only when focus is given, where nothing is being typed yet.
  const softSeen = new WeakMap();
  export function softKeyInput(ev, onChar, onBackspace) {
    const el = ev.target, v = el.value, seen = softSeen.get(el) || "";
    softSeen.set(el, v);
    if ((ev.inputType || "").startsWith("delete")) { onBackspace(); return; }
    // Appended text is the new letters; anything else (autocorrect rewriting
    // the value) is whatever the event says was inserted.
    const added = v.length > seen.length && v.startsWith(seen) ? v.slice(seen.length) : (ev.data || v);
    Array.from(added).forEach(onChar);
  }
  // The hidden inputs are focused at the top of the band you can see, because
  // iOS scrolls the focused element clear of the keyboard as the keys come up,
  // and preventScroll does not stop that one. Anywhere the keys can cover is a
  // second scroll racing placeHintPanel's: halfway down the layout viewport is
  // under an iPad's landscape keyboard. Placed on every focus rather than once,
  // because the band's top moves whenever iOS pans the visual viewport.
  export function focusHidden(el) {
    const vv = window.visualViewport;
    el.style.top = ((vv && vv.offsetTop) || 0) + "px";
    if (document.activeElement !== el) { el.value = ""; softSeen.set(el, ""); }
    el.focus({ preventScroll: true });
  }

  // Decline to dismiss a keyboard that is already up, and never summon one.
  // Tapping anything that is not the input blurs it, and a keyboard leaving is a
  // viewport change that reflows the page under the finger that caused it — so
  // steady either way is the requirement, up and staying up or down and staying
  // down. It is the CHANGE that flashes.
  //
  // This is the rule for every tap on the page except one. Only the letter strip
  // summons a keyboard, because tapping the boxes you are about to fill in is
  // the only tap that says "I am going to type".
  // "Focused" is not the same question as "keyboard up", and on an iPad they come
  // apart: dismiss the keys with the chevron and the input stays focused with no
  // keyboard on screen. Re-focusing a focused input is a no-op on a desktop, but
  // inside a touch gesture iOS reads it as a fresh request and puts the keyboard
  // BACK — so on that one state this function would summon the very thing it exists
  // to avoid summoning. There is nothing
  // to keep when nothing is up, so keep nothing.
  //
  // Losing the focus costs no typing: the document-level keydown handler feeds
  // onKey whatever a hardware keyboard sends, focused input or not. #kbd is only
  // the intake for a SOFT keyboard, and a soft keyboard that is down is not
  // typing into anything.
  export function keepKbd() {
    if (document.activeElement !== $("kbd")) return;
    if (softKeyboardPossible() && !keyboardUp()) return;
    focusKbd();
  }

  // A real scroll should put the soft keyboard away. On a phone it eats half the
  // screen while any input is focused, and scrolling is exactly what you do to
  // read the clue, the ladder or the grid out from under it.
  //
  // Every focusable text field is covered, not just the grid's #kbd — the picker
  // search box and the sync join-code field raise the same keyboard and deserve
  // the same courtesy.
  //
  // Two things must NOT trigger this. First, placeHintPanel()'s own
  // window.scrollTo() moves the reader without their asking, and it must never
  // blur what they were typing — that would drop the very keyboard a hint tap is
  // about to need again. Sniffing touch or scroll distance cannot tell our
  // scroll apart from a genuine flick; only knowing we started one can, so every
  // call the app makes to move the page marks a guard window and this listener
  // stays quiet until it passes. Long enough to cover a smooth-scroll animation
  // in flight, short enough that a reader who then keeps scrolling for a real
  // reason is not kept waiting.
  //
  // Second, a desktop scroll wheel: there is no soft keyboard to reclaim the
  // screen there, and losing focus mid-type under a mouse would just be
  // maddening. Gated on a soft keyboard being up (softKeyboardPossible and
  // keyboardUp), not on a touch screen existing: a touchscreen laptop used with
  // its mouse has touch points but no keyboard to put away.
  //
  // Paul 10-30: "Dropping the keyboard all the time might be wrong. Sometimes I'm
  // slightly adjusting around the clue solve section." So the threshold is a
  // real scroll (about a third of a phone screen), not a nudge: a small
  // adjustment keeps the keyboard, reading down the page still drops it.
  //
  // The threshold is what keeps a 1-2px jitter — or Safari's URL bar collapsing
  // as an ordinary scroll gets going — from counting. It measures from where the
  // page was when this input's focus last drew a scroll event, not from the last
  // event alone, so a real scroll that arrives in many small ticks still crosses
  // it as soon as it has genuinely moved, while a bounce that returns to where it
  // started never does.
  const SCROLL_BLUR_GUARD_MS = 1000;
  const SCROLL_BLUR_PX = 120;
  const SCROLL_BLUR_IDS = ["kbd", "picker-search", "sync-join-code"];
  // A flag, ended by the browser's own `scrollend` where it exists (the last
  // 'scroll' event of a smooth animation can still be in flight when anything
  // else would say it is done) and by a timer where it does not, or where the
  // page was already in place and no scroll ever happens to end.
  let ownScroll = false, ownScrollTimer = null;
  let scrollBlurBaseline = null;
  function markOwnScroll() {
    ownScroll = true;
    if (ownScrollTimer) clearTimeout(ownScrollTimer);
    ownScrollTimer = setTimeout(endOwnScroll, SCROLL_BLUR_GUARD_MS);
  }
  function endOwnScroll() {
    ownScroll = false;
    if (ownScrollTimer) clearTimeout(ownScrollTimer);
    ownScrollTimer = null;
    if (typeof window !== "undefined" && window.removeEventListener) window.removeEventListener("scrollend", endOwnScroll);
  }
  // Brings `child` into view inside `box`, scrolling only that box and never the
  // page (scrollIntoView cannot be limited to one scroller in Safari, and a page
  // scroll while typing fights the keyboard and the hint-panel placement). The
  // margin it keeps comes from the box's own computed scroll-padding, so the
  // stylesheet owns the numbers.
  export function scrollWithin(box, child) {
    const cs = getComputedStyle(box);
    const padTop = parseFloat(cs.scrollPaddingTop) || 0;
    const padBottom = parseFloat(cs.scrollPaddingBottom) || 0;
    const b = box.getBoundingClientRect(), c = child.getBoundingClientRect();
    if (c.top < b.top + padTop) box.scrollTop += c.top - (b.top + padTop);
    else if (c.bottom > b.bottom - padBottom) box.scrollTop += c.bottom - (b.bottom - padBottom);
  }
  // The one way the app moves the page. `target` is an element (brought into
  // view at opts.block) or a page offset in px. Smooth by default, instant under
  // prefers-reduced-motion or opts.smooth === false.
  export function movePage(target, opts) {
    opts = opts || {};
    const still = opts.smooth === false || reduceMotion();
    const behavior = still ? "auto" : "smooth";
    markOwnScroll();
    if (typeof window !== "undefined" && "onscrollend" in window) window.addEventListener("scrollend", endOwnScroll, { once: true });
    if (typeof target === "number") window.scrollTo({ top: Math.max(0, target), behavior });
    else if (target && target.scrollIntoView) target.scrollIntoView({ block: opts.block || "nearest", behavior });
  }
  function onPageScroll() {
    // Only a keyboard that is actually on screen is worth reclaiming: a
    // touchscreen laptop's wheel scroll has none up, so it keeps its focus.
    if (!softKeyboardPossible() || !keyboardUp()) return;
    const el = document.activeElement;
    if (!el || SCROLL_BLUR_IDS.indexOf(el.id) === -1) { scrollBlurBaseline = null; return; }
    if (ownScroll) return;
    const y = window.pageYOffset || 0;
    if (scrollBlurBaseline === null) { scrollBlurBaseline = y; return; }
    // Blur only, never anything that touches value or app state: the keyboard
    // leaves, whatever was already typed stays exactly where it was.
    if (Math.abs(y - scrollBlurBaseline) >= SCROLL_BLUR_PX) { scrollBlurBaseline = null; el.blur(); }
  }
  if (document.addEventListener) document.addEventListener("scroll", onPageScroll);
