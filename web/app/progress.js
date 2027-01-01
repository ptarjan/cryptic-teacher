// The open puzzle's progress: written, read back, and what every save adds up to.
import { S } from "./state.js";
import { stateKey, store } from "./store.js";
import { hintSave, loadHints } from "./hints.js";
import { IDLE_MS, timingStarted } from "./clock.js";
import { entryId, fitsGrid, gridPrint, savedSquare } from "./entry.js";
import { syncPushSoon } from "./sync.js";
import { applyPrinted, forEachCell } from "./model.js";
import { gridDone } from "./check.js";
import { figureKeys } from "./figures.js";

  // store.set clears the cache for this tab's writes; another tab of the site writes the same localStorage, and
  // only the storage event says so. key is null when a tab cleared the whole store.
  if (window.addEventListener) window.addEventListener("storage", (ev) => {
    if (!ev || !ev.key || String(ev.key).indexOf("ct:") === 0) S.savedCache = null;
  });
  export function savedProgress() {
    if (S.savedCache) return S.savedCache;
    const found = {};
    try {
      for (const k of store.keys()) {
        if (k.indexOf("ct:") !== 0) continue;
        // ct:last, ct:sync and the like share the prefix but have no letters, so this needs no list of reserved
        // names.
        const prog = store.get(k, null);
        if (prog && prog.letters && Object.keys(prog.letters).length) found[k.slice(3)] = prog;
      }
    } catch (e) { /* no enumeration: treat it as nothing started */ }
    S.savedCache = found;
    return S.savedCache;
  }

  // ---------- state ----------
  // A jigsaw (tools/puzzle_tags.is_jigsaw) withholds where each answer goes, so
  // the clue chosen off the list is held apart from the cursor: `S.pick` is the
  // clue the hint panel teaches, `S.cur` the square being typed into, and nothing
  // on screen ties one to the other until a reveal writes the answer in.
  export const isJigsaw = (m) => ((m && m.tags) || []).some((t) => t === "jigsaw" || t === "numbered-jigsaw");
  // The clue the LINK asked for. Read at load, because opening a puzzle rewrites the address bar before it picks a
  // clue. Spent once (S.linkedClueSpent), because it belongs to the puzzle it arrived with.
  export const linkedClue = (new URLSearchParams(location.search).get("c") || "").toUpperCase();
  // ---------- persistence ----------
  // Saves are debounced, so the store can lack the last thing the solver did. Anything that reads localStorage as
  // the truth (the sync envelope, the merge that lands on top of it, the stats) calls flushState first.
  export function saveState() {
    clearTimeout(S.saveTimer);
    S.saveTimer = setTimeout(writeState, 150);
  }
  export function flushState() {
    if (S.saveTimer === null) return;
    clearTimeout(S.saveTimer);
    writeState();
  }
  // savedSquare (entry.js) reads it back.
  // A square holding "!" (`punctuationSquares`) is written out too, its mark being the one that says revealed.
  const savedAs = (c) => (c.letter.length > 1 || c.letter === "!" ? { l: c.letter, r: !!c.revealed } : c.letter + (c.revealed ? "!" : ""));
  export function writeState() {
    S.saveTimer = null;
    const now = Date.now();
    const prev = store.get(stateKey(), null) || {};
    const was = prev.letters || {};
    const letters = {};
    forEachCell((c) => { if (c.letter && !c.printed) letters[c.x + "," + c.y] = savedAs(c); });
    // An off-grid clue's letters are held under its entry id, the whole answer in one value.
    const offIds = S.entries.filter((e) => e.offGrid).map(entryId);
    S.entries.forEach((e) => { if (e.offGrid && e.typed) letters[entryId(e)] = e.typed + (e.revealed ? "!" : ""); });
    const figureIds = figureKeys();
    figureIds.forEach((k) => { if (S.figureLetters[k]) letters[k] = S.figureLetters[k]; });
    // When each square last changed, re-stamped only where something moved. A stamp with no letter is how a
    // deletion gets to the other device: without it the merge cannot tell a cleared square from one never filled,
    // and would put the letter back.
    const letterAt = Object.assign({}, prev.letterAt);
    forEachCell((c) => {
      const k = c.x + "," + c.y;
      if (JSON.stringify(letters[k]) !== JSON.stringify(was[k])) letterAt[k] = now;
    });
    offIds.concat(figureIds).forEach((k) => { if (letters[k] !== was[k]) letterAt[k] = now; });
    // `updated` lets two devices be merged (sync/merge.js). It is written even with sync off, so turning sync on
    // later does not treat this work as undated. Every change a solver makes is saved, so the gaps between saves
    // add up to the time spent.
    S.timing = Object.assign({}, prev.timing);
    const gap = now - (S.timing.lastAt || now);
    if (!S.timing.startedAt) S.timing.startedAt = now;
    if (gap > 0 && gap <= IDLE_MS) S.timing.activeMs = (S.timing.activeMs || 0) + gap;
    S.timing.lastAt = now;
    if (!S.timing.solvedAt && S.entries.length && gridDone()) {
      S.timing.solvedAt = now;
      S.timing.solvedMs = S.timing.activeMs || 0;
    }
    store.set(stateKey(), Object.assign({ grid: gridPrint(S.P), letters, letterAt }, hintSave(),
                                        { timing: S.timing, clearedAt: prev.clearedAt || 0, updated: now }));
    syncPushSoon();
  }
  export function pauseTiming() {
    // Nothing typed yet and nothing pending: opening a puzzle and switching away must not start its clock.
    if (S.saveTimer === null && !timingStarted()) return;
    clearTimeout(S.saveTimer);
    writeState();
  }
  export function restoreState() {
    let s = store.get(stateKey(), null);
    // A save typed into another grid is reset, not just skipped: the reset's
    // clearedAt is what stops a sync merge handing its letters back.
    if (!fitsGrid(s, S.P)) {
      const now = Date.now();
      s = { grid: gridPrint(S.P), letters: {}, letterAt: {}, timing: {}, clearedAt: now, updated: now };
      store.set(stateKey(), s);
    }
    loadHints(s);
    S.timing = (s && s.timing) || {};
    // Wipe the grid first: a merge can decide a letter was deleted on another device. A stale letter left on
    // screen would be re-stamped as new by the next save, undoing the deletion on both devices.
    forEachCell((c) => { c.letter = ""; c.revealed = false; c.wrong = false; });
    if (s && s.letters) {
      forEachCell((c) => {
        const v = s.letters[c.x + "," + c.y];
        if (v) { const { l, r } = savedSquare(v); c.letter = l; c.revealed = !!r; }
      });
    }
    S.figureLetters = {};
    figureKeys().forEach((k) => { S.figureLetters[k] = (s && s.letters && s.letters[k]) || ""; });
    S.entries.forEach((e) => {
      if (!e.offGrid) return;
      const v = (s && s.letters && s.letters[entryId(e)]) || "";
      e.typed = v.replace("!", ""); e.revealed = v.endsWith("!");
    });
    applyPrinted();
  }
