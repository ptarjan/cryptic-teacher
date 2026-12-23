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
// with six or eight scripts at a time: medians over the six pushes 412bf104e67 to 24d72f2eb00, because one runner in
// three is a third quicker than the rest (the same slice took 38 s on one and 69 on another).
const COST = {
  "tests/test_file_trove_puzzles.sh 0/3": 50,
  "tests/test_file_archive_org_puzzles.py 1/3": 45,
  "tests/test_letter_facts.sh": 45,
  "tests/test_edition_queue.py 4/8": 44,
  "tests/test_validate_scope.py 0/3": 44,
  "tests/test_light_index.py": 43,
  "tests/test_edition_queue.py 1/8": 41,
  "tests/test_edition_queue.py 6/8": 41,
  "tests/test_repair_fetched.py": 40,
  "tests/test_durable.sh": 38,
  "tests/test_edition_queue.py 7/8": 38,
  "tests/test_corpus_queue.py": 37,
  "tests/test_edition_queue.py 0/8": 37,
  "tests/test_page_cache.py": 37,
  "tests/test_prereset_pool.sh 0/3": 37,
  "tests/test_edition_queue.py 3/8": 36,
  "tests/test_nightly_worktree.sh": 36,
  "tests/test_blog_facts.sh": 35,
  "tests/test_puzzle_invariants.py 0/3": 35,
  "tests/test_push_conflict.sh": 34,
  "tests/test_code_facts.py": 33,
  "tests/test_file_archive_org_puzzles.py 0/3": 33,
  "tests/test_file_archive_org_puzzles.py 2/3": 33,
  "tests/test_edition_queue.py 2/8": 32,
  "tests/test_puzzle_invariants.py 2/3": 32,
  "tests/test_reframed_grid.py": 32,
  "tests/test_ocr_remote.py": 31,
  "tests/test_source_answer_wrong.py": 31,
  "tests/test_validate_scope.py 1/3": 31,
  "tests/test_prereset_pool.sh 1/3": 30,
  "tests/test_no_media_scans.py": 29,
  "tests/test_puzzle_invariants.py 1/3": 29,
  "tests/test_shim_format.py 1/3": 29,
  "tests/test_times_grids.py": 29,
  "tests/test_edition_queue.py 5/8": 27,
  "tests/test_progress.py": 27,
  "tests/test_row_cache.py": 27,
  "tests/test_shim_annotated_stamp.py 1/2": 26,
  "tests/test_shim_format.py 0/3": 26,
  "tests/test_solve_queue_clues.sh": 26,
  "tests/test_first_screen.js": 25,
  "tests/test_scan_queue.py": 25,
  "tests/test_shim_format.py 2/3": 25,
  "tests/test_push_puzzle_commit.sh": 23,
  "tests/test_failed_inputs.sh": 22,
  "tests/test_scan_reread.py": 22,
  "tests/test_unit_queue.sh": 22,
  "tests/test_empty_keys.py": 21,
  "tests/test_own_rows.sh": 21,
  "tests/test_og_alt_from_puzzle.py": 20,
  "tests/test_scan_keys.py": 20,
  "tests/test_file_trove_puzzles.sh 2/3": 19,
  "tests/test_puzzle_worker.sh": 19,
  "tests/test_reconstruct_grid.py": 18,
  "tests/test_shape_queue.py": 18,
  "tests/test_shim_annotated_stamp.py 0/2": 18,
  "tests/test_alert_claimed.sh": 17,
  "tests/test_gale_inbox.py": 17,
  "tests/test_hint_ledger.js": 17,
  "tests/test_file_trove_puzzles.sh 1/3": 16,
  "tests/test_annotate_filed_rows.py": 15,
  "tests/test_ocr_vote_checks.py": 15,
  "tests/test_parse_timesforthetimes.sh": 15,
  "tests/test_picture_near.py": 15,
  "tests/test_free_elimination_blocks.js": 14,
  "tests/test_phone_scroll.js": 14,
  "tests/test_puzzle_integrity.py": 14,
  "tests/test_offline_library.js": 13,
  "tests/test_discard_clue_rows.sh": 12,
  "tests/test_run_scripts.py": 12,
  "tests/test_block_confirm.js": 11,
  "tests/test_formula_math.js": 11,
  "tests/test_ft_puzzles.py": 11,
  "tests/test_gale_mephisto_read.py": 11,
  "tests/test_frozen_usage.py": 10,
  "tests/test_push_batch.sh": 10,
  "tests/test_reindex_changed.py": 10,
  "tests/test_validate_scope.py 2/3": 10,
  "tests/test_annotate_disclosure.py": 9,
  "tests/test_ctc_hintcheck.py": 9,
  "tests/test_hidden_function.py": 9,
  "tests/test_json_merge.sh": 9,
  "tests/test_plan_parallel.py": 9,
  "tests/test_validate_speed.py": 9,
  "tests/test_vlm_reader.py": 9,
  "tests/test_acquire_book.py": 8,
  "tests/test_coverage.py": 8,
  "tests/test_desktop_hosts.py": 8,
  "tests/test_ocr_text_central.py": 8,
  "tests/test_own_lattice.py": 8,
  "tests/test_paper_mode.js 2/3": 8,
  "tests/test_prereset_pool.sh 2/3": 8,
  "tests/test_prereset_watch.sh": 8,
  "tests/test_reprints.js": 8,
  "tests/test_share_url.js": 8,
  "tests/test_sw_shell_recovery.js": 8,
  "tests/test_bg_job.sh": 7,
  "tests/test_file_gale_listener.py": 7,
  "tests/test_ft_lattice.py": 7,
  "tests/test_vote_speed_same.py": 7,
  "tests/test_ci_scope.py": 6,
  "tests/test_gale_fetch.py": 6,
  "tests/test_grow_saturated.py": 6,
  "tests/test_handed_index.py": 6,
  "tests/test_listener_grid.py": 6,
  "tests/test_plan_fork_locks.py": 6,
  "tests/test_puzzle_rows.sh": 6,
  "tests/test_recheck_withheld.py": 6,
  "tests/test_source_tables_merge.sh": 6,
  "tests/test_sync_skip_published.sh": 6,
  "tests/test_unclued_squares.js": 6,
  "tests/test_view_digest.py": 6,
  "tests/test_anagram_line.js": 5,
  "tests/test_ann_normalize.py": 5,
  "tests/test_bare_initial_dictionary.py": 5,
  "tests/test_doc_pointers.py": 5,
  "tests/test_ft_sol_djvu.py": 5,
  "tests/test_gale_page_cap.py": 5,
  "tests/test_indy_titled.py": 5,
  "tests/test_paper_mode.js 0/3": 5,
  "tests/test_publish_fetched.sh": 5,
  "tests/test_puzzle_format.py": 5,
  "tests/test_resume_view.js": 5,
  "tests/test_save_grid.js": 5,
  "tests/test_worker_resume.sh": 5,
  "tests/test_annotate_partial.py": 4,
  "tests/test_book_queue.sh": 4,
  "tests/test_boot_from_head.js": 4,
  "tests/test_canberra_reprint_vote.py": 4,
  "tests/test_cited_cut.py": 4,
  "tests/test_clues_only.py": 4,
  "tests/test_desktop_offload.py": 4,
  "tests/test_drop_restores_hint.py": 4,
  "tests/test_formula_hint.js": 4,
  "tests/test_gale_listener.py": 4,
  "tests/test_genius_puzzles.py": 4,
  "tests/test_held_completion.py": 4,
  "tests/test_held_whole.py": 4,
  "tests/test_mend_wordplay_only.py": 4,
  "tests/test_neighbour_words.py": 4,
  "tests/test_og_card_key.py": 4,
  "tests/test_plan_off_samba.py": 4,
  "tests/test_prereset_plan.sh": 4,
  "tests/test_puzzle_tag_badges.js": 4,
  "tests/test_row_share.py": 4,
  "tests/test_showcase.py": 4,
  "tests/test_sub_bands.py": 4,
  "tests/test_unverified_note.js": 4,
  "tests/test_web_clue_proof.py": 4,
  "tests/test_annotate_retry.sh": 3,
  "tests/test_annotate_withheld.py": 3,
  "tests/test_archive_org_jumbo.py": 3,
  "tests/test_archive_org_listener.py": 3,
  "tests/test_blog_facts_incremental.py": 3,
  "tests/test_ci_checkout.sh": 3,
  "tests/test_corroborate.py": 3,
  "tests/test_fetch_archive_org_editions.py": 3,
  "tests/test_fetch_trove.py": 3,
  "tests/test_free_wheel.js": 3,
  "tests/test_full_reindex_ban.py": 3,
  "tests/test_gale_jumbo_read.py": 3,
  "tests/test_held_clues_reread.py": 3,
  "tests/test_inflate.js": 3,
  "tests/test_jigsaw.js": 3,
  "tests/test_joined_unfiled.py": 3,
  "tests/test_jumbo_page_lists.py": 3,
  "tests/test_lookalike_fold.py": 3,
  "tests/test_mend_jokingly.py": 3,
  "tests/test_mend_misdirected_word.py": 3,
  "tests/test_nation_hyphen_title.py": 3,
  "tests/test_nation_serves_another.py": 3,
  "tests/test_null_keeps_committed.py": 3,
  "tests/test_print_beside.py": 3,
  "tests/test_privateeye_scans.py": 3,
  "tests/test_privateeye_scans_vlm.py": 3,
  "tests/test_provenance.py": 3,
  "tests/test_push_silent_fail.sh": 3,
  "tests/test_read_twice_given.py": 3,
  "tests/test_read_words_planes.py": 3,
  "tests/test_reconstruct_budget.py": 3,
  "tests/test_slices.py": 3,
  "tests/test_storage_full.js": 3,
  "tests/test_straight_ladder.js": 3,
  "tests/test_validate_shard.py": 3,
};
const DEFAULT_COST = 0.7;   // the mean of the 411 scripts with no row on run 50934315167's Arm shards (at 2, shards with many of them ended early)

