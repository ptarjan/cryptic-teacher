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
// with six scripts at a time (the medians of
// runs 51108021755 and 51109192962); shard 0's x64 seconds are SLOW times as many, and are divided by that here.
const COST = {
  "tests/test_file_archive_org_puzzles.py": 58,
  "tests/test_failed_inputs.sh": 57,
  "tests/test_edition_queue.py 5/8": 50,
  "tests/test_push_conflict.sh": 50,
  "tests/test_edition_queue.py 1/8": 47,
  "tests/test_edition_queue.py 6/8": 46,
  "tests/test_file_trove_puzzles.sh 0/3": 46,
  "tests/test_edition_queue.py 0/8": 45,
  "tests/test_edition_queue.py 4/8": 44,
  "tests/test_puzzle_invariants.py": 44,
  "tests/test_edition_queue.py 7/8": 43,
  "tests/test_shim_annotated_stamp.py": 43,
  "tests/test_edition_queue.py 3/8": 42,
  "tests/test_letter_facts.sh": 41,
  "tests/test_edition_queue.py 2/8": 40,
  "tests/test_json_merge.sh": 40,
  "tests/test_shim_format.py": 40,
  "tests/test_prereset_pool.sh 0/3": 36,
  "tests/test_corpus_queue.py": 35,
  "tests/test_no_media_scans.py": 35,
  "tests/test_validate_scope.py": 32,
  "tests/test_block_confirm.js": 31,
  "tests/test_prereset_pool.sh 1/3": 30,
  "tests/test_source_answer_wrong.py": 30,
  "tests/test_blog_facts.sh": 26,
  "tests/test_scan_queue.py": 26,
  "tests/test_repair_fetched.py": 25,
  "tests/test_durable.sh": 24,
  "tests/test_reframed_grid.py": 24,
  "tests/test_ocr_remote.py": 22,
  "tests/test_progress.py": 22,
  "tests/test_empty_keys.py": 21,
  "tests/test_page_cache.py": 21,
  "tests/test_code_facts.py": 20,
  "tests/test_hint_ledger.js": 20,
  "tests/test_own_rows.sh": 20,
  "tests/test_plan_parallel.py": 20,
  "tests/test_row_cache.py": 20,
  "tests/test_reconstruct_grid.py": 19,
  "tests/test_unit_queue.sh": 19,
  "tests/test_free_elimination_blocks.js": 18,
  "tests/test_scan_keys.py": 18,
  "tests/test_scan_reread.py": 18,
  "tests/test_alert_claimed.sh": 17,
  "tests/test_puzzle_integrity.py": 17,
  "tests/test_file_trove_puzzles.sh 1/3": 15,
  "tests/test_file_trove_puzzles.sh 2/3": 14,
  "tests/test_gale_inbox.py": 14,
  "tests/test_nation_hyphen_title.py": 14,
  "tests/test_solve_queue_clues.sh": 14,
  "tests/test_times_grids.py": 14,
  "tests/test_vlm_reader.py": 14,
  "tests/test_gale_clue_dated.py": 13,
  "tests/test_phone_scroll.js": 13,
  "tests/test_puzzle_worker.sh": 13,
  "tests/test_file_gale_listener.py": 12,
  "tests/test_push_puzzle_commit.sh": 12,
  "tests/test_annotate_disclosure.py": 11,
  "tests/test_picture_near.py": 11,
  "tests/test_run_scripts.py": 11,
  "tests/test_annotate_filed_rows.py": 10,
  "tests/test_discard_clue_rows.sh": 10,
  "tests/test_ocr_vote_checks.py": 10,
  "tests/test_offline_library.js": 10,
  "tests/test_shape_queue.py": 10,
  "tests/test_view_digest.py": 10,
  "tests/test_ft_puzzles.py": 9,
  "tests/test_unclued_squares.js": 9,
  "tests/test_cited_cut.py": 8,
  "tests/test_desktop_hosts.py": 8,
  "tests/test_formula_math.js": 8,
  "tests/test_ft_sol_djvu.py": 8,
  "tests/test_hidden_function.py": 8,
  "tests/test_indy_titled.py": 8,
  "tests/test_nightly_worktree.sh": 8,
  "tests/test_og_alt_from_puzzle.py": 8,
  "tests/test_prereset_pool.sh 2/3": 8,
  "tests/test_share_url.js": 8,
  "tests/test_sw_shell_recovery.js": 8,
  "tests/test_unverified_note.js": 8,
  "tests/test_alt_windows_any_paper.py": 6,
  "tests/test_bg_job.sh": 6,
  "tests/test_clues_only.py": 6,
  "tests/test_frozen_usage.py": 6,
  "tests/test_ft_lattice.py": 6,
  "tests/test_gale_mephisto_read.py": 6,
  "tests/test_indy_sol_day.py": 6,
  "tests/test_ocr_text_central.py": 6,
  "tests/test_own_lattice.py": 6,
  "tests/test_paper_mode.js 0/3": 6,
  "tests/test_paper_mode.js 2/3": 6,
  "tests/test_plan_fork_locks.py": 6,
  "tests/test_push_batch.sh": 6,
  "tests/test_puzzle_rows.sh": 6,
  "tests/test_reindex_changed.py": 6,
  "tests/test_reprints.js": 6,
  "tests/test_save_grid.js": 6,
  "tests/test_validate_speed.py": 6,
  "tests/test_vote_speed_same.py": 6,
  "tests/test_acquire_book.py": 5,
  "tests/test_anagram_line.js": 5,
  "tests/test_annotate_withheld.py": 5,
  "tests/test_ctc_hintcheck.py": 5,
  "tests/test_formula_hint.js": 5,
  "tests/test_ft_sol_title.py": 5,
  "tests/test_parse_timesforthetimes.sh": 5,
  "tests/test_prereset_plan.sh": 5,
  "tests/test_coverage.py": 4,
  "tests/test_gale_fetch.py": 4,
  "tests/test_grid_halfturn.py": 4,
  "tests/test_grow_saturated.py": 4,
  "tests/test_indy_number_gutter.py": 4,
  "tests/test_listener_grid.py": 4,
  "tests/test_og_card_key.py": 4,
  "tests/test_pieces_economy.js": 4,
  "tests/test_plan_off_samba.py": 4,
  "tests/test_prereset_watch.sh": 4,
  "tests/test_print_beside.py": 4,
  "tests/test_printed_second_looks.py": 4,
  "tests/test_provenance.py": 4,
  "tests/test_puzzle_format.py": 4,
  "tests/test_read_caches.py": 4,
  "tests/test_read_words_planes.py": 4,
  "tests/test_recheck_withheld.py": 4,
  "tests/test_relay.py": 4,
  "tests/test_showcase.py": 4,
  "tests/test_sol_over_number.py": 4,
  "tests/test_sub_bands.py": 4,
  "tests/test_validate_shard.py": 4,
};
const DEFAULT_COST = 0.7;   // the mean of the 411 scripts with no row on run 50934315167's Arm shards (at 2, shards with many of them ended early)

