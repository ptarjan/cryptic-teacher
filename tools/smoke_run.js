/* Run tools/smoke_test.js as slices side by side, and report on them all at once.

     node tools/smoke_run.js run DIR --cache A,B [--procs 4] [--owed 25] [--shard 0/1]
       Starts `procs` slices of this shard's share of the corpus. Each checks the
       sample and up to `owed` puzzles the cache (tools/ci_cache.js) has no
       standing pass for, and leaves its results in DIR. Exits 0: report judges.
     node tools/smoke_run.js report DIR --slices N --cache A,B --save OUT
       One line per failing assertion, with a count and example puzzles, then
       the new cache in OUT. Exits 1 when anything failed, a slice of the N
       left no results, or the corpus lost a rare shape the smoke test needs. */
"use strict";
const fs = require("fs");
const path = require("path");
const { spawn } = require("child_process");
const { readCaches } = require("./ci_cache.js");

const EXAMPLES = 5;

function run(dir, opt) {
  fs.mkdirSync(dir, { recursive: true });
  const procs = +opt.procs || 4;
  const [shard, shards] = (opt.shard || "0/1").split("/").map(Number);
  return Promise.all(Array.from({ length: procs }, (_, k) => new Promise((done) => {
    const i = shard * procs + k;
    const log = path.join(dir, `slice-${i}.log`);
    const out = path.join(dir, `slice-${i}.json`);
    const fd = fs.openSync(log, "w");
    const child = spawn(process.execPath, ["--max-old-space-size=3000", path.join(__dirname, "smoke_test.js")], {
      stdio: ["ignore", fd, fd],
      env: { ...process.env, CI: "1", CI_SLICE: `${i}/${shards * procs}`, CT_CACHE: opt.cache || "",
        CT_OWED: opt.owed || "25", CT_RESULTS_OUT: out },
    });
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
  })));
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

module.exports = { grouped, merge, lostShapes, report };

if (require.main === module) {
  const [what, dir, ...rest] = process.argv.slice(2);
  const opt = {};
  for (let i = 0; i < rest.length; i += 2) opt[rest[i].replace(/^--/, "")] = rest[i + 1];
  if (what === "run" && dir) run(dir, opt);
  else if (what === "report" && dir && opt.save && opt.slices) process.exit(report(dir, opt));
  else { console.error("usage: node tools/smoke_run.js run DIR --cache A,B [...] | report DIR --slices N --cache A,B --save OUT"); process.exit(2); }
}
