import { S } from "./state.js";
import { $, afterMotion, reduceMotion } from "./dom.js";
import { partAnagram } from "./blocks.js";
import { annOf, entryKey } from "./entry.js";
import { wpLetters } from "./walkthrough.js";
import { currentEntry } from "./select.js";
import { entryCells, isEntrySolved } from "./check.js";
import { familiesOf, familyOf, isShown } from "./steps.js";
import { advanceLadder } from "./guess.js";
import { renderHintPanel } from "./panel.js";

  // ---------- doing the anagram ----------
  //
  // Spotting that a clue IS an anagram is the easy half. Rearranging eleven
  // letters in your head is the half people actually fail at, and they fail for
  // a reason the page was causing: the fodder is printed as a word, so the eye
  // keeps re-reading it in the one order that is certainly wrong.
  //
  // The letters go round a ring instead, which is what setters have always told
  // solvers to do on paper — no start, no end, nothing to re-read. Shuffle deals
  // them again, and a tile can be struck out as it is placed. There is no
  // dictionary behind it and there will not be one: a box that hands back the
  // word answers the clue, and answering the clue is what the last rung is for.
  //
  // One wheel, behind the Letters tab on the step track. The tab appears once
  // the clue is known to be an anagram, whole or in part: its type includes
  // the anagram family and the Clue type step is open (picked right, or told),
  // or the Pieces step is. Opening it is free and is never a hint. It works one
  // way wherever it came from: the clue's words add or remove their letters,
  // typing adds letters, a tap selects a letter and a second tap or Backspace
  // crosses it off, and a letter already in the grid sits fixed. The wheel is
  // dealt the fodder once per clue, and only when the WHOLE answer is an
  // anagram (Paul 10-30: never for a part): a right Anagram pick in Clue type
  // brings the tab to the front with the fodder dealt, and if that never
  // happened, every piece out on the Pieces step does.
  export let ring = null;     // { key, letters, order, struck, sel, words, forbidden, dealt }: the current clue's wheel
  // Every clue's wheel, by entryKey, so going to another clue and back finds the
  // letters as they were left (selected, crossed off, shuffled). In memory only.
  const rings = {};
  // Clues whose wheel has already been dealt (by the Clue type pick or the
  // Pieces step), so a tab picked over it stays in front. In memory only: the
  // save format does not change.
  export const wheelDealt = new Set();
  // A fresh attempt, or another puzzle: every clue's letters start over.
  export function forgetWheels() {
    wheelDealt.clear(); S.wheelOn = null;
    Object.keys(rings).forEach((k) => delete rings[k]); ring = null;
  }

  // Deal an order that is neither the fodder as written nor the answer as
  // spelled. Landing on either would make a shuffle look broken, and landing on
  // the answer would hand over the solve by luck a rung early.
  //
  // `from` and `spots` are how a re-shuffle keeps the settled letters where they
  // are: only the ring POSITIONS in `spots` trade places, everything else is
  // carried through untouched. Omit both and it deals the whole ring, which is
  // the opening deal.
  export function dealRing(letters, forbidden, from, spots) {
    const bad = forbidden.map((w) => (w || "").toUpperCase().replace(/[^A-Z]/g, ""));
    const base = from || letters.map((_, i) => i);
    const free = spots || base.map((_, pos) => pos);
    let order = base;
    for (let attempt = 0; attempt < 20; attempt++) {
      order = base.slice();
      for (let i = free.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        const a = free[i], b = free[j];
        [order[a], order[b]] = [order[b], order[a]];
      }
      if (bad.indexOf(order.map((i) => letters[i]).join("")) < 0) return order;
    }
    return order;  // repeated letters can make every deal a forbidden one
  }

  // True once the hidden #ana-kbd input has real DOM focus — read straight off
  // document.activeElement rather than tracked in a variable, because #ana-kbd
  // lives outside the hint panel (see its wiring below) and so survives every
  // redraw the ring itself goes through; activeElement is therefore always the
  // live answer, even the instant after a keystroke has just rebuilt the disc.
  function ringKbdFocused() {
    return !!(document.activeElement && document.activeElement.id === "ana-kbd");
  }

  // The anagram the ring deals: the one whose gives is the whole answer, else
  // the longest one. A part-anagram is still the step a solver gets stuck
  // rearranging (CHOMPED is CHO(MP)ED, and the work is turning COD HE into
  // CHOED), so a clue typed anagram gets a ring whichever piece the shuffle
  // makes. ringPins compares letter sets, so only a whole-answer fodder pins.
  export function ringAnagram(ann) {
    const want = wpLetters((ann || {}).answer);
    const all = (((ann || {}).assembly) || {}).anagrams || [];
    return all.find((a) => want && wpLetters(a.gives) === want) ||
      all.reduce((best, a) => (!best || wpLetters(a.fodder).length >
        wpLetters(best.fodder).length ? a : best), null);
  }

  function ringFodder(ann) {
    const a = ringAnagram(ann);
    return wpLetters(a && a.fodder);
  }

  // The answer's words, one ring each. A ring reads clockwise from the top as
  // position 1 of the answer onwards, and that only says anything if you can see
  // where a word of it ends: "KNIGHTS ERRANT" drawn as one circle of thirteen
  // pins the K somewhere and tells you nothing further. Cut
  // into a seven and a six, the same pin says which word the letter is in and
  // where. A one-word answer has exactly one ring.
  const ringWords = (ann) =>
    String((ann || {}).answer || "").toUpperCase().split(/[^A-Z]+/).filter(Boolean);

  // A letter already in the grid is not part of the anagram any more: it has a
  // POSITION, and the ring is the one place that position can be shown. So it
  // pins its tile to the matching spot — the tile at the top is letter 1 of the
  // answer, and each step clockwise is the next letter — and every deal works
  // round the pins.
  //
  // Only when the fodder is the whole answer: an anagram of one piece of a
  // charade has no letter i of the answer to be pinned to, and comparing the
  // two letter sets is the cheapest way to tell those apart. It also switches
  // the pins off the moment the solver types into the ring, which is right —
  // an edited set of letters is no longer the one the grid is spelling.
  function ringPins(letters, key) {
    const pins = {};
    const e = currentEntry();
    // An altered entry's letter i is not its answer's letter i.
    if (!e || !e.solution || S.jigsaw || e.alteration) return pins;
    if (key !== entryKey(e)) return pins;
    const sol = String(e.solution).toUpperCase().replace(/[^A-Z]/g, "");
    if (sol.split("").sort().join("") !== letters.slice().sort().join("")) return pins;
    const taken = {};
    entryCells(e).forEach((c, i) => {
      if (!c || !c.letter || c.wrong) return;
      for (let j = 0; j < letters.length; j++) {
        if (taken[j] || letters[j] !== c.letter) continue;
        taken[j] = true;
        pins[i] = j;
        return;
      }
    });
    return pins;
  }

  // Rebuild the draw order with each pinned letter at its own position and
  // everything else falling into what is left, in the order it was already in.
  // Placing a letter therefore slides one tile aside instead of re-dealing the
  // ring under the solver.
  function applyRingPins(order, pins) {
    const pinned = {};
    Object.keys(pins).forEach((p) => { pinned[pins[p]] = true; });
    const rest = order.filter((idx) => !pinned[idx]);
    return order.map((_, pos) => (pins[pos] === undefined ? rest.shift() : pins[pos]));
  }

  // The fodder the Pieces step deals into the wheel, or "" when it deals
  // nothing. Paul 10-30: "An anagram for part of a clue shouldn't show the
  // wheel the building blocks. Only when it is all." So a part-anagram
  // (CHO(MP)ED) deals nothing, and three letters have six arrangements you can
  // see at once, so a wheel would be furniture rather than help.
  function wheelFodder(ann) {
    if (!ann || !(ann.type || []).includes("anagram") || partAnagram(ann)) return "";
    const fodder = ringFodder(ann);
    return fodder.length < 4 ? "" : fodder;
  }

  // Opens the wheel on this clue, once, EMPTY: the solver supplies the fodder
  // (typing, or the clue's words) and nothing is dealt for them. It opens only
  // where a wheel is help (wheelFodder: a whole-answer anagram of four letters
  // or more). `dealt` marks it as the Pieces step's workbench.
  export function dealWheel(e, ann) {
    const key = entryKey(e);
    wheelDealt.add(key);
    if (!wheelFodder(ann)) return false;
    ring = rings[key] || (rings[key] = { key, letters: [], forbidden: [], order: [], struck: {} });
    ring.dealt = true;
    S.wheelOn = key;
    return true;
  }

  // Rule 6: the letters the solver has put on the wheel are the right fodder.
  // Free to confirm: it is derived from the wheel, charges nothing, and is what
  // lets the ledger open the anagram's piece (ringProves) without a hint.
  export function fodderRight(e) {
    const ann = annOf(e), r = rings[entryKey(e)], a = ringAnagram(ann);
    if (!r || !a || !r.letters.length) return false;
    const want = wpLetters(a.fodder).split("").sort().join("");
    return !!want && r.letters.slice().sort().join("") === want;
  }

  // Whether this clue has the Letters tab (see the top of this file): unsolved,
  // its type in the anagram family, and that known from the Clue type or
  // Pieces step being open. The family is the type's own structure, the same
  // one the Clue type step grades by.
  export function lettersTab(e, ann) {
    if (!ann || isEntrySolved(e)) return false;
    const anagram = familyOf(["anagram"]).name;
    if (!familiesOf(ann.type).some((f) => f.name === anagram)) return false;
    return isShown(e, "type") || isShown(e, "blocks");
  }

  // The wheel for this clue, empty if it has never been opened here. Nothing
  // is dealt into an empty one because nothing is known, so `forbidden` is
  // empty: there is no fodder or answer to steer a shuffle away from.
  export function wheelHTML(e, ann) {
    const key = entryKey(e);
    if (!ring || ring.key !== key) {
      ring = rings[key] || (rings[key] = { key, letters: [], forbidden: [], order: [], struck: {} });
    }
    const drawn = ringDraw(ann, key);
    return fodderRight(e) ? drawn + `<p class="ana-ok muted">Those are the right letters.</p>` : drawn;
  }

  // The clue's own words, already on screen in #hint-clue, are the wheel's
  // picker (pickableClueHTML draws them as buttons while it is open): tap one
  // to add its letters to the ring, tap it again to take them out. A word in
  // the ring is drawn selected, keyed by its token index in the clue.

  // Add or remove a whole clue word. Removing drops that word's tiles and
  // renumbers the rest, since struck marks and the draw order are by position.
  export function toggleRingWord(wi, word) {
    if (!ring) return;
    const prevRects = ringTileRects();
    ring.words = ring.words || {};
    if (ring.words[wi]) {
      const gone = new Set(ring.words[wi]);
      const remap = {};
      const letters = [];
      ring.letters.forEach((ch, idx) => { if (!gone.has(idx)) { remap[idx] = letters.length; letters.push(ch); } });
      ring.letters = letters;
      ring.order = ring.order.filter((idx) => !gone.has(idx)).map((idx) => remap[idx]);
      const struck = {};
      Object.keys(ring.struck).forEach((k) => { if (remap[k] !== undefined && ring.struck[k]) struck[remap[k]] = true; });
      ring.struck = struck;
      ring.sel = null;
      Object.keys(ring.words).forEach((k) => {
        ring.words[k] = k === String(wi) ? null : ring.words[k].map((idx) => remap[idx]);
      });
      delete ring.words[wi];
    } else {
      ring.words[wi] = word.split("").map((ch) => {
        const idx = ring.letters.length;
        ring.letters.push(ch);
        ring.order.push(idx);
        return idx;
      });
    }
    renderHintPanel();
    playRingFlip(prevRects);
  }

  // The order the tiles are drawn in, settled round the letters the grid already holds.
  function settleRing(key) {
    // The pins are recomputed on EVERY render rather than kept on `ring`,
    // because the thing they are read off — the letters in the grid — changes
    // under the ring while it is open. Typing a crossing letter has to move its
    // tile to where it belongs without being told.
    ring.pins = ringPins(ring.letters, key);
    ring.order = applyRingPins(ring.order, ring.pins);
    // The deal is checked against the forbidden words BEFORE the pins move its
    // tiles, so a clean deal can still pin into one: with the M of MERIT already
    // in the grid, the other four letters fall in deal order behind it, and one
    // deal in 24 lands on MERIT itself. The check is therefore made again on what
    // is actually drawn, and a forbidden word re-deals only the positions still
    // in play, the way the shuffle button does.
    const spelled = ring.order.map((i) => ring.letters[i]).join("");
    const bad = ring.forbidden.map((w) => (w || "").toUpperCase().replace(/[^A-Z]/g, ""));
    if (bad.indexOf(spelled) >= 0) {
      const free = [];
      ring.order.forEach((idx, pos) => {
        if (!ring.struck[idx] && ring.pins[pos] === undefined) free.push(pos);
      });
      ring.order = dealRing(ring.letters, ring.forbidden, ring.order, free);
    }
  }

  // One ring per word of the answer, in order, as long as the words account
  // for exactly the letters in hand: typing into the ring makes a set that is
  // no longer the answer's, and a cut that does not add up would put a word
  // boundary at a letter that is not one.
  function wordCuts(ann) {
    const n = ring.letters.length;
    const lens = ringWords(ann).map((w) => w.length);
    const cuts = (lens.length > 1 && lens.reduce((a, b) => a + b, 0) === n) ? lens : [n];
    return cuts;
  }

  // A tile is the same button whichever shape it sits in; only where it goes
  // differs, so the ring and the line share it.
  function tileHTML(idx, w, x, y, extra) {
    const fixed = Object.values(ring.pins).includes(idx);
    const chosen = String(ring.sel) === String(idx) && !ring.struck[idx];
    return `<button type="button" class="ana-tile${
        ring.struck[idx] ? " struck" : ""}${chosen ? " sel" : ""}${fixed ? " fixed" : ""}"
          data-ana="${idx}" data-word="${w}" aria-pressed="${ring.struck[idx] ? "true" : "false"}"
          title="${fixed ? "Already in the crossword grid — fixed in its place"
            : ring.struck[idx] ? "Crossed off — tap to put it back"
            : chosen ? "Selected — tap again or press Backspace to cross it off"
            : "Tap to select, then tap again to cross off"}"
          style="left:calc(50% + ${x}px);
                 top:calc(50% + ${y}px)${extra || ""}">${ring.letters[idx]}</button>`;
  }

  // The ring grows with the fodder so the tiles never overlap; the disc is
  // sized off the same radius so the box is never taller than its contents.
  // What has to clear is the straight line between two neighbouring tiles,
  // not the arc through them: spacing the centres by arc length (n * pitch /
  // 2PI) leaves a chord of 2R*sin(PI/n), which is shorter than the tile at
  // every length and gets worse the more letters there are. Solving the chord
  // for the pitch instead is the right sum. Capped so a
  // very long fodder cannot push the disc wider than a phone.
  const PITCH = 42;

  const MAXW = 314;  // the widest the ring itself is ever drawn

  // The words of a line, as rows: [[word index, start, len], ...] each.
  function lineRows(cuts) {
    const rows = [];
    let start = 0, row = [], used = 0;
    cuts.forEach((len, w) => {
      const need = used ? used + 1 + len : len;   // +1: the gap before this word
      if (row.length && need * PITCH > MAXW) { rows.push(row); row = []; used = 0; }
      row.push([w, start, len]);
      used = used ? used + 1 + len : len;
      start += len;
    });
    rows.push(row);
    return rows;
  }

  // Once a letter is pinned the circle is the wrong shape. A ring says the
  // letters have no order, and a pinned letter is exactly a piece of order:
  // it is letter 4 of the answer, not "somewhere round there". Counting
  // clockwise from the top to find slot 4 is work the solver should not be
  // doing, so with any pin the tiles stand in a LINE in answer order, the
  // way the light itself runs, each pinned letter in its own slot and the
  // free ones filling the slots between. Words are split by a gap, and a word
  // that would push the line wider than the ring ever gets starts a new row.
  // No pins, no order: the ring stays.
  function lineHTML(cuts, focus) {
    const rows = lineRows(cuts);
    const width = (r) => r.reduce((a, [, , len]) => a + len, 0) + r.length - 1;
    const widest = Math.max(...rows.map(width));
    // A single word longer than the panel is wide closes the tiles up rather
    // than wrapping mid-word, which would put a break where the answer has none.
    const pitch = Math.min(PITCH, Math.floor(MAXW / widest));
    const narrow = pitch < PITCH ? `;min-width:0;width:${pitch - 3}px;padding-left:0;padding-right:0` : "";
    const ROW = 46;
    const tiles = rows.map((r, ri) => {
      const y = Math.round((ri - (rows.length - 1) / 2) * ROW);
      let slot = 0;
      const left = -((width(r) - 1) / 2) * pitch;
      return r.map(([w, s0, len]) => {
        const out = ring.order.slice(s0, s0 + len).map((idx, k) =>
          tileHTML(idx, w, Math.round(left + (slot + k) * pitch), y, narrow)).join("");
        slot += len + 1;
        return out;
      }).join("");
    }).join("");
    return `<div class="ana-disc ana-line${focus}" style="width:${
      widest * pitch + 44}px;height:${rows.length * ROW + 26}px">${tiles}</div>`;
  }

  // ONE ring, with a gap in it where each word of the answer ends. Two rings
  // side by side would be two objects to compare — which is the four and which
  // the five would have to be counted rather than seen. A break in a single
  // circle is the same fact told once: the
  // letters are still one jumble, which is what an anagram is, and the shape
  // of the answer is drawn through them rather than beside them.
  //
  // A break costs one tile's worth of arc, so the circle is sized for the
  // letters plus the gaps and the pitch between neighbours holds either side
  // of one. There is a break after EVERY word, the last one included: a
  // circle has no end, so a gap only between words leaves the last word
  // running straight into the first and the reader counting to find where
  // one stops. One word gets no breaks at all — an unbroken ring is the
  // whole point of it.
  function circleHTML(cuts, focus) {
    let from = 0;
    const slots = ring.letters.length + (cuts.length > 1 ? cuts.length : 0);
    const radius = Math.max(56, Math.min(140,
      Math.ceil(PITCH / (2 * Math.sin(Math.PI / Math.max(3, slots))))));
    const d = radius * 2 + 34;
    const tiles = cuts.map((len, w) => {
      const slice = ring.order.slice(from, from + len);
      const before = from + w;   // letters already placed, plus one arc per break
      from += len;
      return slice.map((idx, pos) => {
        const a = ((before + pos) / slots) * 2 * Math.PI - Math.PI / 2;
        return tileHTML(idx, w, Math.round(Math.cos(a) * radius), Math.round(Math.sin(a) * radius));
      }).join("");
    }).join("");
    return `<div class="ana-disc${focus}" style="width:${
      d}px;height:${d}px">${tiles}</div>`;
  }

  function ringDraw(ann, key) {
    // Letters and order are read off `ring` from here on, not off the fresh
    // fodder split above: typing into the ring (addRingLetter/removeLastRingLetter)
    // edits `ring.letters` directly, and a re-render must draw what is there now,
    // not re-deal the clue's original fodder out from under an edit in progress.
    settleRing(key);
    const cuts = wordCuts(ann);
    // ana-focus is a plain function of activeElement at render time, not of a
    // focus/blur listener toggling a class: the disc is thrown away and rebuilt
    // on every keystroke (a new tile has to be drawn), so anything the DOM
    // itself would have set on the old disc is gone with it. Deriving the class
    // fresh on every render is what makes the ring survive its own redraws.
    const focus = ringKbdFocused() ? " ana-focus" : "";
    const disc = Object.keys(ring.pins).length ? lineHTML(cuts, focus) : circleHTML(cuts, focus);
    return `<div class="anagram-ring">
      <div class="ana-discs">${disc}</div>
      <button type="button" id="ana-shuffle" class="ghost small">Shuffle</button>
    </div>`;
  }

  // ---------- animating the ring ----------
  //
  // A plain redraw blinks the letters into a new order and the eye has nothing
  // to follow, which is the one thing a physical set of tiles gives you for
  // free. FLIP fixes that without a library — measure every
  // tile's rect before the redraw, let the redraw happen, then for each tile
  // that still exists work out how far it moved and play that distance
  // backwards as a transform, so the tile appears to still be at its old spot
  // and animates from there back to zero. A tile with no old rect is new (typed
  // in) and gets a pop-in instead; a tile that has no new rect was deleted
  // (Backspace) and gets a fading ghost planted at its last known position,
  // since the real element is already gone by the time this runs.
  export function ringTileRects() {
    const rects = {};
    const panel = $("hint-panel");
    panel.querySelectorAll("button.ana-tile").forEach((b) => {
      rects[b.getAttribute("data-ana")] = b.getBoundingClientRect();
    });
    return rects;
  }

  export function playRingFlip(prevRects) {
    if (reduceMotion()) return;
    const panel = $("hint-panel");
    panel.querySelectorAll("button.ana-tile").forEach((b) => {
      const prev = prevRects[b.getAttribute("data-ana")];
      if (prev) {
        const now = b.getBoundingClientRect();
        const dx = prev.left - now.left, dy = prev.top - now.top;
        if (Math.abs(dx) < .5 && Math.abs(dy) < .5) return;
        b.style.transition = "none";
        b.style.transform = `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px))`;
        b.getBoundingClientRect();  // force layout so the jump above is not itself animated
        requestAnimationFrame(() => {
          b.style.transition = "transform var(--mo-in) var(--mo-ease)";
          b.style.transform = "translate(-50%, -50%)";
        });
      } else {
        // Freshly typed: pop in rather than sliding from nowhere.
        b.style.transition = "none";
        b.style.opacity = "0";
        b.style.transform = "translate(-50%, -50%) scale(.3)";
        b.getBoundingClientRect();
        requestAnimationFrame(() => {
          b.style.transition = "transform var(--mo-in) var(--mo-ease), opacity var(--mo-in) var(--mo-ease)";
          b.style.opacity = "1";
          b.style.transform = "translate(-50%, -50%) scale(1)";
        });
      }
    });
  }

  // Backspace removes a tile that is already gone from the DOM by the time
  // playRingFlip runs, so there is nothing left to animate out — a ghost stands
  // in for it, planted at its last real position and faded there.
  function ghostRingTile(rect, text) {
    if (reduceMotion() || !rect || !document.body) return;
    const ghost = document.createElement("div");
    ghost.className = "ana-tile ana-ghost";
    ghost.textContent = text;
    ghost.style.position = "fixed";
    ghost.style.left = rect.left + "px";
    ghost.style.top = rect.top + "px";
    ghost.style.width = rect.width + "px";
    ghost.style.height = rect.height + "px";
    ghost.style.margin = "0";
    ghost.style.transform = "none";
    ghost.style.opacity = "1";
    ghost.style.pointerEvents = "none";
    document.body.appendChild(ghost);
    requestAnimationFrame(() => {
      ghost.style.transition = "transform var(--mo-in) var(--mo-ease), opacity var(--mo-in) var(--mo-ease)";
      ghost.style.transform = "translateY(-8px) scale(.5)";
      ghost.style.opacity = "0";
    });
    // Gone when its own fade ends, whatever --mo-in is.
    afterMotion(ghost, () => ghost.remove());
  }

  // ---------- tapping a tile ----------
  //
  // Paul 11-08: "the wheel for removing letters", the way Minute Cryptic's
  // does it. A tap on a live tile SELECTS it (ring.sel), and tapping another
  // moves the selection: one tap is a look, never a commitment, so a finger
  // that lands on the wrong letter costs nothing. The second tap on the same
  // tile, or Backspace while it is selected, crosses it off. A crossed-off tile
  // still comes back on a single tap, because putting a letter back loses
  // nothing. Every tile crossed off is the wheel finished: on to the next rung.
  export function tapRingTile(i) {
    if (!ring) return;
    const k = String(i);
    if (ring.struck[k]) { delete ring.struck[k]; ring.sel = null; return; }
    if (String(ring.sel) !== k) { ring.sel = k; return; }
    strikeRingTile(k);
  }
  function strikeRingTile(k) {
    ring.struck[k] = true;
    ring.sel = null;
    // The dealt wheel is the Pieces step's workbench: crossing off its last
    // tile finishes it, and the next free question takes the clue's words back.
    if (ring.dealt && ring.letters.length && ring.letters.every((_, j) => ring.struck[j])) {
      const cur = currentEntry();
      if (cur && advanceLadder(cur)) S.wheelOn = null;
    }
  }
  // Backspace in the ring: the selected tile is crossed off if there is one,
  // otherwise the last typed letter goes, as it always has.
  export function ringBackspace() {
    if (ring && ring.sel != null && ring.letters[ring.sel] !== undefined && !ring.struck[ring.sel]) {
      strikeRingTile(String(ring.sel));
      renderHintPanel();
      return;
    }
    removeLastRingLetter();
  }

  // ---------- typing into the ring ----------
  //
  // Tapping selects and crosses off (tapRingTile); typing edits the set itself. A letter key
  // appends a tile, Backspace deletes the most recently added one — plain
  // array push/pop on `ring.letters`, with `ring.order` (the shuffled draw
  // order the tiles are actually drawn in) kept in step so a mid-shuffle edit
  // does not scramble indices out from under struck-off tiles that survive it.
  export function addRingLetter(ch) {
    if (!ring) return;
    const prevRects = ringTileRects();
    const idx = ring.letters.length;
    ring.letters.push(ch);
    ring.order.push(idx);
    renderHintPanel();
    playRingFlip(prevRects);
  }

  function removeLastRingLetter() {
    if (!ring || !ring.letters.length) return;
    const prevRects = ringTileRects();
    const idx = ring.letters.length - 1;
    const removedRect = prevRects[String(idx)];
    const removedText = ring.letters[idx];
    ring.letters.pop();
    const pos = ring.order.indexOf(idx);
    if (pos >= 0) ring.order.splice(pos, 1);
    delete ring.struck[idx];
    if (String(ring.sel) === String(idx)) ring.sel = null;
    renderHintPanel();
    playRingFlip(prevRects);
    ghostRingTile(removedRect, removedText);
  }
