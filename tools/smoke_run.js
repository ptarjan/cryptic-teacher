/* Run tools/smoke_test.js as slices side by side, and report on them all at once.

     node tools/smoke_run.js run DIR --cache A,B [--procs 4] [--owed 25] [--shard 0/1] [--first FILE] [--profile 1]
       Starts `procs` slices of this shard's share of the corpus. Each checks the
       sample and up to `owed` puzzles the cache (tools/ci_cache.js) has no
       standing pass for, and leaves its results in DIR. Exits 0: report judges.
       --first: the ids this push changed, taken before any other.
       --profile: each also prints and saves where its time went (tools/smoke_profile.js).
     node tools/smoke_run.js report DIR --slices N [--of M] --cache A,B --save OUT
       One line per failing assertion, with a count and example puzzles, then
       the new cache in OUT. Exits 1 when anything failed, a slice of the N
       left no results, or the corpus lost a rare shape the smoke test needs.
       --of: these N are part of a run of M, the rest on other runners. */
"use strict";
const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");
const { codeKey, inSlice, owed, readCaches, readIds, shimHash, taken } = require("./ci_cache.js");

const EXAMPLES = 5;

/* [id, shim hash] of every puzzle in the index. */
function everyPuzzle() {
  const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "puzzles", "index.json"), "utf8"));
  return (manifest.puzzles || []).concat(manifest.unlisted || []).filter((p) => p.file).map((p) => [p.id, shimHash(p.file)]);
}

/* The least recent pass over `puzzles`, 0 when one has none (what tools/smoke/corpus.js OLDEST is of a slice's own). */
const oldestPass = (cache, puzzles) => puzzles.reduce((t, [id, hash]) =>
  Math.min(t, cache.done[id] && cache.done[id][0] === hash ? cache.done[id][2] : 0), Infinity);

/* The ids `run` with these options takes from the cache's owed list, slice by
   slice, as tools/smoke/corpus.js takes them (the same owed() and taken()):
   what tools/build_seo_pages.py --first-ids renders whatever its limit, so a new
   or edited puzzle is swept on a page made by this push's code. */
function plan(opt) {
  const procs = +opt.procs || 4;
  const [shard, shards] = (opt.shard || "0/1").split("/").map(Number);
  const all = everyPuzzle();
  const cache = readCaches((opt.cache || "").split(","));
  const code = codeKey(), first = readIds(opt.first);
  const ids = [];
  for (let k = 0; k < procs; k++) {
    const mine = all.filter(([id]) => inSlice(id, shard * procs + k, shards * procs));
    ids.push(...taken(owed(cache, mine, code, first), first, +opt.owed || 25).map(([id]) => id));
  }
  return ids;
}

/* `run` stops its slices after `opt.deadline` seconds (none: when they end), so
   that the report after it always runs and the cache is always saved. A slice
   running late leaves its backlog to a later run (tools/smoke/corpus.js, shed);
   one cut off even so leaves no results, which the report counts as a failure. */
