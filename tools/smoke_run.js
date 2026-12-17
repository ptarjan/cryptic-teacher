/* Run tools/smoke_test.js as slices side by side, and report on them all at once.

     node tools/smoke_run.js run DIR --cache A,B [--procs 4] [--owed 25] [--shard 0/1]
       Starts `procs` slices of this shard's share of the corpus. Each checks the
       sample and up to `owed` puzzles the cache (tools/ci_cache.js) has no
       standing pass for, and leaves its results in DIR. Exits 0: report judges.
       With --catchup 1 the owed puzzles are optional: see run() below.
     node tools/smoke_run.js report DIR --slices N --cache A,B --save OUT
       One line per failing assertion, with a count and example puzzles, then
       the new cache in OUT. Exits 1 when anything failed, a slice of the N
       left no results, or the corpus lost a rare shape the smoke test needs. */
"use strict";
const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");
const { codeKey, inSlice, owed, readCaches, shimHash } = require("./ci_cache.js");

const EXAMPLES = 5;

/* The ids `run` with these options takes from the cache's owed list, slice by
   slice, as tools/smoke/corpus.js takes them (the same owed(), the same cap):
   what tools/build_seo_pages.py --first-ids renders whatever its limit, so a new
   or edited puzzle is swept on a page made by this push's code. */
function plan(opt) {
  const procs = +opt.procs || 4;
  const [shard, shards] = (opt.shard || "0/1").split("/").map(Number);
  const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "puzzles", "index.json"), "utf8"));
  const all = (manifest.puzzles || []).concat(manifest.unlisted || []).filter((p) => p.file).map((p) => [p.id, shimHash(p.file)]);
  const cache = readCaches((opt.cache || "").split(","));
  const code = codeKey();
  const ids = [];
  for (let k = 0; k < procs; k++) {
    const mine = all.filter(([id]) => inSlice(id, shard * procs + k, shards * procs));
    ids.push(...owed(cache, mine, code).slice(0, +opt.owed || 25).map(([id]) => id));
  }
  return ids;
}

/* `run` takes the owed puzzles inside each slice, as the nightly wants. With
   --catchup the owed puzzles are optional and never slow the verdict: the
   REQUIRED slices (slice-I) sweep the sample alone and run first, by themselves;
   one that is cut off leaves no results, which the report counts as a failure.
   Only when they have all ended do the OPTIONAL slices (owed-I, only when --owed
   is above 0) start, on the sample and the puzzles the cache is still owed a
   check on. They are stopped `grace` seconds (--grace, default 60) after they
   start, and what they did not finish simply stays owed: no results, no
   failure. One that ends by itself without results did crash, and is reported.
   `opt.deadline` seconds from the start (none: when they end) stop everything,
   so the report after it always runs and the cache is always saved.
   `deps` ({ spawn, timers }) lets a test drive it with a fake clock. */
function run(dir, opt, deps = {}) {
  const spawnFn = deps.spawn || spawn;
  const timers = deps.timers || { setTimeout, clearTimeout };
  fs.mkdirSync(dir, { recursive: true });
  const procs = +opt.procs || 4;
  const [shard, shards] = (opt.shard || "0/1").split("/").map(Number);
  const owedCap = opt.owed === undefined ? 25 : +opt.owed;
  const grace = opt.grace === undefined ? 60 : +opt.grace;
  const live = new Set();          // children still running
  const stopped = new Set();       // children we killed on purpose
  let timedOut = false;
  let graceTimer = null;
  const stop = (reason, pick) => {
    console.log(reason);
    for (const c of [...live].filter(pick)) { stopped.add(c); c.kill("SIGKILL"); }
  };
  const deadline = +opt.deadline > 0 ? timers.setTimeout(
    () => { timedOut = true; stop(`(smoke: ${opt.deadline} s is up, stopping the slices still running)`, () => true); },
    +opt.deadline * 1000) : null;
  const launch = (k, optional) => new Promise((done) => {
    const i = shard * procs + k;
    const name = `${optional ? "owed" : "slice"}-${i}`;
    const log = path.join(dir, `${name}.log`);
    const out = path.join(dir, `${name}.json`);
    const fd = fs.openSync(log, "w");
    const child = spawnFn(process.execPath, ["--max-old-space-size=3000", ...(process.env.SMOKE_PROF && !optional && k === 0 ? ["--cpu-prof", `--cpu-prof-dir=${process.env.SMOKE_PROF}`] : []), path.join(__dirname, "smoke_test.js")], {
      stdio: ["ignore", fd, fd],
      env: { ...process.env, CI: "1", CI_SLICE: `${i}/${shards * procs}`, CT_CACHE: opt.cache || "",
        CT_OWED: String(optional || !opt.catchup ? owedCap : 0), CT_RESULTS_OUT: out },
    });
    live.add(child);
    child.on("close", (code, signal) => {
      live.delete(child);
      fs.closeSync(fd);
      const text = fs.readFileSync(log, "utf8");
      console.log(`::group::smoke ${name} (exit ${signal || code})\n${text}\n::endgroup::`);
      // Killed, or crashed before the end: its last lines are the finding. An
      // optional slice we stopped ran out of time, which is not a finding.
      if (!fs.existsSync(out) && !(optional && stopped.has(child))) {
        fs.writeFileSync(out, JSON.stringify({ passed: [], left: 0, oldest: 0, shapes: {},
          failed: [{ site: "slice died", id: "", msg: `${name} ended (${signal || code}) with no results: ${text.trim().slice(-600)}` }] }));
      }
      done();
    });
  });
  const required = Promise.all(Array.from({ length: procs }, (_, k) => launch(k, false)));
  return required.then(() => {
    if (!opt.catchup || owedCap <= 0 || timedOut) return null;
    graceTimer = timers.setTimeout(() => stop(
      `(smoke: ${grace} s for the owed puzzles is up; what the slices were still on stays owed)`, () => true), grace * 1000);
    return Promise.all(Array.from({ length: procs }, (_, k) => launch(k, true)));
  }).then(() => { timers.clearTimeout(deadline); timers.clearTimeout(graceTimer); });
}

