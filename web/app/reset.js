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
      // Deleting the save is not enough once there is a second device: an empty
      // slot reads as "never played this", so the other machine would hand the
      // whole grid back on the next pull. The reset is recorded as a moment
      // instead, and merge.js drops everything either side knew before it.
      const now = Date.now();
      // The clock goes with it. "Clear the grid and all hint history" means a
      // fresh attempt, and an attempt that starts on a grid you have already
      // solved once is not a time anything should be averaging. A save still
      // waiting goes too: written after this, it would start the new clock.
      clearTimeout(S.saveTimer);
      S.saveTimer = null;
      loadHints(null);
      store.set(stateKey(), Object.assign({ grid: gridPrint(S.P), letters: {}, letterAt: {} }, hintSave(),
                                          { timing: {}, clearedAt: now, updated: now }));
      forEachCell((c) => { c.letter = ""; c.wrong = false; c.revealed = false; });
      S.entries.forEach((e) => { if (e.offGrid) { e.typed = ""; e.revealed = false; } });
      applyPrinted();
      S.timing = {};
      // The wheel is dealt once per clue per attempt: a fresh attempt starts
      // every clue's letters over and deals them again.
      forgetWheels();
      if (paper.on && paperable()) setOnPaper(S.P.id, true);
      refreshAll();
      syncPushSoon();
    };
  }
