/* Rebuild puzzles/index.json, puzzles/idx/ and the per-puzzle .js shims,
   for the node harnesses.

   All of them are generated from the puzzles/<series>/<year>/<id>.json sources and none are
   committed, so a fresh clone has none and a working tree has whatever the last
   rebuild left. Anything that reads one calls this first:

     require("./reindex").reindex();

   One call per process, however many times it is asked: tools/smoke_test.js
   boots the app many times, nothing in a test process writes puzzle files, and
   the rebuild is python reading every puzzle file.

   Across processes (tools/fake_dom.js, tests/test_push_hold.js, and CI's build
   step before any test starts) the work is skipped when the output is already
   newer than everything it is derived from — see staleReason() — which is the
   ordinary state of both a developer's tree and a CI job whose build step has
   already run.

   It shells out to the same code path the site's build uses
   (tools/fetch_puzzle.py --reindex) rather than reimplementing the manifest
   here. A second implementation is a second answer to what a puzzle's content
   hash and difficulty rating are, and the browser only ever sees the first. */
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const pp = require("./puzzle_paths");

const ROOT = path.join(__dirname, "..");
const PUZZLES = path.join(ROOT, "puzzles");
let built = false;

// One pass over the puzzle sources (puzzles/<series>/<year>/<id>.json) and the
// flat puzzles/<id>.js shims: the newest source mtime, the sources' ids, and
// the ids that have a shim. Stats rather than a content hash on
// purpose — hashing the inputs means reading the whole corpus, which is most of what the
// rebuild costs in the first place, and a stat is what tells us whether reading
// them could possibly change the answer.
function scanPuzzles() {
  const files = pp.puzzleFiles(PUZZLES);
  const js = new Set(fs.readdirSync(PUZZLES).filter((n) => n.endsWith(".js")).map((n) => n.slice(0, -3)));
  let at = 0;
  for (const f of files) {
    const m = fs.statSync(f).mtimeMs;
    if (m > at) at = m;
  }
  return { ids: files.map((f) => path.basename(f, ".json")), at, js };
}

// Newest mtime among the entries of `dir` whose name `keep` accepts.
function newest(dir, keep) {
  let at = 0;
  for (const name of fs.readdirSync(dir)) {
    if (keep(name)) {
      const m = fs.statSync(path.join(dir, name)).mtimeMs;
      if (m > at) at = m;
    }
  }
  return at;
}

// CI's runs of many scripts after one index build (tools/run_scripts.py, tools/smoke_run.js) ask staleReason() once,
// when the index is there, and hand every script the answer as the times of the very files it was asked of:
// ~1.5 CPU s in each of ~40 processes went on listing and stat-ing the same ~220,000 files. An index written
// since has other times and is asked about again. What a script leaves changed in the tree is run_scripts.py's
// own check, at the end.
const CHECKED = "CT_INDEX_CHECKED";
const writtenAt = () => ["index.json", "idx/head-live.json"].map((f) => {
  try { return fs.statSync(path.join(PUZZLES, f)).mtimeMs; } catch (e) { return 0; }
});
// For the environment of the scripts to come: {} when the index is stale, and each then says so itself. `must`, for
// a caller that has just built it: stale is an error then, since every script would build it again beside the others.
function checked({ must = false } = {}) {
  const why = staleReason();
  if (why === null) return { [CHECKED]: writtenAt().join() };
  if (must) throw new Error(`the index just built reads as stale: ${why}`);
  return {};
}

/* Is the index on disk already the index this rebuild would write?

   True only when every input is OLDER than the output, which is what makes the
   check conservative in the one direction that matters: anything it cannot
   account for — a missing file, an unreadable directory, a clock that went
   backwards — reads as stale and pays for a rebuild. A wrong "stale" is
   slow; a wrong "current" is a test suite reading yesterday's corpus.

   The inputs are the puzzle sources, and the code that turns them into a
   manifest: fetch_puzzle.py itself, difficulty.py and the lexicon it scores
   against, series.py. Named by directory rather than by file, so a new module
   under tools/ is covered by existing here rather than by being added to a
   list somebody forgets.

   Mtimes alone cannot see a DELETED puzzle — removing a file leaves every
   survivor older than the index that still lists it — so the count in the
   manifest is held against the count of sources on disk as well.

   A book's copy of a held newspaper puzzle (renamed_ids.without_copies) is a
   source the index serves at the newspaper's id: it is in the manifest as one
   of its `reprints` rows, and has no shim and no place in the count.

   The shims are checked for EXISTENCE, one per source, and never counted:
   the reindex does not prune shims, so a tree that has had puzzles deleted carries
   orphan .js files forever and a count would read as stale on every run —
   which is a rebuild that cannot fix what it is reacting to. A checkout with
   the manifest but not the shims cannot load a puzzle, and that is what this
   catches. */
