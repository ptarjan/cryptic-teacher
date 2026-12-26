// The open puzzle's progress: written, read back, and what every save adds up to.
import { S } from "./state.js";
import { stateKey, store } from "./store.js";
import { hintSave, loadHints } from "./hints.js";
import { IDLE_MS, timingStarted } from "./clock.js";
import { entryId, fitsGrid, gridPrint } from "./entry.js";
import { syncPushSoon } from "./sync.js";
import { applyPrinted, forEachCell } from "./model.js";
import { isEntrySolved } from "./check.js";

  // The other writer, and the one store.set cannot see: another tab of this
  // site, where the same solver is typing into the same localStorage. A browser
  // announces exactly that, so listen for it — without this, a picker opened in
  // this tab would go on reporting the progress as it stood when THIS tab last
  // wrote, which is the whole failure mode a cache of what was read has.
  //
  // key is null when a tab cleared the store, which is every key at once.
  if (window.addEventListener) window.addEventListener("storage", (ev) => {
    if (!ev || !ev.key || String(ev.key).indexOf("ct:") === 0) S.savedCache = null;
  });
  export function savedProgress() {
    if (S.savedCache) return S.savedCache;
    const found = {};
    try {
      for (const k of store.keys()) {
        if (k.indexOf("ct:") !== 0) continue;
        // ct:last, ct:sync and ct:votes live under the same prefix and have no
        // letters, so "has letters saved" is the whole test — no list of
        // reserved names to keep in step with.
        const prog = store.get(k, null);
        if (prog && prog.letters && Object.keys(prog.letters).length) found[k.slice(3)] = prog;
      }
    } catch (e) { /* no enumeration: treat it as nothing started */ }
    S.savedCache = found;
    return S.savedCache;
  }

  // ---------- state ----------
  // What more than one file writes is in S (state.js).
  // A jigsaw (tools/puzzle_tags.is_jigsaw) withholds where each answer goes, so
  // the clue chosen off the list is held apart from the cursor: `S.pick` is the
  // clue the hint panel teaches, `S.cur` the square being typed into, and nothing
  // on screen ties one to the other until a reveal writes the answer in.
  export const isJigsaw = (m) => ((m && m.tags) || []).some((t) => t === "jigsaw" || t === "numbered-jigsaw");
  // The clue the LINK asked for, read once and spent once.
  //
  // Read at load because opening a puzzle rewrites the address bar before it
  // picks a clue, so by the time the grid is built the ?c= that brought the
  // reader here is already gone. Spent once because it belongs to the puzzle it
  // arrived with: carrying it forward would drop you on 3 down of every puzzle
  // you opened afterwards.
  export const linkedClue = (new URLSearchParams(location.search).get("c") || "").toUpperCase();
  // ---------- persistence ----------
  // The 150ms debounce is a write-rate limit, and nothing is allowed to read the
  // store back through it. A save still sitting in its timer is a save the store
  // cannot tell you about, and what is missing is precisely the last thing the
  // solver did — so every path that reads localStorage as if it were the truth
  // (the sync envelope, and the merge that lands on top of it) flushes first.
  export function saveState() {
    clearTimeout(S.saveTimer);
    S.saveTimer = setTimeout(writeState, 150);
  }
  export function flushState() {
    if (S.saveTimer === null) return;
    clearTimeout(S.saveTimer);
    writeState();
  }
  export function writeState() {
    S.saveTimer = null;
    const now = Date.now();
    const prev = store.get(stateKey(), null) || {};
    const was = prev.letters || {};
    const letters = {};
    forEachCell((c) => { if (c.letter && !c.printed) letters[c.x + "," + c.y] = c.letter + (c.revealed ? "!" : ""); });
    // An off-grid clue's letters are held under its entry id, the whole answer in one value.
    const offIds = S.entries.filter((e) => e.offGrid).map(entryId);
    S.entries.forEach((e) => { if (e.offGrid && e.typed) letters[entryId(e)] = e.typed + (e.revealed ? "!" : ""); });
    // When each square last changed, carried forward from the previous save
    // and re-stamped only where something actually moved. Rubbing a letter
    // out leaves no letter behind, so without this the merge cannot tell a
    // square you cleared from one you never filled in, and would put the
    // letter straight back. A stamp with no letter is
    // how a deletion gets to the other device.
    const letterAt = Object.assign({}, prev.letterAt);
    forEachCell((c) => {
      const k = c.x + "," + c.y;
      if (letters[k] !== was[k]) letterAt[k] = now;
    });
    offIds.forEach((k) => { if (letters[k] !== was[k]) letterAt[k] = now; });
    // `updated` is what lets two machines be merged without asking which one
    // to believe (see sync/merge.js). It is written even with sync switched
    // off, so turning it on later does not treat today's work as undated.
    // saveState runs on every change a solver makes — a letter, a hint, a
    // reveal — so the gaps between consecutive saves are the sitting.
    S.timing = Object.assign({}, prev.timing);
    const gap = now - (S.timing.lastAt || now);
    if (!S.timing.startedAt) S.timing.startedAt = now;
    if (gap > 0 && gap <= IDLE_MS) S.timing.activeMs = (S.timing.activeMs || 0) + gap;
    S.timing.lastAt = now;
    if (!S.timing.solvedAt && S.entries.length && S.entries.every(isEntrySolved)) {
      S.timing.solvedAt = now;
      S.timing.solvedMs = S.timing.activeMs || 0;
    }
    store.set(stateKey(), Object.assign({ grid: gridPrint(S.P), letters, letterAt }, hintSave(),
                                        { timing: S.timing, clearedAt: prev.clearedAt || 0, updated: now }));
    syncPushSoon();
  }
  export function pauseTiming() {
    // Nothing typed yet and nothing pending: opening a puzzle and switching
    // away must not start its clock, or every puzzle glanced at is in progress.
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
    // The save is the whole truth about the grid, so wipe it first. A merge can
    // decide a letter was deleted on another device; if that square is only ever
    // written and never cleared, the stale letter survives on screen, the next
    // save re-stamps it as new, and the deletion is undone on both devices.
    forEachCell((c) => { c.letter = ""; c.revealed = false; c.wrong = false; });
    if (s && s.letters) {
      forEachCell((c) => {
        const v = s.letters[c.x + "," + c.y];
        if (v) { c.letter = v[0]; c.revealed = v.length > 1; }
      });
    }
    S.entries.forEach((e) => {
      if (!e.offGrid) return;
      const v = (s && s.letters && s.letters[entryId(e)]) || "";
      e.typed = v.replace("!", ""); e.revealed = v.endsWith("!");
    });
    applyPrinted();
  }