/* [site, failures, puzzles, message] for each failing assertion, most failures first. */
function grouped(results) {
  const by = new Map();
  for (const f of results.flatMap((r) => r.failed)) {
    const g = by.get(f.site) || { n: 0, ids: new Set(), msg: f.msg };
    g.n++;
    if (f.id) g.ids.add(f.id);
    by.set(f.site, g);
  }
  return [...by].map(([site, g]) => [site, g.n, [...g.ids], g.msg]).sort((a, b) => b[1] - a[1]);
}

/* The cache after this run's results, at time `now`. A failing puzzle keeps an
   empty hash, so it is owed, first, until it passes. */
function merge(cache, results, now) {
  for (const r of results) {
    for (const [id, hash] of r.passed) cache.done[id] = [hash, r.code, now];
    for (const f of r.failed) if (f.id) cache.done[f.id] = ["", "", now];
    for (const [name, seen] of Object.entries(r.shapes)) if (seen || !cache.shapes[name]) cache.shapes[name] = now;
  }
  return cache;
}

/* The rare shapes no puzzle has shown since every puzzle was last checked: the
   corpus holds none. `oldest` is the least recent pass over all puzzles. */
const lostShapes = (cache, oldest) => Object.keys(cache.shapes).filter((name) => cache.shapes[name] < oldest);

/* The results in DIR: a required slice's (slice-I.json, one per slice) and an
   optional one's (owed-I.json, only those that finished). The optional slice
   sweeps the sample again, so a failure it shares with its required slice is
   one failure, not two. `left` is the optional slice's when it finished: it
   worked some of the owed puzzles off. */
function readResults(dir) {
  const read = (f) => JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"));
  const names = fs.readdirSync(dir).filter((f) => f.endsWith(".json")).sort();
  const required = names.filter((f) => !f.startsWith("owed-"));
  const optional = names.filter((f) => f.startsWith("owed-"));
  const results = required.map(read);
  const seen = new Set(results.flatMap((r) => r.failed.map((f) => `${f.site}|${f.id}|${f.msg}`)));
  for (const f of optional) {
    const r = read(f);
    const twin = results[required.indexOf(f.replace(/^owed-/, "slice-"))];
    if (twin) twin.left = Math.min(twin.left, r.left);
    r.failed = r.failed.filter((x) => !seen.has(`${x.site}|${x.id}|${x.msg}`));
    r.left = 0;   // counted once, on its twin
    results.push(r);
  }
  return { results, required: required.length };
}

function report(dir, opt) {
  const { results, required } = readResults(dir);
  const missing = +opt.slices - required;
  const cache = merge(readCaches((opt.cache || "").split(",")), results, Math.floor(Date.now() / 1000));
  fs.writeFileSync(opt.save, JSON.stringify(cache));
  const lines = grouped(results).map(([site, n, ids, msg]) =>
    `${n}x ${site}${ids.length ? `, ${ids.length} puzzle(s), e.g. ${ids.slice(0, EXAMPLES).join(", ")}` : ""}: `
    + msg.replace(/\s+/g, " ").slice(0, 240));
  if (missing > 0) lines.push(`${missing} of ${opt.slices} slices left no results (see their jobs)`);
  // Only a full set of slices knows every puzzle's last pass.
  else for (const name of lostShapes(cache, Math.min(...results.map((r) => r.oldest)))) lines.push(`the corpus no longer holds ${name}`);
  const checked = new Set(results.flatMap((r) => r.passed.map(([id]) => id))).size;
  console.log(`smoke: ${checked} puzzle(s) pass, ${results.reduce((n, r) => n + r.left, 0)} still owed a check by later runs`);
  console.log(lines.length ? `FAILED: ${lines.length}\n${lines.map((l) => `  - ${l}`).join("\n")}` : "SMOKE TEST PASSED");
  if (lines.length && process.env.GITHUB_STEP_SUMMARY) {
    fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, `### Smoke test\n\n${lines.map((l) => `- ${l.replace(/[<>]/g, "")}`).join("\n")}\n`);
  }
  return lines.length ? 1 : 0;
}

module.exports = { grouped, merge, lostShapes, plan, readResults, report, run };

if (require.main === module) {
  const [what, dir, ...rest] = process.argv.slice(2);
  const opt = {};
  for (let i = 0; i < rest.length; i += 2) opt[rest[i].replace(/^--/, "")] = rest[i + 1];
  if (what === "plan") { console.log(plan(opt).join("\n")); process.exit(0); }
  else if (what === "run" && dir) run(dir, opt);
  else if (what === "report" && dir && opt.save && opt.slices) process.exit(report(dir, opt));
  else { console.error("usage: node tools/smoke_run.js run DIR --cache A,B [...] | report DIR --slices N --cache A,B --save OUT"); process.exit(2); }
}
