/* A slice of the smoke test that runs late leaves its backlog to a later run and
   nothing else (tools/smoke/corpus.js, shed): the sample, the puzzles the push
   changed and the ones that failed last time are checked however late it is. On a made-up corpus.

   Usage: node tests/test_smoke_shed.js */
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");

let failures = 0;
const check = (cond, msg) => { if (!cond) { failures++; console.error("FAIL:", msg); } };

const ROOT = fs.mkdtempSync(path.join(os.tmpdir(), "smoke-shed-"));
fs.mkdirSync(path.join(ROOT, "puzzles"));
// boot: open already. sampled: the newest of its series, and owed. The rest are owed
// and outside the sample: changed by this push, failed last time, never seen, edited
// by an earlier push, passed by older code.
const puzzles = ["boot", "sampled", "pushed", "failing", "new", "edited", "old"].map((id, n) => ({
  id: `${id}-1`, series: id === "sampled" ? "b" : "a", date: `2026-01-${20 - n}`,
  annotated: true, hasSolutions: true, file: `${id}.js` }));
for (const p of puzzles) {
  fs.writeFileSync(path.join(ROOT, "puzzles", p.file),
    `window.CRYPTIC_PUZZLES[${JSON.stringify(p.id)}] = ${JSON.stringify({ id: p.id, entries: [{ annotation: {} }] })};`);
}
const done = { "sampled-1": ["h", "was", 5], "edited-1": ["other", "was", 5], "failing-1": ["", "", 5],
  "old-1": ["h", "was", 5], "pushed-1": ["other", "was", 4], "boot-1": ["h", "code", 9] };

const stub = (rel, exports) => {
  const file = require.resolve(path.join(__dirname, "..", "tools", rel));
  require.cache[file] = { id: file, filename: file, loaded: true, exports };
};
const storage = Object.fromEntries(puzzles.map((p) => [`ct:${p.id}`, "{}"]));
const real = require("../tools/ci_cache.js");
stub("ci_cache.js", { ...real, codeKey: () => "code", shimHash: () => "h", readCaches: () => ({ done, shapes: {} }) });
const T = { ROOT, fs, path, assert: check, registry: { app: { classList: { contains: () => false } } },
  saveFromAnotherTab: (key, value) => { if (value === undefined) delete storage[key]; } };
stub("smoke/harness.js", T);
global.window = { CRYPTIC_PUZZLES: { "boot-1": { entries: [] } } };
global.CRYPTIC_INDEX = { puzzles };
process.env.CT_CACHE = "";
process.env.CT_DEADLINE = "0.001";
process.env.CT_FIRST = path.join(ROOT, "first");
fs.writeFileSync(process.env.CT_FIRST, "pushed-1\n");
for (const name of ["CT_FULL", "CT_OWED", "CI_SLICE"]) delete process.env[name];
require("../tools/smoke/corpus.js");

const held = () => Object.keys(window.CRYPTIC_PUZZLES).map((id) => id.split("-")[0]).sort().join(" ");
check(held() === "boot edited failing new old pushed sampled", "everything owed is loaded: " + held());
check(T.late(0.6), "a slice past its share of the deadline is late");
T.shed(puzzles.map((p) => p.id), "in this test");
check(held() === "boot failing pushed sampled", "only the backlog waits for a later run: " + held());
check(!T.corpus.some((p) => /^(old|new|edited)-/.test(p.id)), "and is not reported as checked");
check(!storage["ct:old-1"] && storage["ct:pushed-1"], "and has no save left for the picker to load it by");
fs.rmSync(ROOT, { recursive: true });

console.log(failures ? `${failures} failure(s)` : "ok: a late smoke slice sheds its backlog only");
process.exit(failures ? 1 : 0);
