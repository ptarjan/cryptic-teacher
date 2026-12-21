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
  "tests/test_file_archive_org_puzzles.py": 147,
  "tests/test_reconstruct_grid.py": 133,
  "tests/test_edition_queue.py 3/5": 123,
  "tests/test_acquire_book.py": 117,
  "tests/test_edition_queue.py 2/5": 108,
  "tests/test_edition_queue.py 4/5": 100,
  "tests/test_validate_scope.py": 83,
  "tests/test_edition_queue.py 0/5": 77,
  "tests/test_edition_queue.py 1/5": 77,
  "tests/test_repair_fetched.py": 75,
  "tests/test_formula_math.js": 74,
  "tests/test_file_trove_puzzles.sh": 72,
  "tests/test_prereset_pool.sh": 71,
  "tests/test_puzzle_invariants.py": 71,
  "tests/test_blog_clues_only.py": 68,
  "tests/test_paper_mode.js": 67,
  "tests/test_shim_format.py": 63,
  "tests/test_clues_only.py": 62,
  "tests/test_source_answer_wrong.py": 60,
  "tests/test_failed_inputs.sh": 57,
  "tests/test_letter_facts.sh": 53,
  "tests/test_plan_parallel.py": 37,
  "tests/test_reframed_grid.py": 37,
  "tests/test_blog_facts.sh": 36,
  "tests/test_corpus_queue.py": 36,
  "tests/test_empty_keys.py": 33,
  "tests/test_annotate_disclosure.py": 31,
  "tests/test_durable.sh": 30,
  "tests/test_no_media_scans.py": 27,
  "tests/test_page_cache.py": 26,
  "tests/test_shim_annotated_stamp.py": 25,
  "tests/test_hidden_function.py": 30,
  "tests/test_phone_scroll.js": 29,
  "tests/test_offline_library.js": 28,
  "tests/test_hint_ledger.js": 27,
  "tests/test_free_elimination_blocks.js": 26,
  "tests/test_og_alt_from_puzzle.py": 24,
  "tests/test_scan_queue.py": 24,
  "tests/test_ocr_remote.py": 21,
  "tests/test_cited_cut.py": 20,
};
const DEFAULT_COST = 3;

// The scripts whose slices (tests/_slices.py) are dealt out one by one, as "<script> <i>/<n>": side by
// side on one runner the queue's five were 160 s of a shard, each waiting for the others' cores.
// Any other sliced script starts its own slices.
const SLICED = { "tests/test_edition_queue.py": 5 };
const deal = (files) => files.flatMap((f) => (SLICED[f]
  ? Array.from({ length: SLICED[f] }, (_, i) => `${f} ${i}/${SLICED[f]}`) : [f]));

const cost = (f) => COST[f] || (COST[f.split(" ")[0]] || 0) / 2 || DEFAULT_COST;

// `load`: what each shard already carries.
function shards(files, count, load = []) {
  const bins = Array.from({ length: count }, (_, i) => ({ cost: load[i] || 0, files: [] }));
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

// The two parts of tests.yml's shards. The late one is dealt first, since those scripts wait for the
// index and end last; the early ones then level the shards.
function parts(files, count) {
  const set = lateSet();
  const late = shards(deal(files.filter((f) => set.has(f))), count);
  const load = late.map((s) => s.reduce((sum, f) => sum + cost(f), 0));
  return { late, early: shards(deal(files.filter((f) => !set.has(f))), count, load) };
}

module.exports = { shards, parts, lateSet, SLICED };

if (require.main === module) {
  const [index, count] = process.argv.slice(2).map(Number);
  if (!Number.isInteger(index) || !Number.isInteger(count) || index < 0 || index >= count) {
    console.error(`usage: node ${process.argv[1]} <shard-index> <shard-count>`);
    process.exit(2);
  }
  const fs = require("fs");
  const files = fs.readFileSync(0, "utf8").split("\n").map((l) => l.trim()).filter(Boolean);
  if (!files.length) {
    // A job that silently runs nothing reports success. Say so instead.
    console.error("ci_shards: no test files on stdin: the globs matched nothing");
    process.exit(2);
  }
  // `early` or `late` as a third argument: only the scripts off, or on, tests/needs_index.txt.
  const part = process.argv[4];
  if (part && part !== "early" && part !== "late") { console.error("ci_shards: the part is early or late"); process.exit(2); }
  const mine = (part ? parts(files, count)[part] : shards(deal(files), count))[index];
  if (mine.length) console.log(mine.join("\n"));
}