function staleReason({ shims = true } = {}) {
  const out = writtenAt();
  const builtAt = Math.min(out[0], out[1]);
  if (!builtAt) return "puzzles/index.json or puzzles/idx/head-live.json is missing";
  if (process.env[CHECKED] === out.join()) return null;

  try {
    const src = scanPuzzles();
    if (src.at > builtAt) return `a puzzle source is newer than the index by ${((src.at - builtAt) / 1000).toFixed(1)}s`;

    for (const [dir, keep] of [[path.join(ROOT, "tools"), (f) => f.endsWith(".py")],
                               [path.join(ROOT, "tools", "data"), () => true]]) {
      const at = newest(dir, keep);
      if (at > builtAt) return `a file in ${path.relative(ROOT, dir)} is newer than the index by ${((at - builtAt) / 1000).toFixed(1)}s`;
    }

    const manifest = JSON.parse(fs.readFileSync(path.join(PUZZLES, "index.json"), "utf8"));
    if (!Array.isArray(manifest.puzzles)) return "the manifest lists no puzzles";
    // Every source is in the manifest, listed or "unlisted" (a puzzle the
    // reader does not browse to), so both count: with only the listed ones
    // the tree never reads as current and every boot rebuilt it.
    const listed = new Set([...manifest.puzzles, ...(manifest.unlisted || [])].map((p) => p.id));
    const reprints = new Set((manifest.reprints || []).map((r) => r.id));
    const served = src.ids.filter((id) => listed.has(id) || !reprints.has(id));
    if (listed.size !== served.length)
      return `the manifest holds ${listed.size} puzzles and ${served.length} sources exist`;
    const bare = shims && served.find((id) => !src.js.has(id));
    return bare ? `a puzzle has no shim: ${bare}` : null;
  } catch (e) { return `unreadable (${e.message})`; }   // anything unreadable is a tree to rebuild
}

// puzzles/shims.lazy: the last --reindex-from-deploy made only the shims that
// were missing or of a changed puzzle, and did not check the rest against
// their rows (a change to what every shim holds would have rewritten ~100k).
// The index is right then, but a shim may be an older one. A harness that
// reads shims must not use one unchecked: reindex() brings them all up, and
// scoped() writes those of its puzzles (fetch_puzzle.py --write-shims).
const shimsUnchecked = () => fs.existsSync(path.join(PUZZLES, "shims.lazy"));

// A checkout with no puzzles/ at all (the fast test tier's) has no corpus to
// index. Rebuilding would make one that lists nothing, and every harness that
// booted on it would pass against an empty site; say so instead.
function requireCorpus() {
  if (!fs.existsSync(PUZZLES)) throw new Error(`${PUZZLES} does not exist: this checkout has no puzzle corpus`);
}

// CI (tools/run_scripts.py --build) runs scripts while the index builds beside them. A rebuild
// here would be a second whole-corpus build on the same cores and the same row store: 26 scripts did that on 12-04, each until its 600s limit. So the script fails at once,
// and runs again when the index is there.
function refuseWhileBuilding(why) {
  if (process.env.CT_INDEX_BUILDING)
    throw new Error(`the index is being built beside this script, or this runner builds none (${why}): list the script in tests/needs_index.txt`);
}

function reindex() {
  if (built) return;
  built = true;
  requireCorpus();
  const why = staleReason() || (shimsUnchecked() ? "the shims were not all checked against the deploy's rows" : null);
  if (why === null) return;
  refuseWhileBuilding(why);
  // Said where the test output is: a rebuild is ~25s of every boot that pays it.
  // (Written to the stream, not console.error: a test that counts console errors
  // must not read a rebuild as one.)
  process.stderr.write(`reindex: rebuilding: ${why}\n`);
  // stdout swallowed (one "indexed N puzzle(s)" line nobody reads), stderr kept:
  // a python that is missing or a rebuild that fails must say so where the test
  // output is, not silently leave a stale index behind.
  // CI makes every row (free minutes); a local tree starts from the deploy's
  // index, since a plain --reindex is refused there (a ~2000 CPU-s cold scan).
  const mode = process.env.GITHUB_ACTIONS ? ["--reindex"] : ["--reindex-from-deploy", "--with-shims"];
  execFileSync("python3", [path.join(ROOT, "tools", "fetch_puzzle.py"), ...mode],
    { cwd: ROOT, stdio: ["ignore", "ignore", "inherit"] });
}

// The index for just these puzzle ids, for a tool that boots the app on a few:
// fetch_puzzle.py --reindex with CT_REINDEX_IDS, which writes their shims and an
// index listing only them. Always rebuilt (cheap), and it counts as this
// process's reindex, so a later boot() does not start the full rebuild. The
// next full reindex() sees the count mismatch and replaces it.
//
// Not when the full index is already current: it lists every id, so there is
// nothing to save, and overwriting it with a few would hand every other reader
// of puzzles/index.json a corpus of a few puzzles. In CI that is a smoke slice
// booting beside test_ctc_hintcheck (shards run their PARALLEL items beside the
// serial ones): its late boots found only times-28739 and listener-111 was "not
// loaded".
function scoped(ids) {
  built = true;
  requireCorpus();
  // A job's tree keeps no shims between runs (tools/nightly_worktree.sh), so a
  // missing one does not make the index stale: write these puzzles' own.
  if (staleReason({ shims: false }) === null) {
    if (shimsUnchecked() || !ids.every((id) => fs.existsSync(path.join(PUZZLES, `${id}.js`)))) {
      refuseWhileBuilding("their shims are written beside the index");
      execFileSync("python3", [path.join(ROOT, "tools", "fetch_puzzle.py"), "--write-shims", ...ids],
        { cwd: ROOT, stdio: ["ignore", "ignore", "inherit"] });
    }
    return;
  }
  refuseWhileBuilding("an index of a few puzzles would overwrite it");
  execFileSync("python3", [path.join(ROOT, "tools", "fetch_puzzle.py"), "--reindex"],
    { cwd: ROOT, stdio: ["ignore", "ignore", "inherit"],
      env: Object.assign({}, process.env, { CT_REINDEX_IDS: ids.join(",") }) });
}

module.exports = { reindex, scoped, checked };
