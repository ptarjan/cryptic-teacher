// The progress file: download everything this browser has saved, restore it later.
//
//     node tests/test_progress_file.js
//
// Runs app-view.js's "progress file" block and its applyEnvelope as written, in
// a vm, against a fake store, the real sync/merge.js and a fake download.
// Checked: a download restores into an empty browser exactly (round trip, with
// the sync code); restoring merges, so a newer square, a reset and a rung
// already up here are never overwritten by an older file; a browser that has a
// code keeps it; and a wrong or damaged file is refused in plain words with
// nothing stored.
"use strict";
const path = require("path");
const vm = require("vm");

const ROOT = path.resolve(__dirname, "..");
const APP = require("../tools/app_src").read(ROOT);
const CTMerge = require("../sync/merge.js");
const fails = [];
const assert = (ok, msg) => { if (!ok) fails.push(msg); };

const a0 = APP.indexOf("// ---- progress file ----");
const a1 = APP.indexOf("// ---- end progress file ----");
const b0 = APP.indexOf("function applyEnvelope(");
const b1 = APP.indexOf("function syncFetch(");
if (a0 < 0 || a1 < a0 || b0 < 0 || b1 < b0) {
  console.error("FAIL: app-view.js has lost its progress file block or applyEnvelope");
  process.exit(1);
}
const SRC = APP.slice(b0, b1) + "\n" + APP.slice(a0, a1);

function browser(initial) {
  const data = Object.assign({}, initial);
  const store = {
    get: (k, d) => (k in data ? JSON.parse(JSON.stringify(data[k])) : d),
    set: (k, v) => { data[k] = JSON.parse(JSON.stringify(v)); },
    del: (k) => { delete data[k]; },
    keys: () => Object.keys(data),
  };
  const notes = [];
  const downloads = [];
  const ctx = {
    CTMerge, JSON, Object, Array, Math, Number, Date, String, isFinite, Promise,
    store, notes, downloads,
    S: { P: null }, syncFails: 0, pulls: 0,
    CODE_ALPHABET: "23456789ABCDEFGHJKMNPQRSTVWXYZ",
    // The app's own list, so a setting it forgets fails here.
    SYNC_RESERVED: JSON.parse(JSON.stringify(vm.runInNewContext("(" + APP.match(/const SYNC_RESERVED = (\{[^}]*\})/)[1] + ")"))),
    flushState: () => {}, canonicalId: (x) => x, restoreState: () => {}, refreshAll: () => {},
    renderSyncPanel: () => {},
    syncNote: (m) => notes.push(m),
    syncPull: () => { ctx.pulls++; return Promise.resolve(); },
    localEnvelope: () => {
      const puzzles = {};
      for (const k of store.keys()) {
        if (k.indexOf("ct:") !== 0 || ctx.SYNC_RESERVED[k.slice(3)]) continue;
        puzzles[k.slice(3)] = store.get(k, null);
      }
      return { v: 1, puzzles };
    },
    URL: { createObjectURL: (blob) => { downloads.push(blob); return "blob:x"; }, revokeObjectURL: () => {} },
    Blob: function (parts, opts) { this.text = parts.join(""); this.type = opts.type; },
    setTimeout: () => 0,
    document: {
      body: { appendChild: () => {} },
      createElement: () => ({ click() { downloads.push({ name: this.download }); }, remove() {} }),
    },
  };
  vm.createContext(ctx);
  vm.runInContext(SRC + "\nthis.api = { downloadProgress, restoreProgress, parseProgressFile, progressFileName };", ctx);
  return { ctx, data, notes, downloads, api: ctx.api };
}

const solved = (letter, at, extra) => Object.assign({
  grid: "g1", letters: { "0,0": letter }, letterAt: { "0,0": at }, updated: at,
  hintsShown: { "1a": ["def"] }, timing: { startedAt: at, lastAt: at, activeMs: 1000 }, clearedAt: 0,
}, extra || {});

function fileOf(b) {
  b.api.downloadProgress();
  const blob = b.downloads.find((d) => d.text !== undefined);
  return blob ? blob.text : null;
}

// --- round trip ---
{
  const src = browser({
    "ct:times-1": solved("A", 1000), "ct:guardian-2": solved("B", 2000),
    "ct:sync": "ABCD2345", "ct:last": "times-1", "ct:notify": ["times"],
    "ct:offline-batch": ["times-1.js"], "ct:offline-at": 5,
  });
  const text = fileOf(src);
  assert(text !== null, "download produced a file");
  assert(/^cryptic-teacher-progress-\d{4}-\d\d-\d\d\.json$/.test(src.downloads.find((d) => d.name).name),
    "the file is named with the date");
  const f = JSON.parse(text);
  assert(f.sync === "ABCD2345", "the sync code is in the file");
  assert(!("ct:notify" in f.progress.puzzles) && !f.progress.puzzles.notify, "settings are not progress");

  const fresh = browser({});
  fresh.api.restoreProgress(text);
  assert(JSON.stringify(fresh.data["ct:times-1"]) === JSON.stringify(CTMerge.mergePuzzle(src.data["ct:times-1"], null)),
    "round trip: a puzzle comes back as the merge would hold it");
  assert(fresh.data["ct:guardian-2"].letters["0,0"] === "B", "round trip: every puzzle comes back");
  assert(fresh.data["ct:sync"] === "ABCD2345", "a browser with no code rejoins the file's code");
  assert(fresh.ctx.pulls === 1, "and pulls from it");
  assert(/Restored 2 puzzles/.test(fresh.notes[0]), "says how many puzzles were restored: " + fresh.notes[0]);
}

