/* How tools/smoke_run.js runs the smoke test's slices and when it calls a run
   red: the required slices (the sample) are the verdict and the optional ones
   (--catchup: the puzzles still owed a check) are stopped when time is short and
   leave those puzzles owed. Driven with a fake process table and a fake clock, so
   nothing here waits and nothing depends on how fast a machine is.

   Usage: node tests/test_smoke_run.js */
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { EventEmitter } = require("events");
const { readResults, report, run } = require("../tools/smoke_run.js");

delete process.env.GITHUB_STEP_SUMMARY;   // a failing case here must not write the real job summary
let failures = 0;
const check = (cond, msg) => { if (!cond) { failures++; console.error("FAIL:", msg); } };
const quiet = (fn) => {
  const log = console.log;
  console.log = () => {};
  try { return fn(); } finally { console.log = log; }
};

// A clock that only moves when the test says so, and the timers that run on it.
function fakeClock() {
  let now = 0, next = 1;
  const pending = new Map();
  return {
    timers: {
      setTimeout: (fn, ms) => { pending.set(next, { at: now + ms, fn }); return next++; },
      clearTimeout: (id) => { pending.delete(id); },
    },
    advance(ms) {
      const end = now + ms;
      for (;;) {
        const due = [...pending].filter(([, t]) => t.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
        if (!due) break;
        pending.delete(due[0]);
        now = due[1].at;
        due[1].fn();
      }
      now = end;
    },
    pending: () => pending.size,
  };
}

// A table of fake slice processes, by the slice name their results file carries.
function fakeProcs() {
  const procs = new Map();
  return {
    procs,
    spawn(_cmd, _args, opts) {
      const child = new EventEmitter();
      child.env = opts.env;
      child.killed = null;
      child.out = opts.env.CT_RESULTS_OUT;
      child.kill = (sig) => { child.killed = sig; setImmediate(() => child.emit("close", null, sig)); };
      procs.set(path.basename(child.out, ".json"), child);
      return child;
    },
    // The slice ends by itself; `result` is what it leaves (nothing: it crashed).
    end(name, result, code = 0) {
      const c = procs.get(name);
      if (result) fs.writeFileSync(c.out, JSON.stringify({ code: "c", passed: [], left: 7, oldest: 5, shapes: {}, failed: [], ...result }));
      c.emit("close", code, null);
    },
  };
}
const tick = () => new Promise((r) => setImmediate(r));
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "smoke-run-"));
const verdict = (dir, slices) => quiet(() => report(dir, { slices: String(slices), cache: "", save: path.join(dir, "cache.out") }));

