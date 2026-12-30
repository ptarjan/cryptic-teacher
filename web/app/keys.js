// What the page types and taps with, wired once at boot: the keyboard, the anagram ring's own input, the letter
// strip and the hint panel.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { hasSymbols, letterOf, squareChars, squareKey } from "./text.js";
import { annOf, entryKey } from "./entry.js";
import { pieceOut } from "./pieces.js";
import { nuxTyped } from "./newcomer.js";
import { clueIsPinned, currentEntry, scrollToHintPanel, standOn } from "./select.js";
import { backspace, focusKbd, keepKbd, onKey, softKeyInput, typeLetter } from "./typing.js";
import { groupSolved } from "./check.js";
import { rulesOpen, rungAvailable, tabKeyOf, tabPick } from "./steps.js";
import { ladderFor } from "./ladder.js";
import { addRingLetter, ring, ringBackspace } from "./wheel.js";
import { focusHint, guessAsk } from "./ask.js";
import { renderHintPanel } from "./panel.js";
import { refreshAll } from "./open.js";

  export function bindKeys() {
    bindTyping();
    bindRingKeys();
    bindFocus();
    bindRungTaps();
    bindStrip();
  }

  function bindTyping() {
    document.addEventListener("keydown", (ev) => {
      if (ev.target && (ev.target.tagName === "INPUT" && ev.target.id !== "kbd" || ev.target.tagName === "TEXTAREA")) return;
      // A select owns every key while it has focus. Where the page draws the open list (appearance: base-select),
      // focus sits on an <option>, hence closest().
      if (ev.target && ev.target.closest && ev.target.closest("select")) return;
      // A symbol may need Alt (a Mac's Option-3 is #) or AltGr (Ctrl+Alt: €).
      if (ev.metaKey || ((ev.ctrlKey || ev.altKey) && !(hasSymbols() && ev.altKey && squareKey(ev.key)))) return;
      nuxTyped(ev);
      // Tab, Enter and Space belong to a focused control. onKey takes all three for the grid, so forwarding them
      // would stop Tab moving on and Enter pressing the button.
      const el = document.activeElement;
      const onControl = el && el.id !== "kbd" &&
        (el.tagName === "BUTTON" || el.tagName === "A" || el.tagName === "SELECT");
      if (onControl && (ev.key === "Tab" || ev.key === "Enter" || ev.key === " ")) return;
      onKey(ev);
    });
    // Mobile soft keyboards often only fire `input`.
    $("kbd").addEventListener("input", (ev) => {
      // The value is deliberately kept (see softKeyInput in typing.js).
      softKeyInput(ev, (c) => { const v = squareChars(c); if (v) typeLetter(v[v.length - 1]); }, backspace);
    });
  }

  function bindRingKeys() {
    // Wired here and not in renderHintPanel(): #ana-kbd is a static element (index.html) that survives every ring
    // redraw.
    $("ana-kbd").addEventListener("keydown", (ev) => {
      const k = ev.key;
      if (k.length === 1 && letterOf(k).length === 1) { addRingLetter(letterOf(k)); ev.preventDefault(); }
      else if (k === "Backspace") { ringBackspace(); ev.preventDefault(); }
      // Tab, Escape and the arrows keep what they do in any input.
    });
    // As for #kbd: some on-screen keyboards report every key as "Unidentified".
    $("ana-kbd").addEventListener("input", (ev) => {
      softKeyInput(ev, (c) => { const v = letterOf(c); if (v) addRingLetter(v[v.length - 1]); }, ringBackspace);
    });
    // Redraw, or the focus outline that wheelHTML() drew off activeElement would stay.
    $("ana-kbd").addEventListener("blur", () => { if (ring) renderHintPanel(); });
  }

  // Which taps raise the keyboard, and which only keep it.
  function bindFocus() {
    // Tapping the letter strip says "I am going to type", so it summons the keyboard. On mousedown, because iOS
    // opens the keyboard only for a focus() inside the gesture, and the strip re-renders itself: by the click, the
    // box that was tapped may be gone.
    //
    // The keyboard can cover the clue above the strip, so arm the placement, but only on the tap that raises the
    // keyboard. The strip is also how you steer, and re-placing on every steer would move the clue.
    $("hint-pattern").addEventListener("mousedown", () => {
      const up = document.activeElement === $("kbd");
      focusKbd();
      // On a phone the clue row is pinned, not part of the panel's travel.
      if (!up) scrollToHintPanel(clueIsPinned() ? "hint-pattern" : "hint-clue", "hint-panel", "hint-pattern");
    });

    // Every other tap here keeps a keyboard that is up and never raises one (keepKbd). Bound to the containers,
    // because refreshAll() rebuilds what is inside them. mousedown runs before the default focus transfer, so
    // activeElement still says whether the input had focus when the finger landed.
    ["grid", "clues-across", "clues-down", "clues-both", "clues-unclued", "clues-offgrid", "hint-track", "hint-escape", "hint-body", "hint-clue"].forEach((id) =>
      $(id).addEventListener("mousedown", keepKbd));

    // On the lists, not the rows: the stray second click lands on a different row from the first
    // (clueTapIsAnAccident in clues.js).
    ["clues-across", "clues-down", "clues-both", "clues-unclued", "clues-offgrid"].forEach((id) =>
      $(id).addEventListener("touchstart", () => { S.clueTouchAt = Date.now(); },
                             { passive: true }));
  }

  function bindRungTaps() {
    // A rule chip on a rung opens or closes that rung's general rule.
    $("hint-body").addEventListener("click", (ev) => {
      const data = (ev.target && ev.target.dataset) || {};
      const rung = data.rule;
      const e = currentEntry();
      // A blank chip in the Pieces formula only makes that piece the current one, and asks its question if it has
      // one. A tap here never spends a hint.
      if (data.piece !== undefined && e) {
        const i = Number(data.piece);
        const ann = annOf(e);
        if (!ann || !Number.isInteger(i) || pieceOut(e, i) || groupSolved(e)) return;
        if (!rungAvailable(e, ladderFor(e), "blocks")) return;
        const key = entryKey(e);
        // As a tap on the step track does (setButtons): a note in front would hide the question this asks.
        tabPick.delete(tabKeyOf(e));
        S.helpOn = { key, rung: "blocks", step: i };
        S.guessing = guessAsk(e, "blocks", i)
          ? { key, rung: "blocks", step: i, picked: [] } : null;
        if (S.guessing) focusHint("guess");
        refreshAll();
        return;
      }
      if (!rung || !e) return;
      const k = entryKey(e) + "|" + rung;
      if (!rulesOpen.delete(k)) rulesOpen.add(k);
      renderHintPanel();
    });
  }

  function bindStrip() {
    // Tapping a box of the strip puts the cursor on that square of the current entry.
    $("hint-pattern").addEventListener("click", (ev) => {
      const box = ev.target && ev.target.dataset ? ev.target : null;
      const idx = box ? Number(box.dataset.i) : NaN;
      const e = currentEntry();
      if (!e || e.offGrid || !Number.isInteger(idx)) return;
      standOn(e, Math.max(0, Math.min(e.length - 1, idx)));
      // Focus first: refreshAll() rebuilds this strip and removes the node the click is still travelling through.
      focusKbd(); refreshAll();
    });
  }
