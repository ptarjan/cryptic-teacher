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
// with six or eight scripts at a time (the means of runs 51172664653, 51174357285 and their fast tiers, and of lab
// 51175335520); shard 0's x64 seconds are SLOW times as many, and are divided by that here.
const COST = {
  "tests/test_puzzle_invariants.py 0/3": 18,
  "tests/test_puzzle_invariants.py 1/3": 18,
  "tests/test_puzzle_invariants.py 2/3": 18,
  "tests/test_validate_scope.py 0/3": 31,
  "tests/test_validate_scope.py 1/3": 31,
  "tests/test_validate_scope.py 2/3": 20,
  "tests/test_durable.sh": 54,
  "tests/test_file_archive_org_puzzles.py": 52,
  "tests/test_edition_queue.py 6/8": 49,
  "tests/test_file_trove_puzzles.sh 0/3": 48,
  "tests/test_edition_queue.py 4/8": 45,
  "tests/test_edition_queue.py 0/8": 42,
  "tests/test_no_media_scans.py": 42,
  "tests/test_edition_queue.py 1/8": 40,
  "tests/test_light_index.py": 39,
  "tests/test_edition_queue.py 5/8": 38,
  "tests/test_letter_facts.sh": 38,
  "tests/test_prereset_pool.sh 0/3": 38,
  "tests/test_code_facts.py": 37,
  "tests/test_corpus_queue.py": 37,
  "tests/test_edition_queue.py 7/8": 37,
  "tests/test_page_cache.py": 36,
  "tests/test_edition_queue.py 2/8": 35,
  "tests/test_edition_queue.py 3/8": 34,
  "tests/test_nightly_worktree.sh": 33,
  "tests/test_shim_format.py 0/3": 31,
  "tests/test_validate_scope.py 0/3": 31,
  "tests/test_validate_scope.py 1/3": 31,
  "tests/test_file_trove_puzzles.sh 1/3": 30,
  "tests/test_prereset_pool.sh 1/3": 30,
  "tests/test_shim_format.py 1/3": 29,
  "tests/test_solve_queue_clues.sh": 29,
  "tests/test_push_puzzle_commit.sh": 28,
  "tests/test_blog_facts.sh": 27,
  "tests/test_phone_scroll.js": 27,
  "tests/test_puzzle_integrity.py": 27,
  "tests/test_ocr_remote.py": 26,
  "tests/test_plan_parallel.py": 26,
  "tests/test_source_answer_wrong.py": 26,
  "tests/test_gale_inbox.py": 25,
  "tests/test_row_cache.py": 25,
  "tests/test_repair_fetched.py": 24,
  "tests/test_scan_queue.py": 24,
  "tests/test_shim_annotated_stamp.py 0/2": 24,
  "tests/test_offline_library.js": 23,
  "tests/test_push_conflict.sh": 23,
  "tests/test_unit_queue.sh": 23,
  "tests/test_own_rows.sh": 22,
  "tests/test_shim_format.py 2/3": 22,
  "tests/test_times_grids.py": 22,
  "tests/test_file_gale_listener.py": 21,
  "tests/test_scan_reread.py": 20,
  "tests/test_validate_scope.py 2/3": 20,
  "tests/test_puzzle_worker.sh": 19,
  "tests/test_reconstruct_grid.py": 19,
  "tests/test_alert_claimed.sh": 18,
  "tests/test_annotate_filed_rows.py": 18,
  "tests/test_scan_keys.py": 18,
  "tests/test_shim_annotated_stamp.py 1/2": 18,
  "tests/test_hint_ledger.js": 17,
  "tests/test_failed_inputs.sh": 16,
  "tests/test_file_trove_puzzles.sh 2/3": 16,
  "tests/test_reframed_grid.py": 15,
  "tests/test_vlm_reader.py": 15,
  "tests/test_annotate_disclosure.py": 14,
  "tests/test_block_confirm.js": 14,
  "tests/test_ocr_vote_checks.py": 14,
  "tests/test_empty_keys.py": 13,
  "tests/test_free_elimination_blocks.js": 13,
  "tests/test_parse_timesforthetimes.sh": 13,
  "tests/test_ft_lattice.py": 12,
  "tests/test_run_scripts.py": 12,
  "tests/test_ft_sol_djvu.py": 11,
  "tests/test_nation_hyphen_title.py": 11,
  "tests/test_og_alt_from_puzzle.py": 11,
  "tests/test_push_batch.sh": 11,
  "tests/test_formula_math.js": 10,
  "tests/test_ft_puzzles.py": 10,
  "tests/test_gale_mephisto_read.py": 10,
  "tests/test_hidden_function.py": 10,
  "tests/test_indy_titled.py": 10,
  "tests/test_json_merge.sh": 10,
  "tests/test_own_lattice.py": 10,
  "tests/test_picture_near.py": 10,
  "tests/test_puzzle_rows.sh": 10,
  "tests/test_reprints.js": 10,
  "tests/test_share_url.js": 10,
  "tests/test_unclued_squares.js": 10,
  "tests/test_archive_org_jumbo.py": 9,
  "tests/test_first_screen.js": 9,
  "tests/test_ocr_text_central.py": 9,
  "tests/test_ctc_hintcheck.py": 8,
  "tests/test_desktop_hosts.py": 8,
  "tests/test_discard_clue_rows.sh": 8,
  "tests/test_grow_top.py": 8,
  "tests/test_indy_head_wide.py": 8,
  "tests/test_paper_mode.js 2/3": 8,
  "tests/test_prereset_pool.sh 2/3": 8,
  "tests/test_progress.py": 8,
  "tests/test_showcase.py": 8,
  "tests/test_sw_shell_recovery.js": 8,
  "tests/test_alt_windows_any_paper.py": 7,
  "tests/test_bg_job.sh": 7,
  "tests/test_frozen_usage.py": 7,
  "tests/test_gale_fetch.py": 7,
  "tests/test_gale_listener.py": 7,
  "tests/test_grid_halfturn.py": 7,
  "tests/test_listener_grid.py": 7,
  "tests/test_shape_queue.py": 7,
  "tests/test_sync_skip_published.sh": 7,
  "tests/test_boot_from_head.js": 6,
  "tests/test_ci_scope.py": 6,
  "tests/test_clues_only.py": 6,
  "tests/test_coverage.py": 6,
  "tests/test_plan_fork_locks.py": 6,
  "tests/test_prereset_watch.sh": 6,
  "tests/test_publish_fetched.sh": 6,
  "tests/test_puzzle_format.py": 6,
  "tests/test_puzzle_tag_badges.js": 6,
  "tests/test_reindex_changed.py": 6,
  "tests/test_resume_view.js": 6,
  "tests/test_save_grid.js": 6,
  "tests/test_unverified_note.js": 6,
  "tests/test_validate_speed.py": 6,
  "tests/test_view_digest.py": 6,
  "tests/test_vote_speed_same.py": 6,
  "tests/test_anagram_line.js": 5,
  "tests/test_annotate_retry.sh": 5,
  "tests/test_cited_cut.py": 5,
  "tests/test_doc_pointers.py": 5,
  "tests/test_fetch_archive_org_editions.py": 5,
  "tests/test_full_reindex_ban.py": 5,
  "tests/test_grow_saturated.py": 5,
  "tests/test_handed_index.py": 5,
  "tests/test_og_card_key.py": 5,
  "tests/test_paper_mode.js 0/3": 5,
  "tests/test_plan_off_samba.py": 5,
  "tests/test_prereset_plan.sh": 5,
  "tests/test_acquire_book.py": 4,
  "tests/test_annotate_model_shape.py": 4,
  "tests/test_annotate_partial.py": 4,
  "tests/test_annotate_withheld.py": 4,
  "tests/test_blog_facts_incremental.py": 4,
  "tests/test_book_queue.sh": 4,
  "tests/test_canberra_reprint_vote.py": 4,
  "tests/test_clue_repair.py": 4,
  "tests/test_formula_hint.js": 4,
  "tests/test_free_wheel.js": 4,
  "tests/test_ft_parse_stale.py": 4,
  "tests/test_gale_page_cap.py": 4,
  "tests/test_genius_puzzles.py": 4,
  "tests/test_held_completion.py": 4,
  "tests/test_indy_two_line.py": 4,
  "tests/test_jigsaw.js": 4,
  "tests/test_mend_misdirected_word.py": 4,
  "tests/test_null_keeps_committed.py": 4,
  "tests/test_privateeye_scans.py": 4,
  "tests/test_push_silent_fail.sh": 4,
  "tests/test_recheck_withheld.py": 4,
  "tests/test_solve_clock.js": 4,
  "tests/test_source_tables_merge.sh": 4,
  "tests/test_sub_bands.py": 4,
  "tests/test_validate_shard.py": 4,
  "tests/test_worker_resume.sh": 4,
  "tests/test_alteration.py": 3,
  "tests/test_app_tab_pages.js": 3,
  "tests/test_apply_refusal.py": 3,
  "tests/test_archive_org_listener.py": 3,
  "tests/test_band_ask.py": 3,
  "tests/test_book_linked_counts.py": 3,
  "tests/test_closeup_accept.py": 3,
  "tests/test_clue_taps.js": 3,
  "tests/test_cross_validate.py": 3,
  "tests/test_fetch_trove.py": 3,
  "tests/test_ft_fragments_mended.py": 3,
  "tests/test_held_whole.py": 3,
  "tests/test_indy_title_edge.py": 3,
  "tests/test_joined_unfiled.py": 3,
  "tests/test_joy_badge.js": 3,
  "tests/test_jumbo_page_lists.py": 3,
  "tests/test_lost_line.py": 3,
  "tests/test_mend_jokingly.py": 3,
  "tests/test_mend_wordplay_only.py": 3,
  "tests/test_nation_djvu_check.py": 3,
  "tests/test_neighbour_words.py": 3,
  "tests/test_paper_mode.js 1/3": 3,
  "tests/test_print_beside.py": 3,
  "tests/test_privateeye_scans_vlm.py": 3,
  "tests/test_progressive_list.js": 3,
  "tests/test_read_twice_given.py": 3,
  "tests/test_reference_numbers.py": 3,
  "tests/test_run_on_garbled.py": 3,
  "tests/test_sol_over_number.py": 3,
  "tests/test_style_deps.py": 3,
  "tests/test_tele_prize_whole.py": 3,
  "tests/test_touching_grid.py": 3,
  "tests/test_web_clue_proof.py": 3,
};
const DEFAULT_COST = 0.7;   // the mean of the 411 scripts with no row on run 50934315167's Arm shards (at 2, shards with many of them ended early)

