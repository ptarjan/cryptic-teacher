import { S } from "./state.js";
import { $, reduceMotion, softKeyboardPossible } from "./dom.js";
import { alphabetKeys, squareChars, squareKey } from "./text.js";
import { beacon } from "./count.js";
import { saveState } from "./progress.js";
import { advanceToGap, keyboardUp, moveInEntry, moveSpatial, moveThrough, otherWay, stepEntry } from "./select.js";
import { copyOver, layered } from "./cube.js";
import { hasOwnKeys, valueKeys, valueWith } from "./values.js";
import { checkSolvedEntries, entryCells, isEntrySolved, pulseCells } from "./check.js";
import { refreshAll } from "./open.js";

  // ---------- typing ----------
  // A letter in a word the puzzle has confirmed is locked: a keystroke on it, or a backspace from the crossing
  // entry, can only be an accident. "Clear word" and "Reset puzzle" still clear it. Every refusal pulses the
  // letter, because a silent lock reads as a broken keyboard; finished words get no standing tint.
  function confirmedCells() {
    const s = new Set();
    S.entries.forEach((e) => {
      if (isEntrySolved(e)) entryCells(e).forEach((c) => { if (c && c.letter) s.add(c); });
    });
    return s;
  }
  export function cellConfirmed(c) { return !!c && !!c.letter && (c.printed || confirmedCells().has(c)); }

  let typedOver = null;   // the square whose whole value is being typed over
  export function typeLetter(ch) {
    const c = S.cells[S.cur.y][S.cur.x];
    if (!c) return;
    if (cellConfirmed(c)) { pulseCells([c]); advanceToGap(true); refreshAll(); return; }
    const overtype = !!c.letter;
    beacon("letter");
    const adding = S.adding && overtype, value = valueWith(c.letter, ch);
    // A square that takes a whole card or number (`squaresHold`) keeps the cursor until it has it.
    if (value) typedOver = value.over || (typedOver === c && overtype) ? c : null;
    c.letter = value ? value.letter : adding ? c.letter + ch : ch; c.wrong = false; c.revealed = false;
    copyOver(c, cellConfirmed);
    S.adding = false;
    checkSolvedEntries(true);
    if (!value || value.full) advanceToGap(value ? typedOver === c : overtype && !adding);
    S.typedAt = { x: c.x, y: c.y, cur: S.cur.x + "," + S.cur.y };
    refreshAll(); saveState();
  }

  // The keys under the grid for what the open puzzle's squares take and a keyboard may lack: letters of another alphabet, printed
  // signs, or a card's ranks and suits, or the parts of a term, with a key that deletes.
  export function showKeys() {
    const row = $("alphabet-keys");
    if (!row) return;   // a page cached from before it has none
    const keys = alphabetKeys().map((c) => [c, c]).concat(valueKeys());
    row.innerHTML = keys.map(([c, says]) => `<button type="button" class="tool" data-letter="${c}"${c ? "" : ' aria-label="Delete"'}>${says}</button>`).join("");
    row.classList.toggle("hidden", !keys.length);
    row.classList.toggle("cards", hasOwnKeys());
    row.onmousedown = (ev) => ev.preventDefault();   // the keyboard stays up
    row.onclick = (ev) => {
      const key = ev.target.closest("[data-letter]");
      if (key && key.dataset.letter) typeLetter(key.dataset.letter); else if (key) backspace();
    };
  }

  // The "add letter" key, on a puzzle some of whose squares take several (`fullSquares`): the next letter typed joins
  // the one in the cursor's square. Typing has moved the cursor on, so it goes back to the square just typed in,
  // unless one was tapped since (onCellClick).
  export function addLetter() {
    S.adding = !S.adding;
    const at = S.typedAt;
    if (S.adding && at && at.cur === S.cur.x + "," + S.cur.y) { S.cur.x = at.x; S.cur.y = at.y; }
    keepKbd();
    refreshAll();
  }

  export function clearCell(c) {
    if (!c) return;
    if (cellConfirmed(c)) { pulseCells([c]); return; }
    c.letter = ""; c.wrong = false;
    copyOver(c, cellConfirmed);
  }

  // Backspace on a locked letter still moves one square back, since a cursor that stays put reads as a dead key.
  // It deletes nothing there: the letter behind the lock was not the one under the cursor.
  export function backspace() {
    const c = S.cells[S.cur.y][S.cur.x];
    if (cellConfirmed(c)) { pulseCells([c]); moveInEntry(-1); refreshAll(); return; }
    if (c && c.letter.length > 1) { c.letter = c.letter.slice(0, -1); c.wrong = false; copyOver(c, cellConfirmed); }
    else if (c && c.letter) clearCell(c);
    else { moveInEntry(-1); clearCell(S.cells[S.cur.y][S.cur.x]); }
    refreshAll(); saveState();
  }

  export function onKey(ev) {
    if ($("app").classList.contains("hidden")) return;
    // A key on the grid hands the clue back from an off-grid one to the cursor's.
    // One with squares of its own keeps it while they are typed.
    const k = ev.key, held = S.pick && S.pick.ownSquares && (squareKey(k) || k === "Backspace" || k === "Delete");
    if (!S.jigsaw && S.pick && !held) { S.pick = null; refreshAll(); }
    if (squareKey(k)) { typeLetter(squareChars(k)); ev.preventDefault(); }
    else if (k === "Backspace") { backspace(); ev.preventDefault(); }
    else if (k === "Delete") { clearCell(S.cells[S.cur.y][S.cur.x]); refreshAll(); saveState(); ev.preventDefault(); }
    else if (k === "ArrowLeft") { moveSpatial(-1, 0); refreshAll(); ev.preventDefault(); }
    else if (k === "ArrowRight") { moveSpatial(1, 0); refreshAll(); ev.preventDefault(); }
    else if (k === "ArrowUp") { moveSpatial(0, -1); refreshAll(); ev.preventDefault(); }
    else if (k === "ArrowDown") { moveSpatial(0, 1); refreshAll(); ev.preventDefault(); }
    else if (layered() && (k === "PageDown" || k === "PageUp")) { moveThrough(k === "PageDown" ? 1 : -1); refreshAll(); ev.preventDefault(); }
    else if (k === "Tab") { stepEntry(ev.shiftKey ? -1 : 1); ev.preventDefault(); }
    else if (k === "Enter" || k === " ") {
      const c = S.cells[S.cur.y][S.cur.x];
      const other = c && otherWay(c);
      if (other) { S.cur.dir = other; refreshAll(); }
      ev.preventDefault();
    }
  }

  export function focusKbd() {
    focusHidden($("kbd"));
  }
  // Never clear a hidden input's value while it has focus: iOS applies autocapitalize="characters" only until a
  // script writes to the value of a focused input (WebKit bug 220430). So the inputs keep what was typed, each
  // `input` event is read as the change since the last one, and the value is reset only when focus is given.
  const softSeen = new WeakMap();
  export function softKeyInput(ev, onChar, onBackspace) {
    const el = ev.target, v = el.value, seen = softSeen.get(el) || "";
    softSeen.set(el, v);
    if ((ev.inputType || "").startsWith("delete")) { onBackspace(); return; }
    // Appended text is the new letters; anything else (autocorrect rewriting the value) is whatever the event says
    // was inserted.
    const added = v.length > seen.length && v.startsWith(seen) ? v.slice(seen.length) : (ev.data || v);
    Array.from(added).forEach(onChar);
  }
  // Focused at the top of the visible band, because iOS scrolls the focused element clear of the keyboard and
  // preventScroll does not stop that. Anywhere the keys can cover would start a second scroll racing
  // placeHintPanel's. Placed on every focus, because the band's top moves whenever iOS pans the visual viewport.
  export function focusHidden(el) {
    const vv = window.visualViewport;
    el.style.top = ((vv && vv.offsetTop) || 0) + "px";
    if (document.activeElement !== el) { el.value = ""; softSeen.set(el, ""); }
    el.focus({ preventScroll: true });
  }

  // Keep a keyboard that is already up through a tap, and never summon one: either change reflows the page under
  // the finger. Focused does not mean the keyboard is up: on an iPad the chevron dismisses the keys and leaves the
  // input focused, and focusing it again inside a touch gesture brings them back. So when no keys are up, do
  // nothing. That costs no typing: the document's keydown handler feeds onKey from a hardware keyboard whatever
  // has focus.
  export function keepKbd() {
    if (document.activeElement !== $("kbd")) return;
    if (softKeyboardPossible() && !keyboardUp()) return;
    focusKbd();
  }

  // A real scroll puts the soft keyboard away, since it covers half a phone's screen. This applies to the fields
  // in SCROLL_BLUR_IDS. Two scrolls must not do it:
  // - Our own (movePage), which would drop the keyboard a hint tap is about to need. Touch or distance cannot tell
  //   it from a flick, so movePage raises the ownScroll flag.
  // - A scroll with no soft keyboard up, such as a mouse wheel on a touchscreen laptop, where losing focus gains
  //   nothing.
  //
  // SCROLL_BLUR_PX lets the reader adjust the page a little around the clue, and ignores jitter and Safari's URL
  // bar collapsing. It is measured from a baseline, not from the last event, so a scroll made of many small ticks
  // still counts and a bounce back does not.
  const SCROLL_BLUR_GUARD_MS = 1000;
  const SCROLL_BLUR_PX = 120;
  const SCROLL_BLUR_IDS = ["kbd", "picker-search", "sync-join-code"];
  // Ended by the browser's `scrollend` where it exists, since the last scroll event of a smooth animation can
  // arrive late. The timer covers browsers without it, and a page already in place where no scroll ever ends.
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
  // Brings `child` into view inside `box`, scrolling only that box and never the page: Safari cannot limit
  // scrollIntoView to one scroller, and a page scroll fights the keyboard and the hint-panel placement. The margin
  // comes from the box's CSS scroll-padding.
  export function scrollWithin(box, child) {
    const cs = getComputedStyle(box);
    const padTop = parseFloat(cs.scrollPaddingTop) || 0;
    const padBottom = parseFloat(cs.scrollPaddingBottom) || 0;
    const b = box.getBoundingClientRect(), c = child.getBoundingClientRect();
    if (c.top < b.top + padTop) box.scrollTop += c.top - (b.top + padTop);
    else if (c.bottom > b.bottom - padBottom) box.scrollTop += c.bottom - (b.bottom - padBottom);
  }
  // The one way the app moves the page. `target` is an element (brought into view at opts.block) or a page offset
  // in px. Smooth by default, instant under prefers-reduced-motion or opts.smooth === false.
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
    if (!softKeyboardPossible() || !keyboardUp()) return;
    const el = document.activeElement;
    if (!el || SCROLL_BLUR_IDS.indexOf(el.id) === -1) { scrollBlurBaseline = null; return; }
    if (ownScroll) return;
    const y = window.pageYOffset || 0;
    if (scrollBlurBaseline === null) { scrollBlurBaseline = y; return; }
    if (Math.abs(y - scrollBlurBaseline) >= SCROLL_BLUR_PX) { scrollBlurBaseline = null; el.blur(); }
  }
  if (document.addEventListener) document.addEventListener("scroll", onPageScroll);
