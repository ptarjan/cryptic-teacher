// Reset puzzle: every letter, hint and second of this attempt goes.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { stateKey, store } from "./store.js";
import { hintSave, loadHints } from "./hints.js";
import { gridPrint } from "./entry.js";
import { paper, paperable, setOnPaper } from "./paper.js";
import { syncPushSoon } from "./sync.js";
import { applyPrinted, forEachCell } from "./model.js";
import { forgetWheels } from "./wheel.js";
import { refreshAll } from "./open.js";

  export function bindReset() {
    $("reset-puzzle").onclick = () => {
      if (!confirm("Clear every letter and every hint you have used on this puzzle? This can’t be undone.")) return;
      // Deleting the save is not enough with a second device: an empty slot reads as "never played", so the next
      // sync pull would hand the grid back. clearedAt records the reset, and sync/merge.js drops everything older.
      const now = Date.now();
      // Cancel a save still waiting: written after the reset, it would start the new clock.
      clearTimeout(S.saveTimer);
      S.saveTimer = null;
      loadHints(null);
      store.set(stateKey(), Object.assign({ grid: gridPrint(S.P), letters: {}, letterAt: {} }, hintSave(),
                                          { timing: {}, clearedAt: now, updated: now }));
      forEachCell((c) => { c.letter = ""; c.wrong = false; c.revealed = false; });
      S.entries.forEach((e) => { if (e.offGrid) { e.typed = ""; e.revealed = false; } });
      S.figureLetters = {};
      applyPrinted();
      S.timing = {};
      // The wheel is dealt once per clue per attempt, so a fresh attempt deals again.
      forgetWheels();
      if (paper.on && paperable()) setOnPaper(S.P.id, true);
      refreshAll();
      syncPushSoon();
    };
  }