// The scripts whose slices (tests/_slices.py, .js, .sh) are dealt out one by one, as
// "<script> <i>/<n>": side by side on one runner the queue's five were 160 s of a shard, each
// waiting for the others' cores. Any other sliced script starts its own slices.
const SLICED = { "tests/test_edition_queue.py": 8, "tests/test_file_archive_org_puzzles.py": 3, "tests/test_file_trove_puzzles.sh": 3,
  "tests/test_prereset_pool.sh": 3, "tests/test_paper_mode.js": 3,
  "tests/test_shim_format.py": 3, "tests/test_shim_annotated_stamp.py": 2,
  "tests/test_validate_scope.py": 3, "tests/test_puzzle_invariants.py": 3 };
const deal = (files) => files.flatMap((f) => (SLICED[f]
  ? Array.from({ length: SLICED[f] }, (_, i) => `${f} ${i}/${SLICED[f]}`) : [f]));

const cost = (f) => COST[f] || (COST[f.split(" ")[0]] || 0) / 2 || DEFAULT_COST;

// The fast tier's scripts, [CPU seconds, wall seconds], which tools/ci_costs.py writes from runs' logs. Its shards are
// saturated (eight scripts on four cores), so a shard ends when its CPU seconds are done: wall seconds at eight a time
// say how crowded a runner was, not what a script costs, and dealt by them one shard had 260 core-seconds and another
// 130 (23 Dec). A script missing here costs FAST_DEFAULT, the mean of those.
const FAST_COST = {
  "tests/test_light_index.py": [25.6, 43],
  "tests/test_edition_queue.py 3/8": [25.1, 31],
  "tests/test_code_facts.py": [23.3, 32],
  "tests/test_blog_facts.sh": [19, 30],
  "tests/test_edition_queue.py 0/8": [16.7, 38],
  "tests/test_first_screen.js": [15, 27],
  "tests/test_edition_queue.py 1/8": [14.8, 32],
  "tests/test_solve_queue_clues.sh": [14.7, 26],
  "tests/test_edition_queue.py 6/8": [14.5, 46],
  "tests/test_edition_queue.py 4/8": [14.3, 42],
  "tests/test_ocr_remote.py": [13.2, 27],
  "tests/test_push_puzzle_commit.sh": [12.3, 32],
  "tests/test_ocr_vote_checks.py": [11.9, 19],
  "tests/test_edition_queue.py 7/8": [11.6, 28],
  "tests/test_durable.sh": [10.6, 38],
  "tests/test_edition_queue.py 5/8": [10.6, 22],
  "tests/test_gale_inbox.py": [10.5, 16],
  "tests/test_puzzle_integrity.py": [10.5, 26],
  "tests/test_edition_queue.py 2/8": [10.1, 29],
  "tests/test_own_rows.sh": [10.1, 19],
  "tests/test_scan_keys.py": [8.9, 12],
  "tests/test_failed_inputs.sh": [8.5, 15],
  "tests/test_annotate_filed_rows.py": [7.4, 13],
  "tests/test_picture_near.py": [7.4, 10],
  "tests/test_ocr_text_central.py": [7, 11],
  "tests/test_hidden_function.py": [6.9, 13],
  "tests/test_nightly_worktree.sh": [6.5, 29],
  "tests/test_own_lattice.py": [6.3, 10],
  "tests/test_parse_timesforthetimes.sh": [6.2, 13],
  "tests/test_json_merge.sh": [6, 14],
  "tests/test_gale_mephisto_read.py": [5.5, 9],
  "tests/test_listener_grid.py": [5.1, 11],
  "tests/test_gale_fetch.py": [5, 9],
  "tests/test_discard_clue_rows.sh": [4.9, 7],
  "tests/test_annotate_disclosure.py": [4.5, 8],
  "tests/test_frozen_usage.py": [4.2, 8],
  "tests/test_vlm_reader.py": [4.2, 8],
  "tests/test_vote_speed_same.py": [4.2, 8],
  "tests/test_coverage.py": [4.1, 6],
  "tests/test_acquire_book.py": [3.8, 6],
  "tests/test_puzzle_worker.sh": [3.8, 25],
  "tests/test_file_gale_listener.py": [3.5, 6],
  "tests/test_doc_pointers.py": [3.4, 5],
  "tests/test_grow_saturated.py": [3.2, 4],
  "tests/test_push_batch.sh": [3.2, 12],
  "tests/test_puzzle_format.py": [3.2, 9],
  "tests/test_unit_queue.sh": [3.1, 19],
  "tests/test_prereset_pool.sh 1/3": [3, 30],
  "tests/test_sub_bands.py": [3, 5],
  "tests/test_prereset_pool.sh 0/3": [2.9, 38],
  "tests/test_worker_resume.sh": [2.9, 4],
  "tests/test_clues_only.py": [2.8, 5],
  "tests/test_privateeye_scans.py": [2.8, 3],
  "tests/test_archive_org_jumbo.py": [2.7, 4],
  "tests/test_reindex_changed.py": [2.7, 4],
  "tests/test_sync_skip_published.sh": [2.7, 7],
  "tests/test_agreed_block.py": [2.5, 4],
  "tests/test_archive_org_listener.py": [2.5, 4],
  "tests/test_gale_listener.py": [2.4, 4],
  "tests/test_held_completion.py": [2.4, 4],
  "tests/test_web_clue_proof.py": [2.4, 5],
  "tests/test_abbreviation_notes.py": [2.3, 5],
  "tests/test_annotate_retry.sh": [2.3, 6],
  "tests/test_full_reindex_ban.py": [2.2, 6],
  "tests/test_held_clues_reread.py": [2.2, 4],
  "tests/test_inflate.js": [2.2, 6],
  "tests/test_prereset_watch.sh": [2.2, 7],
  "tests/test_slices.py": [2.2, 4],
  "tests/test_desktop_offload.py": [2.1, 3],
  "tests/test_ft_lattice.py": [2.1, 3],
  "tests/test_gale_page_cap.py": [2.1, 4],
  "tests/test_book_queue.sh": [2, 4],
  "tests/test_neighbour_words.py": [2, 3],
  "tests/test_touching_grid.py": [2, 3],
  "tests/test_run_scripts.py": [0.9, 12],
  "tests/test_alert_claimed.sh": [0.5, 18],
  "tests/test_corpus_queue.py": [0.5, 36],
};
const FAST_DEFAULT = 0.45;
const fastRow = (f) => FAST_COST[f] || (FAST_COST[f.split(" ")[0]] || [0, 0]).map((s) => s / 2);
const fastCost = (f) => fastRow(f)[0] || FAST_DEFAULT;