(async () => {
  // Catch-up on: the required slices run alone, hold no owed puzzle, and only when
  // they have all ended do the optional ones start.
  {
    const dir = tmp(), clock = fakeClock(), fp = fakeProcs();
    const done = quiet(() => run(dir, { procs: 2, owed: "30", catchup: "1", grace: "60", deadline: "420", cache: "" },
      { spawn: fp.spawn, timers: clock.timers }));
    check([...fp.procs.keys()].sort().join() === "slice-0,slice-1", "only the required slices start first: " + [...fp.procs.keys()]);
    check(fp.procs.get("slice-0").env.CT_OWED === "0", "a required slice owes no puzzle");
    fp.end("slice-0", {});
    clock.advance(10 * 1000);
    await tick();
    check(!fp.procs.has("owed-0"), "the optional slices wait for the last required one");
    fp.end("slice-1", {});
    await tick();
    check([...fp.procs.keys()].sort().join() === "owed-0,owed-1,slice-0,slice-1", "then they start: " + [...fp.procs.keys()]);
    check(fp.procs.get("owed-0").env.CT_OWED === "30", "the optional slice owes the cap");
    clock.advance(59 * 1000);
    await tick();
    check(fp.procs.get("owed-0").killed === null, "the optional slices are not stopped inside the grace");
    clock.advance(1000);
    await done;
    check(fp.procs.get("owed-0").killed === "SIGKILL" && fp.procs.get("owed-1").killed === "SIGKILL",
      "the optional slices are stopped when the grace after they started is up");
    check(fp.procs.get("slice-0").killed === null, "a required slice that ended is not touched");
    check(clock.pending() === 0, "no timer outlives the run");
    check(!fs.existsSync(path.join(dir, "owed-0.json")), "a stopped optional slice leaves no failure behind");
    check(verdict(dir, 2) === 0, "running short of time on the owed puzzles is green");
    fs.rmSync(dir, { recursive: true });
  }

  // A required slice that is not done when the deadline falls is red, and no optional slice starts.
  {
    const dir = tmp(), clock = fakeClock(), fp = fakeProcs();
    const done = quiet(() => run(dir, { procs: 2, owed: "30", catchup: "1", grace: "60", deadline: "100", cache: "" },
      { spawn: fp.spawn, timers: clock.timers }));
    fp.end("slice-0", {});
    clock.advance(100 * 1000);
    await done;
    check(fp.procs.get("slice-1").killed === "SIGKILL", "the deadline stops a required slice");
    check(!fp.procs.has("owed-0"), "and no optional slice is started after it");
    const { results, required } = readResults(dir);
    check(required === 2 && results.some((r) => r.failed.some((f) => f.site === "slice died" && /slice-1/.test(f.msg))),
      "a required slice that was cut off is a failure naming it");
    check(verdict(dir, 2) === 1, "a required slice that did not finish its sample is red");
    fs.rmSync(dir, { recursive: true });
  }

  // An optional slice that ends by itself without results crashed: that is red, not time.
  {
    const dir = tmp(), clock = fakeClock(), fp = fakeProcs();
    const done = quiet(() => run(dir, { procs: 1, owed: "30", catchup: "1", cache: "" }, { spawn: fp.spawn, timers: clock.timers }));
    fp.end("slice-0", {});
    await tick();
    fp.end("owed-0", null, 134);
    await done;
    check(verdict(dir, 1) === 1, "an optional slice that crashed is red");
    fs.rmSync(dir, { recursive: true });
  }

  // A finished optional slice sweeps the sample again: its twin's failure is one failure, its own is another,
  // and the owed puzzles it worked off are no longer owed.
  {
    const dir = tmp(), clock = fakeClock(), fp = fakeProcs();
    const done = quiet(() => run(dir, { procs: 1, owed: "30", catchup: "1", cache: "" }, { spawn: fp.spawn, timers: clock.timers }));
    const shared = { site: "a.js:1", id: "p-1", msg: "m" };
    fp.end("slice-0", { left: 40, failed: [shared] });
    await tick();
    fp.end("owed-0", { left: 10, passed: [["p-9", "h"]], failed: [shared, { site: "b.js:2", id: "p-9", msg: "n" }] });
    await done;
    const { results } = readResults(dir);
    check(results.flatMap((r) => r.failed).length === 2, "a failure the sample shares with its optional twin counts once");
    check(results.reduce((n, r) => n + r.left, 0) === 10, "still owed is what the optional slice left");
    fs.rmSync(dir, { recursive: true });
  }

  // Without --catchup (the nightly) the owed puzzles are part of every slice, which is required.
  {
    const dir = tmp(), clock = fakeClock(), fp = fakeProcs();
    const done = quiet(() => run(dir, { procs: 2, owed: "900", cache: "" }, { spawn: fp.spawn, timers: clock.timers }));
    check([...fp.procs.keys()].sort().join() === "slice-0,slice-1", "no optional slices without --catchup");
    check(fp.procs.get("slice-0").env.CT_OWED === "900", "the slice carries the owed puzzles itself");
    fp.end("slice-0", {});
    fp.end("slice-1", {});
    await done;
    fs.rmSync(dir, { recursive: true });
  }

  console.log(failures ? `${failures} failure(s)` : "ok: the smoke runner's required and catch-up slices");
  process.exit(failures ? 1 : 0);
})();
