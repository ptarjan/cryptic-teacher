// The progress file: download everything this browser has saved, restore it later.
//
//     node tests/test_progress_file.js
//
// Drives web/app/sync.js, with the real sync/merge.js, on a stand-in page (_page.js) with a fake download.
// Checked: a download restores into an empty browser exactly (round trip, with
// the sync code); restoring merges, so a newer square, a reset and a rung
// already up here are never overwritten by an older file; a browser that has a
// code keeps it; and a wrong or damaged file is refused in plain words with
// nothing stored.
"use strict";
const CTMerge = require("../sync/merge.js");
const { page } = require("./_page.js");
const { noted: assert, fails } = require("./_check.js");

const p = page();
let blobs = [], pulls = 0, copies = 0;
URL.createObjectURL = (blob) => { blobs.push(blob); return "blob:x"; };
URL.revokeObjectURL = () => {};
global.setTimeout = () => 0;
global.FileReader = class { readAsText(file) { this.result = file.text; this.onload(); } };
// A sync server that never answers: what is counted is that it was asked.
global.fetch = (url, opts) => { if (opts.method === "GET") pulls++; return new Promise(() => {}); };

async function browser(initial) {
  await p.clear(initial);
  blobs = []; pulls = 0;
  const { downloadProgress, readProgressFile } = await import("../web/app/sync.js?" + ++copies);
  document.body.appendChild = () => {};
  const make = document.createElement;
  document.createElement = (tag) => Object.assign(make(tag), { click() {} });
  return {
    data: p.data, download: downloadProgress, blobs,
    restore: (text) => readProgressFile({ size: text.length, text }),
    notes: () => p.els["sync-status"].said.filter(Boolean),
    name: () => p.made.map((el) => el.download).find(Boolean),
    pulls: () => pulls,
  };
}

const solved = (letter, at, extra) => Object.assign({
  grid: "g1", letters: { "0,0": letter }, letterAt: { "0,0": at }, updated: at,
  hintsShown: { "1a": ["def"] }, timing: { startedAt: at, lastAt: at, activeMs: 1000 }, clearedAt: 0,
}, extra || {});

async function fileOf(b) {
  b.download();
  return b.blobs.length ? b.blobs[0].text() : null;
}

(async () => {
// --- round trip ---
{
  const src = await browser({
    "ct:times-1": solved("A", 1000), "ct:guardian-2": solved("B", 2000),
    "ct:sync": "ABCD2345", "ct:last": "times-1", "ct:notify": ["times"],
    "ct:offline-batch": ["times-1.js"], "ct:offline-at": 5,
  });
  const text = await fileOf(src);
  assert(text !== null, "download produced a file");
  assert(/^cryptic-teacher-progress-\d{4}-\d\d-\d\d\.json$/.test(src.name()),
    "the file is named with the date");
  const f = JSON.parse(text);
  assert(f.sync === "ABCD2345", "the sync code is in the file");
  assert(!("ct:notify" in f.progress.puzzles) && !f.progress.puzzles.notify, "settings are not progress");

  const fresh = await browser({});
  fresh.restore(text);
  assert(JSON.stringify(fresh.data["ct:times-1"]) === JSON.stringify(CTMerge.mergePuzzle(src.data["ct:times-1"], null)),
    "round trip: a puzzle comes back as the merge would hold it");
  assert(fresh.data["ct:guardian-2"].letters["0,0"] === "B", "round trip: every puzzle comes back");
  assert(fresh.data["ct:sync"] === "ABCD2345", "a browser with no code rejoins the file's code");
  assert(fresh.pulls() === 1, "and pulls from it");
  assert(/Restored 2 puzzles/.test(fresh.notes()[0]), "says how many puzzles were restored: " + fresh.notes()[0]);
}

// --- a file or sync copy that carries a setting as if it were a save ---
{
  const f = JSON.parse(await fileOf(await browser({ "ct:times-1": solved("A", 1000) })));
  f.progress.puzzles["offline-batch"] = ["times-1.js"];
  // Settings a newcomer's visit and the notify panel keep, dressed as saves.
  for (const k of ["nux", "notify-after"]) f.progress.puzzles[k] = solved("A", 1000);
  const b = await browser({ "ct:offline-batch": ["guardian-2.js"] });
  b.restore(JSON.stringify(f));
  assert(b.data["ct:times-1"], "a setting in the file does not stop the puzzles coming back");
  assert(JSON.stringify(b.data["ct:offline-batch"]) === '["guardian-2.js"]', "and the setting here is left alone");
  assert(!("ct:nux" in b.data) && !("ct:notify-after" in b.data), "nor is any other setting taken for a crossword: " + Object.keys(b.data));
}

// --- merge, never overwrite ---
{
  const old = await browser({ "ct:times-1": solved("A", 1000), "ct:sync": "ABCD2345" });
  const text = await fileOf(old);
  const now = await browser({
    "ct:times-1": solved("Z", 5000, { hintsShown: { "2d": ["def", "ans"] } }),
    "ct:sync": "WXYZ2345",
  });
  now.restore(text);
  const p = now.data["ct:times-1"];
  assert(p.letters["0,0"] === "Z", "a newer square here beats the older file");
  assert(p.hintsShown["1a"] && p.hintsShown["2d"], "rungs from both sides are kept");
  assert(now.data["ct:sync"] === "WXYZ2345", "a browser that has a code keeps its own");
  assert(now.pulls() === 0, "and does not rejoin");
  assert(/Nothing new/.test(now.notes()[0]) || /Restored 1 puzzle\b/.test(now.notes()[0]), "reports honestly: " + now.notes()[0]);

  // A reset here is not undone by an older file.
  const reset = await browser({ "ct:times-1": { grid: "g1", letters: {}, letterAt: {}, updated: 9000, clearedAt: 9000 } });
  reset.restore(text);
  assert(Object.keys(reset.data["ct:times-1"].letters).length === 0, "a reset after the file was saved stays reset");

  // An older square in the file for a puzzle this browser lacks is simply added.
  const mixed = await browser({ "ct:other-1": solved("Q", 100) });
  mixed.restore(text);
  assert(mixed.data["ct:other-1"].letters["0,0"] === "Q" && mixed.data["ct:times-1"], "restoring adds, and leaves other puzzles alone");
  // Restoring twice changes nothing and says so.
  mixed.restore(text);
  assert(/Nothing new/.test(mixed.notes()[mixed.notes().length - 1]), "a second restore of the same file is a no-op");
}

// --- bad files change nothing ---
{
  const good = JSON.parse(await fileOf(await browser({ "ct:times-1": solved("A", 1000) })));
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
  for (const name of Object.keys(bads)) {
    const b = await browser({ "ct:guardian-9": solved("G", 500) });
    const before = JSON.stringify(b.data);
    b.restore(bads[name]);
    assert(JSON.stringify(b.data) === before, name + ": nothing was changed");
    assert(b.notes().length === 1 && /doesn’t look like a progress file/.test(b.notes()[0]), name + ": a plain-words message: " + b.notes());
    assert(b.pulls() === 0, name + ": no sync started");
  }

  // Nothing to save: no file is made.
  const empty = await browser({ "ct:sync": "ABCD2345" });
  empty.download();
  assert(empty.blobs.length === 0 && /no progress/.test(empty.notes()[0]), "an empty browser makes no file");
}

if (fails.length) {
  fails.forEach((f) => console.error("FAIL: " + f));
  process.exit(1);
}
console.log("ok: the progress file round-trips, merges and refuses bad files");
})();
