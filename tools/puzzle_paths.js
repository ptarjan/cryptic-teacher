/* Where a puzzle's file lives, for node: puzzles/<series>/<year>/<id>.json.

   The same rule as tools/puzzle_paths.py, which owns it and documents it: the
   series from the id, the year of the puzzle's `date` (YYYY-MM-DD) or a book puzzle's
   `year`, `undated` when it holds neither. The browser never reads these
   files — it loads the flat puzzles/<id>.js shims — so only harnesses that
   read the sources need this. */
const fs = require("fs");
const path = require("path");

const ROOT = path.join(__dirname, "..");
const PUZZLE_DIR = path.join(ROOT, "puzzles");
const UNDATED = "undated";
// The id shape puzzle_files() globs for: <series>-<number>.json.
const PUZZLE_FILE = /^[a-z0-9]+-\d[^/]*\.json$/;

function yearFolder(puzzle) {
  if (puzzle.year !== undefined) return String(puzzle.year);
  if (puzzle.date === undefined) return UNDATED;
  return puzzle.date.slice(0, 4);
}

function seriesFolder(id) {
  const m = /^([a-z0-9]+)-/.exec(String(id));
  if (!m) throw new Error(`${id} is not a namespaced puzzle id (<series>-<number>)`);
  return m[1];
}

function fileFor(puzzle, dir = PUZZLE_DIR) {
  return path.join(dir, seriesFolder(puzzle.id), yearFolder(puzzle), `${puzzle.id}.json`);
}

function dirs(d) {
  try {
    return fs.readdirSync(d, { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name);
  } catch (err) {
    if (err.code === "ENOENT") return [];
    throw err;
  }
}

// Every puzzle source file, absolute, sorted by id.
function puzzleFiles(dir = PUZZLE_DIR) {
  // A checkout without puzzles/ (the fast test tier's) is an error, not an empty
  // corpus: a sweep of nothing would pass without having swept anything.
  if (dir === PUZZLE_DIR && !fs.existsSync(dir)) throw new Error(`${dir} does not exist: this checkout has no puzzle corpus`);
  const out = [];
  for (const series of dirs(dir)) {
    for (const year of dirs(path.join(dir, series))) {
      const y = path.join(dir, series, year);
      for (const name of fs.readdirSync(y)) if (PUZZLE_FILE.test(name)) out.push(path.join(y, name));
    }
  }
  return out.sort((a, b) => path.basename(a).localeCompare(path.basename(b)));
}

// The `items` (puzzle ids, or files through `idOf`) the index of `manifest` (puzzles/index.json, parsed) serves at
// their own id, so the ones with a shim. Left out is a book's copy of a held newspaper puzzle
// (renamed_ids.without_copies): its file is kept, but it is only a `reprints` row, served at the newspaper's id.
// A sweep of the corpus's shim forms reads these and no others.
function served(items, manifest, idOf = (item) => item) {
  const listed = new Set([...manifest.puzzles, ...(manifest.unlisted || [])].map((p) => p.id));
  const reprints = new Set((manifest.reprints || []).map((r) => r.id));
  return items.filter((item) => listed.has(idOf(item)) || !reprints.has(idOf(item)));
}

// The file holding puzzle `id`, or null.
function find(id, dir = PUZZLE_DIR) {
  const s = path.join(dir, seriesFolder(id));
  const hits = dirs(s).map((y) => path.join(s, y, `${id}.json`)).filter((f) => fs.existsSync(f));
  if (hits.length > 1) throw new Error(`${id} is filed twice: ${hits.join(", ")}`);
  return hits[0] || null;
}

// The puzzle in `file` as the browser reads it: the generated shim
// (puzzles/<id>.js, built by shims.browser_puzzle), where the file's
// name, series, type, answer, indicators, linkWords, blocks and assembly are
// derived (annotation.view_puzzle). A node tool that reads those fields reads
// them from here, never from the source JSON, which stores none of them. A
// file with no shim is an error (run python3 tools/fetch_puzzle.py --reindex).
function readView(file, dir = PUZZLE_DIR) {
  const raw = JSON.parse(fs.readFileSync(file, "utf8"));
  const shim = path.join(dir, `${path.basename(file, ".json")}.js`);
  if (!fs.existsSync(shim)) {
    throw new Error(`${file} has no shim ${shim}: run python3 tools/fetch_puzzle.py --reindex`);
  }
  const window = {};
  new Function("window", fs.readFileSync(shim, "utf8"))(window);
  return window.CRYPTIC_PUZZLES[raw.id];
}

module.exports = { PUZZLE_DIR, UNDATED, yearFolder, fileFor, puzzleFiles, served, find, readView };
