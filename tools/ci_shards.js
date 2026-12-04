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
  // Run 47351170133 (4 scripts at once on a runner); edition_queue is three slices side by side
  // (tests/_slices.py), archive_org after its corpus readers were stubbed (estimates, re-measure).
  "tests/test_edition_queue.py": 180,
  "tests/test_file_archive_org_puzzles.py": 120,
  "tests/test_formula_math.js": 123,
  "tests/test_reconstruct_grid.py": 143,
  "tests/test_repair_fetched.py": 139,
  "tests/test_source_answer_wrong.py": 122,
  "tests/test_scan_queue.py": 118,
  "tests/test_solve_queue_clues.sh": 106,
  "tests/test_file_trove_puzzles.sh": 74,
  "tests/test_acquire_book.py": 58,
  "tests/test_no_media_scans.py": 85,
  "tests/test_row_cache.py": 75,
  "tests/test_validate_scope.py": 71,
  "tests/test_paper_mode.js": 68,
  "tests/test_prereset_pool.sh": 66,
  "tests/test_ft_lattice.py": 62,
  "tests/test_puzzle_style.py": 61,
  "tests/test_scan_reread.py": 59,
  "tests/test_shim_annotated_stamp.py": 58,
  "tests/test_blog_clues_only.py": 57,
  "tests/test_clues_only.py": 57,
  "tests/test_gale_clue_dated.py": 52,
  "tests/test_letter_facts.sh": 51,
  "tests/test_puzzle_invariants.py": 44,
  "tests/test_shim_format.py": 43,
  "tests/test_indy_titled.py": 42,
  "tests/test_coverage.py": 36,
  "tests/test_corpus_queue.py": 36,
  "tests/test_failed_inputs.sh": 34,
  "tests/test_puzzle_rows.sh": 33,
  "tests/test_durable.sh": 32,
  "tests/test_blog_facts.sh": 29,
  "tests/test_ft_sol_title.py": 28,
  "tests/test_free_elimination_blocks.js": 28,
  "tests/test_hint_ledger.js": 28,
  "tests/test_page_cache.py": 24,
  "tests/test_solve_feedback.py": 24,
  "tests/test_gale_inbox.py": 23,
  "tests/test_vlm_reader.py": 23,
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

module.exports = { shards };

if (require.main === module) {
  const [index, count] = process.argv.slice(2).map(Number);
  if (!Number.isInteger(index) || !Number.isInteger(count) || index < 0 || index >= count) {
    console.error(`usage: node ${process.argv[1]} <shard-index> <shard-count>`);
    process.exit(2);
  }
  const files = require("fs").readFileSync(0, "utf8").split("\n").map((l) => l.trim()).filter(Boolean);
  if (!files.length) {
    // A job that silently runs nothing reports success. Say so instead.
    console.error("ci_shards: no test files on stdin: the globs matched nothing");
    process.exit(2);
  }
  console.log(shards(files, count)[index].join("\n"));
}
