/* The stats read every puzzle with a save, finished ones included (their
   answers and clue types are in the puzzle file), so a finished puzzle's file
   must stay on the device; and offline the stats must not wait on files the
   device does not hold.

     node tests/test_stats_offline.js */
"use strict";
const { plain: check, fails } = require("./_check.js");
const { page } = require("./_page.js");

const row = (id) => ({ id, series: "cryptic", number: id.replace(/\D/g, ""), file: id + ".js", v: "v" + id });
const p = page({ puzzles: ["done1", "open1", "held2", "lost3", "lost4", "bare5"].map(row) });
// One across, CAT: a save with all three letters has finished it.
const puzzle = (id) => ({ id, dimensions: { cols: 3, rows: 1 }, entries: [
  { number: 1, direction: "across", position: { x: 0, y: 0 }, length: 3, solution: "CAT", clue: { text: "Pet (3)" } }] });
const save = (word) => ({ letters: Object.fromEntries([...word].map((c, i) => [i + ",0", c])), updated: 1 });

let held = [], sent = [];
const asked = [];
global.caches = window.caches = { open: () => Promise.resolve({ keys: () => Promise.resolve(
  held.map((f) => ({ url: "https://cryptic.test/puzzles/" + f + ".gz" }))) }) };
global.fetch = window.fetch = (url) => {
  const id = /puzzles\/(\w+)\.js/.exec(url)[1];
  asked.push(id);
  const text = `window.CRYPTIC_PUZZLES[${JSON.stringify(id)}] = ${JSON.stringify(puzzle(id))};`;
  return Promise.resolve({ ok: true, arrayBuffer: () => Promise.resolve(new TextEncoder().encode(text).buffer) });
};
navigator.serviceWorker = { ready: Promise.resolve({ active: { postMessage: (m) => sent.push(m) } }) };
const tick = () => new Promise((ok) => setTimeout(ok, 5));

(async () => {
  // ---- 1. the automatic save: nothing finished is dropped; a lost finished file is asked for again
  const saving = async (files, copy) => {
    held = files; sent = [];
    await p.clear({ "ct:done1": save("CAT"), "ct:open1": save("C"), "ct:offline-batch": ["done1.js", "gone.js"] });
    Object.assign(window.CRYPTIC_PUZZLES, { done1: puzzle("done1"), open1: puzzle("open1") });
    const { offlineAuto, offlineRefresh } = await import("../web/app/offline.js?" + copy);
    offlineRefresh();
    await tick();
    offlineAuto(true);
    await tick();
    return sent[0];
  };
  const m = await saving(["done1.js", "open1.js", "gone.js"], 1);
  check(m && !m.drop.some((u) => /done1/.test(u)), "a finished puzzle's file is not dropped");
  check(m && m.drop.some((u) => /gone\.js/.test(u)), "a file no save needs is still dropped");
  check(m && m.keep.some((u) => /done1/.test(u)) && m.keep.some((u) => /open1/.test(u)),
    "the worker is told to keep finished and unfinished alike");
  const lost = await saving(["open1.js"], 2);
  check(lost && lost.urls.filter((u) => /done1\.js\.gz\?v=vdone1/.test(u)).length === 1,
    "a finished puzzle's file the device lost is fetched again: " + JSON.stringify(lost && lost.urls));

  // The open puzzle, with no letters on it, was in the last batch and is not in this one.
  const { S } = await import("../web/app/state.js");
  S.P = puzzle("bare5");
  held = ["bare5.js", "gone.js"]; sent = [];
  await p.clear({ "ct:offline-batch": ["bare5.js", "gone.js"] });
  const auto = await import("../web/app/offline.js?3");
  auto.offlineRefresh();
  await tick();
  auto.offlineAuto(true);
  await tick();
  S.P = null;
  check(sent[0] && sent[0].drop.some((u) => /gone\.js/.test(u)) && !sent[0].drop.some((u) => /bare5/.test(u)),
    "the open puzzle is not dropped, though the last batch held it: " + JSON.stringify(sent[0] && sent[0].drop));
  check(sent[0] && sent[0].keep.some((u) => /bare5/.test(u)), "and the worker's cap may not retire it");

  // ---- 2. the stats panel offline asks only for what is held, and says what it left out
  held = ["held2.js"];
  await p.clear({ "ct:held2": save("CAT"), "ct:lost3": save("C"), "ct:lost4": save("C") });
  window.CRYPTIC_PUZZLES = {};
  navigator.onLine = false;
  const { offlineRefresh } = await import("../web/app/offline.js");
  const { toggleStats } = await import("../web/app/stats.js");
  offlineRefresh();
  await tick();
  document.getElementById("stats-panel").classList.add("hidden");
  toggleStats(true);
  await tick();
  check(asked.join() === "held2", "offline, only the held puzzle is asked for: " + asked);
  const said = document.getElementById("stats-body").innerHTML;
  check(/2 puzzles you started aren’t saved on this device/.test(said),
    "and the two it could not read are counted in the panel's note: " + said.slice(0, 120));
  process.exit(fails.length ? 1 : 0);
})();
