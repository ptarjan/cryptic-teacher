/* A puzzle that cannot be fetched (a captive wifi never answers) must not hang the
   page, and must not be remembered as "gone": the next tap tries again. Only a
   server that ANSWERED, with a 404, settles a puzzle as missing for good.

     node tests/test_puzzle_load_offline.js */
"use strict";
const { plain: check, fails } = require("./_check.js");
const { page } = require("./_page.js");

page({ puzzles: ["p1", "p2", "p3", "p4", "p5"].map((id) => ({ id, series: "cryptic", number: id.slice(1), file: id + ".js" })) });
// Timers run only when the test says so. No script tag loads either: the network is down for it too.
const timers = [];
global.setTimeout = (fn) => timers.push(fn);
global.clearTimeout = () => {};
const fire = () => timers.splice(0).forEach((fn) => fn());
document.head.appendChild = (s) => { if (s.onerror) s.onerror(); };
const hang = (url, opts) => new Promise((ok, no) => {
  opts.signal.addEventListener("abort", () => no(new Error("aborted")));
});
const tick = () => new Promise((ok) => setImmediate(ok));

(async () => {
  const { loadPuzzle, puzzleLoad } = await import("../web/app/index.js");
  // 1. A network that never answers: the load settles once the wait runs out.
  window.fetch = hang;
  let done = 0;
  loadPuzzle("p1", () => { done++; });
  await tick();
  check(done === 0, "while the network is silent the load is still waiting");
  fire();
  await tick(); await tick();
  check(done === 1, "when the wait runs out the load settles instead of hanging");
  check(!window.CRYPTIC_PUZZLES.p1, "and no puzzle appears from nowhere");
  check(puzzleLoad.p1 !== 1, "a silent network does not mark the puzzle as gone for good");
  // 2. The same puzzle asked for again really asks again.
  let asked = 0;
  window.fetch = (u, o) => { asked++; return hang(u, o); };
  loadPuzzle("p2", () => {});
  fire(); await tick(); await tick();
  loadPuzzle("p2", () => {});
  check(asked === 2, "a second tap after a failure is a second request, not a remembered failure");
  // 3. A server that answers 404: the puzzle is gone, and stays settled.
  window.fetch = () => { asked++; return Promise.resolve({ ok: false, status: 404 }); };
  done = asked = 0;
  loadPuzzle("p3", () => { done++; });
  await tick(); await tick(); await tick();
  loadPuzzle("p3", () => { done++; });
  check(done === 2 && asked === 1, "an answered 404 settles the puzzle as missing, and it is not asked for again");
  // 4. Opening a puzzle that will not load asks once, and a later tap asks once more.
  const { openPuzzle } = await import("../web/app/open.js");
  asked = 0;
  window.fetch = () => (++asked > 5 ? new Promise(() => {}) : Promise.reject(new Error("no network")));
  openPuzzle("p4");
  for (let i = 0; i < 20; i++) await tick();
  check(asked === 1, "opening a puzzle the network will not give asks once: " + asked);
  openPuzzle("p4");
  for (let i = 0; i < 20; i++) await tick();
  check(asked === 2, "and opening it again asks again: " + asked);
  let threw = null;
  try { openPuzzle("nosuch"); } catch (e) { threw = e; }
  check(!threw, "opening an id no row names does nothing: " + threw);
  // 5. What waits for a puzzle throws, as drawing any did on 29 Dec 2026: the page reported a second settling's
  // "waiting.forEach is not a function", and not the real error.
  const reported = [];
  process.on("unhandledRejection", (e) => reported.push(e.message));
  const text = 'window.CRYPTIC_PUZZLES.p5 = { id: "p5" };';
  window.fetch = () => Promise.resolve({ ok: true, arrayBuffer: () => Promise.resolve(new TextEncoder().encode(text).buffer) });
  let told = 0;
  loadPuzzle("p5", () => { told++; throw new Error("no such element"); });
  for (let i = 0; i < 20; i++) await tick();
  check(told === 1, "a callback that throws is called once: " + told);
  check(reported.join() === "no such element", "and its own error is the one reported: " + reported);
  check(puzzleLoad.p5 === 1, "and the puzzle is settled: " + puzzleLoad.p5);
  process.exit(fails.length ? 1 : 0);
})();
