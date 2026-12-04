/* Splits a list of test scripts across parallel jobs.

   Every job feeds it the SAME list and asks for one shard of it. The split is a
   pure function of that list, so the jobs agree without talking to each other:
   every file lands in exactly one shard (tests/test_ci_coverage.js checks it).

   Balance is by cost, not by count: heaviest first, each to the lightest shard
   so far. A script missing from COST is taken as light, and a stale entry costs
   balance and nothing else. A shard's list is heaviest first, the order
   tools/run_scripts.py starts them in.

   Usage: printf '%s\n' tests/test_a.sh ... | node tools/ci_shards.js <i> <n> */
"use strict";

// Runner seconds of the slow scripts. Written by tools/ci_costs.py from a run's
// log, never by hand. Re-measure when a shard drifts from its siblings.
const COST = {
  "tests/test_edition_queue.py": 240,
  "tests/test_scan_queue.py": 154,
  "tests/test_file_archive_org_puzzles.py": 136,
  "tests/test_repair_fetched.py": 119,
  "tests/test_file_trove_puzzles.sh": 110,
  "tests/test_formula_math.js": 107,
  "tests/test_reconstruct_grid.py": 77,
  "tests/test_prereset_pool.sh": 75,
  "tests/test_puzzle_invariants.py": 67,
  "tests/test_paper_mode.js": 66,
  "tests/test_source_answer_wrong.py": 65,
  "tests/test_failed_inputs.sh": 57,
  "tests/test_acquire_book.py": 52,
  "tests/test_shim_annotated_stamp.py": 50,
  "tests/test_validate_scope.py": 46,
  "tests/test_blog_clues_only.py": 43,
  "tests/test_letter_facts.sh": 43,
  "tests/test_corpus_queue.py": 36,
  "tests/test_no_media_scans.py": 35,
  "tests/test_shim_format.py": 35,
  "tests/test_clues_only.py": 33,
  "tests/test_durable.sh": 30,
  "tests/test_hint_ledger.js": 26,
  "tests/test_times_grids.py": 25,
  "tests/test_blog_facts.sh": 24,
  "tests/test_page_cache.py": 24,
  "tests/test_shape_queue.py": 24,
  "tests/test_free_elimination_blocks.js": 21,
  "tests/test_row_cache.py": 21,
  "tests/test_solve_feedback.py": 20,
};
const DEFAULT_COST = 3;

function shards(files, count) {
  const cost = (f) => COST[f] || DEFAULT_COST;
  const bins = Array.from({ length: count }, () => ({ cost: 0, files: [] }));
  for (const f of [...files].sort((a, b) => cost(b) - cost(a) || (a < b ? -1 : 1))) {
    const bin = bins.reduce((least, b) => (b.cost < least.cost ? b : least));
    bin.cost += cost(f);
    bin.files.push(f);
  }
  return bins.map((b) => b.files);
}

// The scripts that read what the index step builds: run after it, the rest beside it.
function lateSet() {
  const text = require("fs").readFileSync(require("path").join(__dirname, "..", "tests", "needs_index.txt"), "utf8");
  return new Set(text.split("\n").map((l) => l.trim()).filter((l) => l && !l.startsWith("#")));
}

module.exports = { shards, lateSet };

if (require.main === module) {
  const [index, count] = process.argv.slice(2).map(Number);
  if (!Number.isInteger(index) || !Number.isInteger(count) || index < 0 || index >= count) {
    console.error(`usage: node ${process.argv[1]} <shard-index> <shard-count>`);
    process.exit(2);
  }
  const fs = require("fs");
  let files = fs.readFileSync(0, "utf8").split("\n").map((l) => l.trim()).filter(Boolean);
  if (!files.length) {
    // A job that silently runs nothing reports success. Say so instead.
    console.error("ci_shards: no test files on stdin: the globs matched nothing");
    process.exit(2);
  }
  // `early` or `late` as a third argument: only the scripts off, or on, tests/needs_index.txt,
  // split by cost among themselves, so each part is balanced on its own.
  const part = process.argv[4];
  if (part) {
    if (part !== "early" && part !== "late") { console.error("ci_shards: the part is early or late"); process.exit(2); }
    const late = lateSet();
    files = files.filter((f) => late.has(f) === (part === "late"));
  }
  const mine = files.length ? shards(files, count)[index] : [];
  if (mine.length) console.log(mine.join("\n"));
}