function run(dir, opt) {
  fs.mkdirSync(dir, { recursive: true });
  const procs = +opt.procs || 4;
  const [shard, shards] = (opt.shard || "0/1").split("/").map(Number);
  const children = [], checked = require("./reindex").checked();
  const timer = +opt.deadline > 0 ? setTimeout(() => {
    console.log(`(smoke: ${opt.deadline} s is up, stopping the slices still running)`);
    for (const c of children) c.kill("SIGKILL");
  }, +opt.deadline * 1000) : null;
  return Promise.all(Array.from({ length: procs }, (_, k) => new Promise((done) => {
    const i = shard * procs + k;
    const log = path.join(dir, `slice-${i}.log`);
    const out = path.join(dir, `slice-${i}.json`);
    const fd = fs.openSync(log, "w");
    const profiled = opt.profile ? ["--cpu-prof", "--cpu-prof-interval", "2000", `--cpu-prof-dir=${dir}`, "-r", path.join(__dirname, "smoke_profile.js")] : [];
    const child = spawn(process.execPath, ["--max-old-space-size=3000", ...profiled, path.join(__dirname, "smoke_test.js")], {
      stdio: ["ignore", fd, fd],
      env: { ...process.env, ...checked, CI: "1", CI_SLICE: `${i}/${shards * procs}`, CT_CACHE: opt.cache || "",
        CT_OWED: opt.owed || "25", CT_DEADLINE: opt.deadline || "", CT_FIRST: opt.first || "", CT_RESULTS_OUT: out },
    });
    children.push(child);
    child.on("close", (code, signal) => {
      const text = fs.readFileSync(log, "utf8");
      console.log(`::group::smoke slice ${i} (exit ${signal || code})\n${text}\n::endgroup::`);
      // Killed, or crashed before the end: its last lines are the finding.
      if (!fs.existsSync(out)) {
        fs.writeFileSync(out, JSON.stringify({ passed: [], left: 0, oldest: 0, shapes: {},
          failed: [{ site: "slice died", id: "", msg: `slice ${i} ended (${signal || code}) with no results: ${text.trim().slice(-600)}` }] }));
      }
      done();
    });
  }))).then(() => clearTimeout(timer));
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

/* The same from the slices of one runner of several. Theirs is the oldest pass of their own puzzles alone, never
   older than that of all: a shape it does not call lost is not. One it does is asked of every puzzle, whose last
   passes the caches of all the runners hold. */
function lostToAll(cache, results, part, every) {
  const lost = lostShapes(cache, Math.min(...results.map((r) => r.oldest)));
  return part && lost.length ? lostShapes(cache, oldestPass(cache, every())) : lost;
}

function report(dir, opt) {
  const results = fs.readdirSync(dir).filter((f) => f.endsWith(".json"))
    .map((f) => JSON.parse(fs.readFileSync(path.join(dir, f), "utf8")));
  const missing = +opt.slices - results.length;
  const cache = merge(readCaches((opt.cache || "").split(",")), results, Math.floor(Date.now() / 1000));
  fs.writeFileSync(opt.save, JSON.stringify(cache));
  const lines = grouped(results).map(([site, n, ids, msg]) =>
    `${n}x ${site}${ids.length ? `, ${ids.length} puzzle(s), e.g. ${ids.slice(0, EXAMPLES).join(", ")}` : ""}: `
    + msg.replace(/\s+/g, " ").slice(0, 240));
  if (missing > 0) lines.push(`${missing} of ${opt.slices} slices left no results (see their jobs)`);
  // Only a full set of slices knows its puzzles' last passes.
  else for (const name of lostToAll(cache, results, +opt.of > +opt.slices, everyPuzzle)) lines.push(`the corpus no longer holds ${name}`);
  const checked = new Set(results.flatMap((r) => r.passed.map(([id]) => id))).size;
  console.log(`smoke: ${checked} puzzle(s) pass, ${results.reduce((n, r) => n + r.left, 0)} still owed a check by later runs`);
  console.log(lines.length ? `FAILED: ${lines.length}\n${lines.map((l) => `  - ${l}`).join("\n")}` : "SMOKE TEST PASSED");
  if (lines.length && process.env.GITHUB_STEP_SUMMARY) {
    fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, `### Smoke test\n\n${lines.map((l) => `- ${l.replace(/[<>]/g, "")}`).join("\n")}\n`);
  }
  return lines.length ? 1 : 0;
}

module.exports = { grouped, merge, lostShapes, lostToAll, oldestPass, plan, report };

if (require.main === module) {
  const [what, dir, ...rest] = process.argv.slice(2);
  const opt = {};
  for (let i = 0; i < rest.length; i += 2) opt[rest[i].replace(/^--/, "")] = rest[i + 1];
  if (what === "plan") { console.log(plan(opt).join("\n")); process.exit(0); }
  else if (what === "run" && dir) run(dir, opt);
  else if (what === "report" && dir && opt.save && opt.slices) process.exit(report(dir, opt));
  else { console.error("usage: node tools/smoke_run.js run DIR --cache A,B [...] | report DIR --slices N [--of M] --cache A,B --save OUT"); process.exit(2); }
}
