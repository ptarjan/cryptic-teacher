// Fake-DOM smoke test: boots the app in Node with a minimal DOM stub and exercises
// grid typing, the hint ladder, check/reveal, picker, degradation and persistence.
// Usage: node tools/smoke_test.js
//
// The checks live in tools/smoke/, one file per feature, run in the order below
// in this one process (they share state: the booted app, the corpus sample, the
// assertion count). Each names its file in a literal require() so that
// tools/ci_cache.js can follow it. harness.js is the shared ground; sync_optin.js arms the
// timer that reports and exits, so the sections after it run in the same tick.
"use strict";
const T = require("./smoke/harness");
// A section that throws fails the run and the next one still runs: the first
// crash must not hide what the other sections find. A section after it may fail
// only for want of what the crashed one would have shared. `first` sections are
// the exception: nothing can run without them.
const times = [];
function section(name, load, first) {
  const began = Date.now();
  if (T.late && T.late(0.8)) T.shed([...T.BACKLOG], `before section ${name}`);
  try {
    load();
  } catch (err) {
    if (first) throw err;
    process.exitCode = 1;   // even if the crash was before the timer that reports
    T.crashed = true;       // no puzzle had every check, so none is recorded as passed
    T.fail(name, `section ${name} threw, and its remaining checks did not run: ${err.stack || err}`);
  }
  times.push([name, (Date.now() - began) / 1000]);
}
// A slow section that sweeps no puzzles (it reads the index, frozen fixtures, or
// the first example it finds): one slice runs it, the slices taking turns.
// Slice 0's own puzzles take the longest, so the first of these goes to slice 6, and slice 0 gets none.
const TURNS = [6, 1, 2, 3, 4, 5, 7];
let alone = 0;
function inOneSlice(name, load) {
  const turn = TURNS[alone++];
  if (turn % T.SLICE.n === T.SLICE.i) section(name, load);
}
section("static_checks", () => require("./smoke/static_checks"));
section("corpus", () => require("./smoke/corpus"), true);
section("app_source", () => require("./smoke/app_source"));
section("open_puzzle", () => require("./smoke/open_puzzle"), true);
section("chrome", () => require("./smoke/chrome"));
section("newcomer", () => require("./smoke/newcomer"));
section("ladder_typing", () => require("./smoke/ladder_typing"));
section("picker", () => require("./smoke/picker"));
section("degraded_open", () => require("./smoke/degraded_open"));
// CT_SMOKE_PART=pages ends here: no section after this one reads the built pages. Every check that
// does has to have run to its end, since the other part leaves them out.
const PAGE_CHECKS = ["glossary", "archive", "reload"];
if (T.PART !== "app" && T.pageChecks.join() !== PAGE_CHECKS.join()) {
  T.fail("built pages", `the checks of the built pages that ran are [${T.pageChecks}], not [${PAGE_CHECKS}]`);
}
if (T.PART === "pages") {
  console.log(T.failures ? `\n${T.failures} FAILURE(S)` : `\nBUILT PAGES PASSED (${PAGE_CHECKS.join(", ")})`);
  process.exit(T.failures || process.exitCode ? 1 : 0);
}
inOneSlice("blog_hints", () => require("./smoke/blog_hints"));
section("links", () => require("./smoke/links"));
section("reset_scroll", () => require("./smoke/reset_scroll"));
section("sync_merge", () => require("./smoke/sync_merge"));
section("clue_text", () => require("./smoke/clue_text"));
section("sync_optin", () => require("./smoke/sync_optin"));
section("finish_events", () => require("./smoke/finish_events"));
section("blocks_rung", () => require("./smoke/blocks_rung"));
// The nightly's slices share out its searches among themselves.
(T.FULL ? section : inOneSlice)("search_menus", () => require("./smoke/search_menus"));
section("type_rung", () => require("./smoke/type_rung"));
section("rung_rules", () => require("./smoke/rung_rules"));
inOneSlice("typing_reports", () => require("./smoke/typing_reports"));
inOneSlice("stats", () => require("./smoke/stats"));
inOneSlice("linked_answers", () => require("./smoke/linked_answers"));
inOneSlice("puzzle_format", () => require("./smoke/puzzle_format"));
inOneSlice("puzzle_switch", () => require("./smoke/puzzle_switch"));
console.log("(smoke seconds by section: " + times.sort((a, b) => b[1] - a[1])
  .map(([name, s]) => `${name} ${s.toFixed(1)}`).join(", ")
  + `; ${process.uptime().toFixed(0)} s since the process started)`);