// The scripts whose slices (tests/_slices.py, .js, .sh) are dealt out one by one, as
// "<script> <i>/<n>": side by side on one runner the queue's five were 160 s of a shard, each
// waiting for the others' cores. Any other sliced script starts its own slices.
const SLICED = { "tests/test_edition_queue.py": 8, "tests/test_file_trove_puzzles.sh": 3, "tests/test_prereset_pool.sh": 3, "tests/test_paper_mode.js": 3 };
const deal = (files) => files.flatMap((f) => (SLICED[f]
  ? Array.from({ length: SLICED[f] }, (_, i) => `${f} ${i}/${SLICED[f]}`) : [f]));

const cost = (f) => COST[f] || (COST[f.split(" ")[0]] || 0) / 2 || DEFAULT_COST;

// `load`: what each shard already carries; `slow`: how many times longer it takes than the others.
function shards(files, count, load = [], slow = []) {
  const bins = Array.from({ length: count }, (_, i) => ({ i, cost: load[i] || 0, slow: slow[i] || 1, files: [] }));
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
const LATE_SHARDS = 4;
// Script seconds the index build costs a shard, its waiting too: 5.8 script seconds go by in each second of a
// shard that builds none (six at a time), so this is its seconds times that, less its scripts' (run
// 51108021755: 156 and 112 on two Arm shards, 180 on shard 0's x64). With fewer LATE_SHARDS this price leaves
// them no early script, which tests/test_ci_coverage.js refuses.
const INDEX_COST = [180, 134];

// The scripts that drive a real Chrome (tools/mobile_browser.js). The Arm runners have none, so these
// go to shard 0, the one tests.yml keeps on an x64 runner; its scripts take SLOW times as long, four at a time on either.
const CHROME = new Set(["tests/test_offline_library.js", "tests/test_phone_scroll.js"]);
const SLOW = [1.6];
const SLOW_INDEX = Array.from({ length: LATE_SHARDS }, (_, i) => INDEX_COST[i ? 1 : 0]);

// The two parts of tests.yml's shards. The late one is dealt first, since those scripts wait for the
// index and end last; the early ones then level the shards.
function parts(files, count) {
  const set = lateSet();
  const sum = (list, i) => list.reduce((all, f) => all + cost(f), 0) * (SLOW[i] || 1);
  const chrome = deal(files.filter((f) => CHROME.has(f)));
  const builders = Math.min(LATE_SHARDS, count);
  const late = shards(deal(files.filter((f) => set.has(f) && !CHROME.has(f))), builders,
    SLOW_INDEX.slice(0, builders).map((x, i) => x + (i ? 0 : sum(chrome, 0))), SLOW);
  late[0].unshift(...chrome);
  while (late.length < count) late.push([]);
  const load = late.map((s, i) => (s.length ? SLOW_INDEX[i] : 0) + sum(s, i));
  return { late, early: shards(deal(files.filter((f) => !set.has(f) && !CHROME.has(f))), count, load, SLOW) };
}

module.exports = { shards, parts, lateSet, SLICED, LATE_SHARDS, CHROME };

if (require.main === module) {
  const [index, count] = [Number(process.argv[2]), Number(process.argv[3])];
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
