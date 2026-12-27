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
  // The clue's letters go round a ring, which has no start or end, so the eye cannot keep re-reading the fodder as
  // printed. No dictionary stands behind it: a box that hands back the word would answer the clue, which is the
  // last step's job.
  // One wheel, behind the free Letters tab on the step track (lettersTab says when a clue has it). It starts
  // empty: the clue's words add or remove their letters and typing adds letters. A tap selects a letter, a second
  // tap or Backspace crosses it off, and a letter already in the grid sits fixed.
  // The tab comes to the front once per clue by itself, and only when the WHOLE answer is an anagram: on a right
  // Anagram pick in Clue type, else when every piece is out on the Pieces step (dealWheel).
  export let ring = null;     // { key, letters, order, struck, sel, words, forbidden, dealt }: the current clue's wheel
  // Every clue's wheel, by entryKey, so coming back to a clue finds its letters as they were left. In memory only.
  const rings = {};
  // Clues whose wheel has already come to the front by itself (dealWheel), so it does so only once. In memory
  // only.
  export const wheelDealt = new Set();
  // A fresh attempt, or another puzzle: every clue's letters start over.
  export function forgetWheels() {
    wheelDealt.clear(); S.wheelOn = null;
    Object.keys(rings).forEach((k) => delete rings[k]); ring = null;
  }

  // Deal an order that spells none of the `forbidden` words.
  // `from` and `spots` are for a re-shuffle: only the ring POSITIONS in `spots` trade places, and the rest of
  // `from` is carried through untouched. Omit both to deal the whole ring.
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

  // Whether the hidden #ana-kbd input has focus. Read off document.activeElement, not tracked in a variable:
  // #ana-kbd lives outside the hint panel, so it keeps its focus while the disc is rebuilt.
  function ringKbdFocused() {
    return !!(document.activeElement && document.activeElement.id === "ana-kbd");
  }

  // The clue's main anagram: the one whose `gives` is the whole answer, else the one with the longest fodder.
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

  // The answer's words. The ring reads clockwise from the top as position 1 of the answer onwards, so a pinned
  // letter only says something if you can see where each word ends (see wordCuts).
  const ringWords = (ann) =>
    String((ann || {}).answer || "").toUpperCase().split(/[^A-Z]+/).filter(Boolean);

  // A letter already in the grid has a POSITION, so it pins its tile to the matching spot (the top tile is letter
  // 1 of the answer, then clockwise), and every deal works round the pins. Returns { position: letter index }.
  // Only when the letters on the ring are exactly the answer's: an anagram of one piece has no letter i of the
  // answer to be pinned to, and neither has a set the solver is still building.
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

  // The draw order with each pinned letter at its own position and the rest in the order they already had, so
  // placing a letter slides one tile aside instead of re-dealing the ring.
  function applyRingPins(order, pins) {
    const pinned = {};
    Object.keys(pins).forEach((p) => { pinned[pins[p]] = true; });
    const rest = order.filter((idx) => !pinned[idx]);
    return order.map((_, pos) => (pins[pos] === undefined ? rest.shift() : pins[pos]));
  }

  // The fodder that makes the wheel worth opening by itself, or "". Nothing for an anagram of only part of the
  // answer, nor for three letters, whose six arrangements can be seen at once.
  function wheelFodder(ann) {
    if (!ann || !(ann.type || []).includes("anagram") || partAnagram(ann)) return "";
    const fodder = ringFodder(ann);
    return fodder.length < 4 ? "" : fodder;
  }

  // Opens the wheel on this clue, once, EMPTY: the solver supplies the fodder. Only where wheelFodder has some;
  // returns whether it opened. `dealt` marks a wheel opened this way (see strikeRingTile).
  export function dealWheel(e, ann) {
    const key = entryKey(e);
    wheelDealt.add(key);
    if (!wheelFodder(ann)) return false;
    ring = rings[key] || (rings[key] = { key, letters: [], forbidden: [], order: [], struck: {} });
    ring.dealt = true;
    S.wheelOn = key;
    return true;
  }

  // Whether the letters on the wheel are the right fodder. Free to confirm: it lets the ledger open the anagram's
  // piece without a hint (ringProves in ledger.js).
  export function fodderRight(e) {
    const ann = annOf(e), r = rings[entryKey(e)], a = ringAnagram(ann);
    if (!r || !a || !r.letters.length) return false;
    const want = wpLetters(a.fodder).split("").sort().join("");
    return !!want && r.letters.slice().sort().join("") === want;
  }

  // Whether this clue has the Letters tab: unsolved, its type in the anagram family (the same family the Clue type
  // step grades by), and that known because the Clue type or Pieces step is open.
  export function lettersTab(e, ann) {
    if (!ann || isEntrySolved(e)) return false;
    const anagram = familyOf(["anagram"]).name;
    if (!familiesOf(ann.type).some((f) => f.name === anagram)) return false;
    return isShown(e, "type") || isShown(e, "blocks");
  }

  // The wheel for this clue, empty if it has never been opened here. `forbidden` is empty too: nothing is dealt,
  // so there is no fodder or answer to steer a shuffle away from.
  export function wheelHTML(e, ann) {
    const key = entryKey(e);
    if (!ring || ring.key !== key) {
      ring = rings[key] || (rings[key] = { key, letters: [], forbidden: [], order: [], struck: {} });
    }
    const drawn = ringDraw(ann, key);
    return fodderRight(e) ? drawn + `<p class="ana-ok muted">Those are the right letters.</p>` : drawn;
  }

  // Add or remove a whole clue word: while the wheel is open the clue's words are its picker (pickableClueHTML).
  // `wi` is the word's token index in the clue. Removing drops that word's tiles and renumbers the rest, since
  // struck marks and the draw order are by position.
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
    // Recomputed on EVERY render, not kept: the letters in the grid change while the ring is open.
    ring.pins = ringPins(ring.letters, key);
    ring.order = applyRingPins(ring.order, ring.pins);
    // A deal is checked against the forbidden words BEFORE the pins move its tiles, so a clean deal can still pin
    // into one. Check again what is actually drawn, and re-deal only the positions still in play, as Shuffle does.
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

  // The lengths of the runs the ring is cut into: one per word of the answer, but only while the words account for
  // exactly the letters in hand. Otherwise a cut would put a word boundary where there is none.
  function wordCuts(ann) {
    const n = ring.letters.length;
    const lens = ringWords(ann).map((w) => w.length);
    const cuts = (lens.length > 1 && lens.reduce((a, b) => a + b, 0) === n) ? lens : [n];
    return cuts;
  }

  // One tile, shared by the ring and the line. Only its place differs.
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

  // The ring grows with its letters so the tiles never overlap. What has to clear is the straight line between two
  // neighbouring tiles, so the radius is solved from the chord (2R*sin(PI/n)), not the arc, which would leave them
  // too close. Capped so a long fodder cannot push the disc wider than a phone.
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

  // A ring says the letters have no order, and a pinned letter is a piece of order. So with any pin the tiles
  // stand in a LINE in answer order, each pinned letter in its own slot and the free ones between. Words are split
  // by a gap, and one that would make the line wider than MAXW starts a new row.
  function lineHTML(cuts, focus) {
    const rows = lineRows(cuts);
    const width = (r) => r.reduce((a, [, , len]) => a + len, 0) + r.length - 1;
    const widest = Math.max(...rows.map(width));
    // A word too long for the panel closes its tiles up: wrapping mid-word would show a break the answer does not
    // have.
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

  // ONE ring, with a gap where each word of the answer ends: two rings would have to be counted to tell which word
  // is which.
  // A gap costs one tile's worth of arc, so the circle is sized for the letters plus the gaps. There is a gap
  // after EVERY word, the last one included, or the last word would run straight into the first. One word gets
  // none.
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
    settleRing(key);
    const cuts = wordCuts(ann);
    // The class is derived on every render, not toggled by a focus listener: the disc is rebuilt on every
    // keystroke, and a class set on the old one would go with it.
    const focus = ringKbdFocused() ? " ana-focus" : "";
    const disc = Object.keys(ring.pins).length ? lineHTML(cuts, focus) : circleHTML(cuts, focus);
    return `<div class="anagram-ring">
      <div class="ana-discs">${disc}</div>
      <button type="button" id="ana-shuffle" class="ghost small">Shuffle</button>
    </div>`;
  }

  // ---------- animating the ring ----------
  //
  // FLIP: measure every tile before the redraw, then play the distance each one moved backwards as a transform, so
  // it slides from its old spot. A tile with no old rect is new and pops in. A deleted one gets a fading ghost
  // (ghostRingTile).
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

  // The removed tile is already gone from the DOM after the redraw, so a ghost at its last position fades in its
  // place.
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
  // A tap on a live tile SELECTS it (ring.sel) and tapping another moves the selection, so a finger on the wrong
  // letter costs nothing. The second tap on the same tile, or Backspace while it is selected, crosses it off. A
  // crossed-off tile comes back on a single tap.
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
    // Crossing off the last tile of a wheel that opened by itself finishes it, and the next free question takes
    // the clue's words back.
    if (ring.dealt && ring.letters.length && ring.letters.every((_, j) => ring.struck[j])) {
      const cur = currentEntry();
      if (cur && advanceLadder(cur)) S.wheelOn = null;
    }
  }
  // Backspace in the ring: crosses off the selected tile if there is one, else removes the last letter.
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
  // A letter key appends a tile and Backspace deletes the last one added. `ring.order` (the shuffled order the
  // tiles are drawn in) is kept in step with `ring.letters`, so an edit does not move struck-off marks to other
  // tiles.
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
