// What the page types and taps with, wired once at boot: the keyboard, the anagram ring's own input, the letter
// strip and the hint panel.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { hasSymbols, letterOf, squareChars, squareKey } from "./text.js";
import { annOf, entryKey } from "./entry.js";
import { pieceOut } from "./pieces.js";
import { nuxTyped } from "./newcomer.js";
import { cellAt, clueIsPinned, currentEntry, scrollToHintPanel } from "./select.js";
import { backspace, focusKbd, keepKbd, onKey, softKeyInput, typeLetter } from "./typing.js";
import { groupSolved } from "./check.js";
import { rulesOpen, rungAvailable } from "./steps.js";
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
      // A select owns every key while it has focus, open or closed. Where the
      // page draws the open list (appearance: base-select), focus sits on an
      // <option>, so arrows and Enter would otherwise steer the grid instead.
      if (ev.target && ev.target.closest && ev.target.closest("select")) return;
      // A symbol may need Alt (a Mac's Option-3 is #) or AltGr (Ctrl+Alt: €).
      if (ev.metaKey || ((ev.ctrlKey || ev.altKey) && !(hasSymbols() && ev.altKey && squareKey(ev.key)))) return;
      nuxTyped(ev);
      // Tab, Enter and Space belong to whatever control has focus. onKey swallows
      // all three on behalf of the grid, so forwarding them from a focused button
      // makes the page keyboard-dead: Tab never moves on and Enter flips the
      // grid's direction instead of pressing the button under the cursor.
      const el = document.activeElement;
      const onControl = el && el.id !== "kbd" &&
        (el.tagName === "BUTTON" || el.tagName === "A" || el.tagName === "SELECT");
      if (onControl && (ev.key === "Tab" || ev.key === "Enter" || ev.key === " ")) return;
      onKey(ev);
    });
    // mobile soft keyboards often only fire `input`
    $("kbd").addEventListener("input", (ev) => {
      // Value is deliberately kept (see softKeyInput in typing.js).
      softKeyInput(ev, (c) => { const v = squareChars(c); if (v) typeLetter(v[v.length - 1]); }, backspace);
    });
  }

  function bindRingKeys() {
    // The anagram ring's own hidden input, wired once here rather than inside
    // renderHintPanel(): #ana-kbd is a static element (see index.html) that
    // survives every ring redraw, so it only ever needs one set of listeners,
    // the same way #kbd's are wired once for the life of the page.
    $("ana-kbd").addEventListener("keydown", (ev) => {
      const k = ev.key;
      if (/^[a-zA-Z]$/.test(k)) { addRingLetter(k.toUpperCase()); ev.preventDefault(); }
      else if (k === "Backspace") { ringBackspace(); ev.preventDefault(); }
      // Anything else (Tab, Escape, arrows...) is left alone — this is a real
      // input and those keys already do the right thing on one.
    });
    // Same mobile fallback as #kbd: some on-screen keyboards report every key
    // as "Unidentified" and only the resulting `input` event is trustworthy.
    $("ana-kbd").addEventListener("input", (ev) => {
      softKeyInput(ev, (c) => { const v = letterOf(c); if (v) addRingLetter(v[v.length - 1]); }, ringBackspace);
    });
    // Losing focus has to redraw too, or the outline wheelHTML() drew off
    // activeElement would sit there until some unrelated render happened to
    // clear it.
    $("ana-kbd").addEventListener("blur", () => { if (ring) renderHintPanel(); });
  }

  // Which taps raise the keyboard, and which only keep it.
  function bindFocus() {
    // THE ONE PLACE THAT SUMMONS A KEYBOARD: the letter strip, the row of boxes
    // for the answer. Tapping the squares you are about to fill in is the only
    // tap on the page that says "I am going to type" — everything else on the
    // way to an answer is reading and choosing.
    //
    // On mousedown, because iOS only opens the keyboard for a focus() inside the
    // gesture and this strip re-renders itself on the way through: by the time a
    // click handler's focus() ran, the box that was tapped would have been thrown
    // away with the rest of the strip's innerHTML, leaving a moved cursor and no
    // keyboard.
    //
    // Summoning a keyboard is a viewport change like any other, and what it
    // covers is the clue sitting directly above the strip that was tapped.
    // placeHintPanel already corrects for a keyboard that arrives
    // a beat late — its watch window exists for exactly that — so this tap only
    // needs to arm it, the way picking a square does.
    //
    // Only on the tap that RAISES the keyboard. The strip is also how you steer,
    // and re-placing the panel under every steer would move the clue on each box
    // you touched. Nothing is newly covered by a keyboard
    // that was already up, so there is nothing to correct for.
    $("hint-pattern").addEventListener("mousedown", () => {
      const up = document.activeElement === $("kbd");
      focusKbd();
      // On a phone the clue row is pinned, not part of the panel's travel.
      if (!up) scrollToHintPanel(clueIsPinned() ? "hint-pattern" : "hint-clue", "hint-panel", "hint-pattern");
    });

    // Everything else keeps a keyboard and never raises one. Picking a square is
    // how you pick a CLUE, and the ladder answers a new clue with a
    // question you answer by tapping, so tapping the grid is not a decision to
    // type. The hint buttons, the clue lists and the grid share this rule, so
    // the strip is the only exception and the strip is where typing starts.
    //
    // Bound to the containers, not the buttons, because refreshAll() throws the
    // buttons away and rebuilds them on every render. The mousedown listener
    // runs before the default focus transfer, so activeElement still says
    // whether the keyboard was up when the finger landed.
    ["grid", "clues-across", "clues-down", "clues-unclued", "clues-offgrid", "hint-track", "hint-next", "hint-escape", "hint-body", "hint-clue"].forEach((id) =>
      $(id).addEventListener("mousedown", keepKbd));

    // Bound here for the same reason, and to the list rather than to a row: the
    // rows are rebuilt with every puzzle, and the second click of the double-tap
    // accident lands on a different row from the first — see clueTapIsAnAccident.
    ["clues-across", "clues-down", "clues-unclued", "clues-offgrid"].forEach((id) =>
      $(id).addEventListener("touchstart", () => { S.clueTouchAt = Date.now(); },
                             { passive: true }));
  }

  function bindRungTaps() {
    // A rule chip on a rung opens or closes that rung's general rule.
    $("hint-body").addEventListener("click", (ev) => {
      const data = (ev.target && ev.target.dataset) || {};
      const rung = data.rule;
      const e = currentEntry();
      // A blank chip in the Pieces formula only makes that piece the current
      // one: its question (point at the words that give it) goes up if it has
      // one, and "Show me" then acts on it alone. A tap never spends.
      if (data.piece !== undefined && e) {
        const i = Number(data.piece);
        const ann = annOf(e);
        if (!ann || !Number.isInteger(i) || pieceOut(e, i) || groupSolved(e)) return;
        if (!rungAvailable(e, ladderFor(e), "blocks")) return;
        const key = entryKey(e);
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
    // The letter strip is also how you steer: tap a box to put the cursor on
    // that square of the current entry.
    $("hint-pattern").addEventListener("click", (ev) => {
      const box = ev.target && ev.target.dataset ? ev.target : null;
      const idx = box ? Number(box.dataset.i) : NaN;
      const e = currentEntry();
      if (!e || e.offGrid || !Number.isInteger(idx)) return;
      const c = cellAt(e, Math.max(0, Math.min(e.length - 1, idx)));
      S.cur.x = c.x; S.cur.y = c.y;
      // Focus first: refreshAll() rebuilds this strip and removes the node the
      // click is still travelling through.
      focusKbd(); refreshAll();
    });
  }