// `load`: what each shard already carries.
function shards(files, count, load = [], price = cost) {
  const bins = Array.from({ length: count }, (_, i) => ({ i, cost: load[i] || 0, files: [] }));
  for (const f of [...files].sort((a, b) => price(b) - price(a) || (a < b ? -1 : 1))) {
    const bin = bins.reduce((least, b) => (b.cost < least.cost ? b : least));
    bin.cost += price(f);
    bin.files.push(f);
  }
  return bins.map((b) => b.files);
}

// The scripts that read what the index step builds: run after it, the rest beside it.
function lateSet() {
  const text = require("fs").readFileSync(require("path").join(__dirname, "..", "tests", "needs_index.txt"), "utf8");
  return new Set(text.split("\n").map((l) => l.trim()).filter((l) => l && !l.startsWith("#")));
}

// The scripts that read the index all go to the first LATE_SHARDS shards, the only ones that hold it:
// unpacking the shims takes a runner's disk and a core for 10 to 25 s, beside the scripts, for a fifth of their work.
const LATE_SHARDS = 4;
// Script seconds it costs a shard to unpack the shims and take the index (tools/handed_index.py), 5.8 of them to each
// second of a shard. While the index is on its way the shard has early scripts to run, so the wait itself is no cost.
const INDEX_COST = 40;