// The scripts whose slices (tests/_slices.py, .js, .sh) are dealt out one by one, as
// "<script> <i>/<n>": side by side on one runner the queue's five were 160 s of a shard, each
// waiting for the others' cores. Any other sliced script starts its own slices.
const SLICED = { "tests/test_edition_queue.py": 8, "tests/test_file_trove_puzzles.sh": 3, "tests/test_prereset_pool.sh": 3, "tests/test_paper_mode.js": 3,
  "tests/test_shim_format.py": 3, "tests/test_shim_annotated_stamp.py": 2,
  "tests/test_validate_scope.py": 3, "tests/test_puzzle_invariants.py": 3 };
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

// The scripts that read the index all go to the first LATE_SHARDS shards, the only ones that hold it:
// unpacking the shims takes a runner's disk and a core for 10 to 25 s, beside the scripts, for a fifth of their work.
const LATE_SHARDS = 4;
// Script seconds it costs a shard to unpack the shims and take the index (tools/handed_index.py), 5.8 of them to each
// second of a shard; for shard 0 also what its x64 runner is later to start, about 14 s. While the index is on its way
// the shard has early scripts to run, so the wait itself is no cost.
// The rest of it is that the scripts that read the index end last (on shard 0 the two that drive Chrome, 30 s each).
const INDEX_COST = [120, 40];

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

module.exports = { deal, shards, parts, lateSet, SLICED, LATE_SHARDS, CHROME };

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