// --- a file or sync copy that carries a setting as if it were a save ---
{
  const f = JSON.parse(fileOf(browser({ "ct:times-1": solved("A", 1000) })));
  f.progress.puzzles["offline-batch"] = ["times-1.js"];
  const b = browser({ "ct:offline-batch": ["guardian-2.js"] });
  b.api.restoreProgress(JSON.stringify(f));
  assert(b.data["ct:times-1"], "a setting in the file does not stop the puzzles coming back");
  assert(JSON.stringify(b.data["ct:offline-batch"]) === '["guardian-2.js"]', "and the setting here is left alone");
}

// --- merge, never overwrite ---
{
  const old = browser({ "ct:times-1": solved("A", 1000), "ct:sync": "ABCD2345" });
  const text = fileOf(old);
  const now = browser({
    "ct:times-1": solved("Z", 5000, { hintsShown: { "2d": ["def", "ans"] } }),
    "ct:sync": "WXYZ2345",
  });
  now.api.restoreProgress(text);
  const p = now.data["ct:times-1"];
  assert(p.letters["0,0"] === "Z", "a newer square here beats the older file");
  assert(p.hintsShown["1a"] && p.hintsShown["2d"], "rungs from both sides are kept");
  assert(now.data["ct:sync"] === "WXYZ2345", "a browser that has a code keeps its own");
  assert(now.ctx.pulls === 0, "and does not rejoin");
  assert(/Nothing new/.test(now.notes[0]) || /Restored 1 puzzle\b/.test(now.notes[0]), "reports honestly: " + now.notes[0]);

  // A reset here is not undone by an older file.
  const reset = browser({ "ct:times-1": { grid: "g1", letters: {}, letterAt: {}, updated: 9000, clearedAt: 9000 } });
  reset.api.restoreProgress(text);
  assert(Object.keys(reset.data["ct:times-1"].letters).length === 0, "a reset after the file was saved stays reset");

  // An older square in the file for a puzzle this browser lacks is simply added.
  const mixed = browser({ "ct:other-1": solved("Q", 100) });
  mixed.api.restoreProgress(text);
  assert(mixed.data["ct:other-1"].letters["0,0"] === "Q" && mixed.data["ct:times-1"], "restoring adds, and leaves other puzzles alone");
  // Restoring twice changes nothing and says so.
  mixed.api.restoreProgress(text);
  assert(/Nothing new/.test(mixed.notes[mixed.notes.length - 1]), "a second restore of the same file is a no-op");
}

// --- bad files change nothing ---
{
  const good = JSON.parse(fileOf(browser({ "ct:times-1": solved("A", 1000) })));
  const clone = () => JSON.parse(JSON.stringify(good));
  const bads = {
    "not json": "hello <b>there</b>",
    "empty": "",
    "a list": "[]",
    "someone else's json": JSON.stringify({ puzzles: { x: {} } }),
    "wrong app": JSON.stringify(Object.assign(clone(), { app: "other" })),
    "wrong version": JSON.stringify(Object.assign(clone(), { v: 2 })),
    "no puzzles": JSON.stringify(Object.assign(clone(), { progress: { v: 1, puzzles: {} } })),
    "puzzle not an object": JSON.stringify(Object.assign(clone(), { progress: { v: 1, puzzles: { "times-1": "x" } } })),
    "letters not an object": JSON.stringify(Object.assign(clone(), { progress: { v: 1, puzzles: { "times-1": { letters: [1] } } } })),
    "reserved key": JSON.stringify(Object.assign(clone(), { progress: { v: 1, puzzles: { sync: { letters: {} } } } })),
    "hostile id": JSON.stringify(Object.assign(clone(), { progress: { v: 1, puzzles: { "<img src=x onerror=1>": { letters: {} } } } })),
    "proto id": '{"app":"cryptic-teacher-progress","v":1,"sync":null,"progress":{"v":1,"puzzles":{"__proto__":{"letters":{}}}}}',
    "bad code": JSON.stringify(Object.assign(clone(), { sync: "abc" })),
    "code with excluded letters": JSON.stringify(Object.assign(clone(), { sync: "OOOO0000" })),
    "one good one bad": JSON.stringify(Object.assign(clone(), { progress: { v: 1, puzzles: { "times-1": { letters: {} }, "times-2": 5 } } })),
    "truncated": JSON.stringify(good).slice(0, 60),
  };
  Object.keys(bads).forEach((name) => {
    const b = browser({ "ct:guardian-9": solved("G", 500) });
    const before = JSON.stringify(b.data);
    b.api.restoreProgress(bads[name]);
    assert(JSON.stringify(b.data) === before, name + ": nothing was changed");
    assert(b.notes.length === 1 && /doesn’t look like a progress file/.test(b.notes[0]), name + ": a plain-words message: " + b.notes);
    assert(b.ctx.pulls === 0, name + ": no sync started");
  });

  // Nothing to save: no file is made.
  const empty = browser({ "ct:sync": "ABCD2345" });
  empty.api.downloadProgress();
  assert(empty.downloads.length === 0 && /no progress/.test(empty.notes[0]), "an empty browser makes no file");
}

if (fails.length) {
  fails.forEach((f) => console.error("FAIL: " + f));
  process.exit(1);
}
console.log("ok: the progress file round-trips, merges and refuses bad files");