// The scripts that drive a real Chrome (tools/mobile_browser.js). The runners have none, so these go to shard 0, the
// one that fetches it (tools/arm_chrome.sh). They read the index, and are the longest that do: they start first there.
const CHROME = new Set(["tests/test_offline_library.js", "tests/test_phone_scroll.js"]);

// The fast tier's shards: fast-tests.yml's, and the last is run by tests.yml's `tests-passed`, once it has built the early
// index and before the others' verdicts are in, on a runner that did nothing meanwhile. Its scripts start some 20 s after
// the others', in which a shard does this many CPU seconds. A shard's list is then longest first, so that none that
// takes long on the clock and little of a core is left to start last.
const VERDICT_LATE = 70;
const fast = (files, count) => shards(deal(files), count, [...Array(count - 1).fill(0), VERDICT_LATE], fastCost)
  .map((mine) => mine.sort((a, b) => fastRow(b)[1] - fastRow(a)[1] || fastCost(b) - fastCost(a) || (a < b ? -1 : 1)));

// The two parts of tests.yml's shards. The late one is dealt first, since those scripts wait for the
// index and end last; the early ones then level the shards.
function parts(files, count) {
  const set = lateSet();
  const sum = (list) => list.reduce((all, f) => all + cost(f), 0);
  const chrome = deal(files.filter((f) => CHROME.has(f)));
  const late = shards(deal(files.filter((f) => set.has(f) && !CHROME.has(f))), Math.min(LATE_SHARDS, count), [sum(chrome)]);
  late[0].unshift(...chrome);
  while (late.length < count) late.push([]);
  const load = late.map((s) => (s.length ? INDEX_COST : 0) + sum(s));
  return { late, early: shards(deal(files.filter((f) => !set.has(f) && !CHROME.has(f))), count, load) };
}

module.exports = { deal, shards, fast, parts, lateSet, SLICED, LATE_SHARDS, CHROME };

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
  // `early` or `late` as a third argument: only the scripts off, or on, tests/needs_index.txt. `fast`: the fast tier's deal.
  const part = process.argv[4];
  if (part && !["early", "late", "fast"].includes(part)) { console.error("ci_shards: the part is early, late or fast"); process.exit(2); }
  const mine = (part === "fast" ? fast(files, count) : part ? parts(files, count)[part] : shards(deal(files), count))[index];
  if (mine.length) console.log(mine.join("\n"));
}
