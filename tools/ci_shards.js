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
// log, never by hand. Re-measure when a shard drifts from its siblings. These are an Arm runner's
// (lab run 50922488435, every script on one machine); shard 0's x64 seconds are SLOW times as many.
const COST = {
  "tests/test_edition_queue.py 0/8": 79,
  "tests/test_file_archive_org_puzzles.py": 79,
  "tests/test_edition_queue.py 4/8": 75,
  "tests/test_edition_queue.py 2/8": 71,
  "tests/test_edition_queue.py 1/8": 69,
  "tests/test_edition_queue.py 6/8": 65,
  "tests/test_prereset_pool.sh": 65,
  "tests/test_paper_mode.js 2/3": 63,
  "tests/test_edition_queue.py 3/8": 55,
  "tests/test_edition_queue.py 5/8": 51,
  "tests/test_edition_queue.py 7/8": 48,
  "tests/test_reconstruct_grid.py": 48,
  "tests/test_validate_scope.py": 32,
  "tests/test_acquire_book.py": 30,
  "tests/test_file_trove_puzzles.sh 0/3": 27,
  "tests/test_letter_facts.sh": 26,
  "tests/test_reframed_grid.py": 25,
  "tests/test_puzzle_invariants.py": 23,
  "tests/test_shim_format.py": 23,
  "tests/test_clues_only.py": 20,
  "tests/test_blog_clues_only.py": 19,
  "tests/test_hint_ledger.js": 19,
  "tests/test_no_media_scans.py": 15,
  "tests/test_ocr_remote.py": 15,
  "tests/test_shim_annotated_stamp.py": 15,
  "tests/test_free_elimination_blocks.js": 14,
  "tests/test_offline_library.js": 14,
  "tests/test_page_cache.py": 14,
  "tests/test_block_confirm.js": 13,
  "tests/test_blog_facts.sh": 12,
  "tests/test_source_answer_wrong.py": 12,
  "tests/test_phone_scroll.js": 11,
  "tests/test_row_cache.py": 10,
  "tests/test_hidden_function.py": 9,
  "tests/test_og_alt_from_puzzle.py": 9,
  "tests/test_solve_feedback.py": 9,
  "tests/test_file_trove_puzzles.sh 1/3": 8,
  "tests/test_paper_mode.js 0/3": 8,
  "tests/test_plan_parallel.py": 8,
  "tests/test_push_conflict.sh": 8,
  "tests/test_scan_reread.py": 8,
};
const DEFAULT_COST = 2;

// The scripts whose slices (tests/_slices.py, .js, .sh) are dealt out one by one, as
// "<script> <i>/<n>": side by side on one runner the queue's five were 160 s of a shard, each
// waiting for the others' cores. Any other sliced script starts its own slices.
const SLICED = { "tests/test_edition_queue.py": 8, "tests/test_file_trove_puzzles.sh": 3, "tests/test_paper_mode.js": 3 };
const deal = (files) => files.flatMap((f) => (SLICED[f]
  ? Array.from({ length: SLICED[f] }, (_, i) => `${f} ${i}/${SLICED[f]}`) : [f]));

const cost = (f) => COST[f] || (COST[f.split(" ")[0]] || 0) / 2 || DEFAULT_COST;

// `load`: what each shard already carries; `slow`: how many times longer it takes than the others.
function shards(files, count, load = [], slow = []) {
  const bins = Array.from({ length: count }, (_, i) => ({ cost: load[i] || 0, slow: slow[i] || 1, files: [] }));
  for (const f of [...files].sort((a, b) => cost(b) - cost(a) || (a < b ? -1 : 1))) {
    const after = (b) => b.cost + cost(f) * b.slow;
    const bin = bins.reduce((least, b) => (after(b) < after(least) ? b : least));
    bin.cost = after(bin);
    bin.files.push(f);
  }
  return bins.map((b) => b.files);
}

// The scripts that read what the index step builds: run after it, the rest beside it.
function lateSet() {
  const text = require("fs").readFileSync(require("path").join(__dirname, "..", "tests", "needs_index.txt"), "utf8");
  return new Set(text.split("\n").map((l) => l.trim()).filter((l) => l && !l.startsWith("#")));
}

// The scripts that read the index all go to the first LATE_SHARDS shards, the only ones that build it:
// unpacking the shims and building it took each of ten runners about a minute of its cores and disk,
// beside the scripts, for a fifth of the scripts' work.
const LATE_SHARDS = 3;
const INDEX_COST = 60;   // script seconds the index build costs a shard

// The scripts that drive a real Chrome (tools/mobile_browser.js). The Arm runners have none, so these
// go to shard 0, the one tests.yml keeps on an x64 runner; its scripts take SLOW times as long (3,500 script seconds a run, against 1,590).
const CHROME = new Set(["tests/test_offline_library.js", "tests/test_phone_scroll.js"]);
const SLOW = [2.2];
const SLOW_INDEX = Array.from({ length: LATE_SHARDS }, (_, i) => INDEX_COST * (SLOW[i] || 1));

// The two parts of tests.yml's shards. The late one is dealt first, since those scripts wait for the
// index and end last; the early ones then level the shards.
function parts(files, count) {
  const set = lateSet();
  const sum = (list, i) => list.reduce((all, f) => all + cost(f), 0) * (SLOW[i] || 1);
  const chrome = deal(files.filter((f) => CHROME.has(f)));
  const late = shards(deal(files.filter((f) => set.has(f) && !CHROME.has(f))), Math.min(LATE_SHARDS, count),
    SLOW_INDEX.map((x, i) => x + (i ? 0 : sum(chrome, 0))), SLOW);
  late[0].unshift(...chrome);
  while (late.length < count) late.push([]);
  const load = late.map((s, i) => (s.length ? SLOW_INDEX[i] : 0) + sum(s, i));
  return { late, early: shards(deal(files.filter((f) => !set.has(f) && !CHROME.has(f))), count, load, SLOW) };
}

module.exports = { shards, parts, lateSet, SLICED, LATE_SHARDS, CHROME };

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
