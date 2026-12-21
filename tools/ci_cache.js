/* The smoke test's per-puzzle result cache: which puzzles a run has to check.

   A pass stands while two things are unchanged: the puzzle as the browser gets
   it (its generated shim, puzzles/<id>.js) and the code the sweep runs on it
   (codeFiles(): the smoke test, the fake DOM, the app and the data they name).
   So a push that only adds or edits puzzles owes only those, and one that
   touches a Python tool owes only the puzzles whose shim came out different.

   The cache is one JSON file, carried between runs by actions/cache:
     { done: { "<id>": [shim hash, code hash, when] }, shapes: { name: when } }
   `when` is a unix time. A puzzle is in `done` only when a run checked it and
   found nothing wrong, so one that fails is checked first by every run until it
   is fixed. tools/smoke_run.js runs the test and writes the file. */
"use strict";
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const { execFileSync } = require("child_process");

const ROOT = path.join(__dirname, "..");

// FNV-1a of the puzzle id: stable across runs and machines. The one slicing rule.
function inSlice(id, i, n) {
  let h = 2166136261;
  for (const c of String(id)) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0;
  return h % n === i;
}

/* The tracked files the smoke test's results depend on, path -> blob, read from
   the commit (a build restamps index.html in the working tree): everything
   smoke_test.js require()s, and every js, json, css or html file one of those
   names in a string, as a path from the repo root or as path.join pieces. Tests
   it shells out to run whole every time, so they key nothing. */
function codeFiles() {
  const tree = new Map();
  const listing = execFileSync("git", ["-C", ROOT, "ls-tree", "-r", "-z", "HEAD"], { encoding: "utf8", maxBuffer: 1 << 28 });
  for (const rec of listing.split("\0")) {
    const tab = rec.indexOf("\t");
    const file = rec.slice(tab + 1);
    if (tab > 0 && !/^(puzzles|tests|docs|\.github)\//.test(file)) tree.set(file, rec.slice(0, tab).split(" ")[2]);
  }
  const found = new Map();
  const queue = ["tools/smoke_test.js"];
  while (queue.length) {
    const file = queue.pop();
    // A Python or shell file is only read as text, by checks that run every time.
    if (found.has(file) || !tree.has(file) || !/\.(js|json|css|html)$/.test(file)) continue;
    found.set(file, tree.get(file));
    if (!file.endsWith(".js")) continue;
    const src = fs.readFileSync(path.join(ROOT, file), "utf8");
    for (const m of src.matchAll(/require\(\s*["'](\.[^"']+)["']\s*\)/g)) {
      const base = path.normalize(path.join(path.dirname(file), m[1]));
      queue.push(base, `${base}.js`, `${base}.json`);
    }
    for (const m of src.matchAll(/["'`]([\w./-]+\.(?:js|json|css|html))["'`]/g)) queue.push(m[1]);
    // path.join(ROOT, "a", "b"): the arguments are read up to the closing bracket, then checked
    // to be nothing but quoted names and separators (one pass each, so no nested repeat).
    for (const m of src.matchAll(/path\.join\(\s*ROOT\s*,\s*([^()]*)\)/g)) {
      const names = [...m[1].matchAll(/"([^"]+)"/g)].map((x) => x[1]);
      if (names.length && !/[^\s,]/.test(m[1].replace(/"[^"]+"/g, ""))) queue.push(names.join("/"));
    }
  }
  return found;
}

const sha = (text) => crypto.createHash("sha256").update(text).digest("hex").slice(0, 10);
let codeMemo = "";
function codeKey() {
  codeMemo = codeMemo || sha([...codeFiles()].sort().map(([f, blob]) => `${blob} ${f}\n`).join(""));
  return codeMemo;
}

/* The hash of a puzzle's shim. The index build keeps every shim's md5 beside its
   size and mtime (tools/shim_record.py); a shim that no longer matches is read. */
let record = null;
function shimHash(file) {
  const dir = path.join(ROOT, "puzzles");
  if (!record) {
    try { record = JSON.parse(fs.readFileSync(path.join(dir, "shims.md5.json"), "utf8")); } catch (e) { record = {}; }
  }
  const st = fs.statSync(path.join(dir, file));
  const known = record[file];
  if (Array.isArray(known) && known[1] === st.size && known[2] === Math.floor(st.mtimeMs / 1000)) return known[0];
  return crypto.createHash("md5").update(fs.readFileSync(path.join(dir, file))).digest("hex").slice(0, 8);
}

/* Several cache files as one: the latest pass of each puzzle, the latest sighting
   of each shape. A missing file is an empty cache. */
function readCaches(files) {
  const all = { done: {}, shapes: {} };
  for (const file of files) {
    if (!file || !fs.existsSync(file)) continue;
    const one = JSON.parse(fs.readFileSync(file, "utf8"));
    for (const [id, row] of Object.entries(one.done || {})) if (!all.done[id] || all.done[id][2] < row[2]) all.done[id] = row;
    for (const [name, when] of Object.entries(one.shapes || {})) all.shapes[name] = Math.max(all.shapes[name] || 0, when);
  }
  return all;
}

/* The puzzles ([id, shim hash]) with no standing pass, in the order a capped run
   takes them: those this push changed (`first`), then those that failed, then
   content no run has passed, then the longest since its last pass, so successive
   runs work through a code change. */
function owed(cache, puzzles, code, first = new Set()) {
  const rank = ([id, hash]) => {
    if (urgent(cache, id, first)) return first.has(id) ? -2 : -1;
    const row = cache.done[id];
    return row && row[0] === hash ? row[2] : 0;
  };
  return puzzles
    .filter(([id, hash]) => { const row = cache.done[id]; return !(row && row[0] === hash && row[1] === code); })
    .map((p, n) => [rank(p), n, p]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map((r) => r[2]);
}

/* Whether a run may not put this owed puzzle off: the push changed it, or it failed last time. */
const urgent = (cache, id, first) => first.has(id) || (cache.done[id] || [])[0] === "";

/* The puzzles of `list` (owed(), above) one run takes: `cap` of them, and past it
   what the push changed, up to four times the cap (a bulk sweep's are too many). */
const taken = (list, first, cap) => list.filter(([id], n) => n < cap || (first.has(id) && n < 4 * cap));

/* The ids in `file`, one a line: what .github/workflows/tests.yml says the push changed. */
const readIds = (file) => new Set(file && fs.existsSync(file) ? fs.readFileSync(file, "utf8").split(/\s+/).filter(Boolean) : []);

module.exports = { inSlice, codeFiles, codeKey, shimHash, readCaches, readIds, owed, taken, urgent };
