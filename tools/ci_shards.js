/* Says which test scripts are of which tier (tiers), and splits a tier across parallel jobs.

   Every job asks for one shard. The split is a pure function of the checkout,
   so the jobs agree without talking to each other: every file lands in exactly
   one shard (tests/test_ci_coverage.js checks it).

   Balance is by cost, not by count: heaviest first, each to the lightest shard
   so far. A script missing from COST is taken as light, and a stale entry costs
   balance and nothing else. A shard's list is longest on the clock first, the
   order tools/run_scripts.py starts them in.

   Usage: node tools/ci_shards.js <i> <n> <part>
     fast        the fast tier, whose last shard is tests.yml's (fast)
     alone       the fast tier in even shards, for a run that has no tests.yml beside it
     early late  the corpus tier's scripts off, and on, tests/needs_index.txt
     all         both tiers */
"use strict";
const fs = require("fs");
const path = require("path");
const ROOT = path.join(__dirname, "..");

// A test is wired in by its name; a helper (tests/_check.sh) starts with an underscore and is none.
const ENTRY = /^(tests\/test_[^/]*\.(sh|js|py)|tools\/[^/]*_test\.(sh|js))$/;
// The two readers of the built pages run in tests.yml's smoke and pages jobs, and are of neither tier.
const PAGES = ["tests/test_og_tags.js", "tools/smoke_test.js"];

// The lines of a list in tests/, but for its comments.
const listed = (name) => fs.readFileSync(path.join(ROOT, "tests", name), "utf8")
  .split("\n").map((l) => l.trim()).filter((l) => l && !l.startsWith("#"));

// Fast is the default: a script is of the corpus tier when tests/corpus_tier.txt lists it.
function tiers() {
  const all = ["tests", "tools"].flatMap((d) => fs.readdirSync(path.join(ROOT, d)).map((f) => `${d}/${f}`))
    .filter((f) => ENTRY.test(f) && !PAGES.includes(f)).sort();
  const corpus = new Set(listed("corpus_tier.txt"));
  return { all, fast: all.filter((f) => !corpus.has(f)), corpus: all.filter((f) => corpus.has(f)) };
}

// The slow scripts, [CPU seconds, wall seconds]: written by tools/ci_costs.py from runs' logs, never by hand, medians
// over three pushes or more. Re-measure when a shard drifts from its siblings. A shard runs six or eight scripts at a
// time on four cores, so it ends when its CPU seconds are done: wall seconds at that crowding say how crowded a runner
// was, not what a script costs, and dealt by them one fast shard had 260 core-seconds and another 130 (23 Dec).
const COST = {
  "tests/test_file_trove_puzzles.sh 0/3": [25.5, 32],
  "tests/test_file_archive_org_puzzles.py 1/3": [25.4, 33],
  "tests/test_light_index.py": [24.9, 27],
  "tests/test_no_media_scans.py": [24, 30],
  "tests/test_code_facts.py": [23.2, 34],
  "tests/test_letter_facts.sh": [21.6, 47],
  "tests/test_page_cache.py": [21.6, 30],
  "tests/test_file_archive_org_puzzles.py 2/3": [21.3, 35],
  "tests/test_blog_facts.sh": [20.5, 37],
  "tests/test_file_archive_org_puzzles.py 0/3": [19.4, 33],
  "tests/test_validate_scope.py 0/3": [19.2, 14],
  "tests/test_validate_scope.py 1/3": [18.7, 18],
  "tests/test_hint_ledger.js": [15.6, 16],
  "tests/test_solve_queue_clues.sh": [14.7, 18],
  "tests/test_edition_queue.py 3/8": [14.3, 20],
  "tests/test_edition_queue.py 0/8": [13.8, 32],
  "tests/test_ocr_remote.py": [13.8, 22],
  "tests/test_row_cache.py": [13.3, 20],
  "tests/test_block_confirm.js": [12.9, 19],
  "tests/test_free_elimination_blocks.js": [12.7, 16],
  "tests/test_edition_queue.py 4/8": [12.5, 38],
  "tests/test_push_puzzle_commit.sh": [12.3, 16],
  "tests/test_puzzle_integrity.py": [12.3, 23],
  "tests/test_edition_queue.py 1/8": [12.1, 26],
  "tests/test_edition_queue.py 5/8": [12.1, 28],
  "tests/test_scan_reread.py": [11.9, 28],
  "tests/test_edition_queue.py 6/8": [11.8, 35],
  "tests/test_ocr_vote_checks.py": [11.7, 18],
  "tests/test_times_grids.py": [11.5, 16],
  "tests/test_durable.sh": [11.4, 52],
  "tests/test_reconstruct_grid.py": [11.4, 16],
  "tests/test_shape_queue.py": [11.4, 22],
  "tests/test_file_trove_puzzles.sh 1/3": [11.3, 19],
  "tests/test_formula_math.js": [10.9, 11],
  "tests/test_gale_inbox.py": [10.9, 17],
  "tests/test_scan_queue.py": [10.9, 23],
  "tests/test_repair_fetched.py": [10.6, 25],
  "tests/test_letter_facts.sh 2/3": [10.5, 24],
  "tests/test_file_trove_puzzles.sh 2/3": [10.3, 18],
  "tests/test_scan_keys.py": [10.2, 19],
  "tests/test_push_conflict.sh": [10, 28],
  "tests/test_own_rows.sh": [9.8, 11],
  "tests/test_ft_puzzles.py": [9.4, 18],
  "tests/test_puzzle_invariants.py 0/3": [8.9, 14],
  "tests/test_empty_keys.py": [8.7, 17],
  "tests/test_edition_queue.py 7/8": [8.5, 26],
  "tests/test_failed_inputs.sh": [8.4, 15],
  "tests/test_edition_queue.py 2/8": [7.8, 32],
  "tests/test_letter_facts.sh 0/3": [7.8, 14],
  "tests/test_annotate_filed_rows.py": [7.4, 10],
  "tests/test_ocr_text_central.py": [7.4, 11],
  "tests/test_progress.py": [7.3, 16],
  "tests/test_og_alt_from_puzzle.py": [7.2, 13],
  "tests/test_hidden_function.py": [6.9, 11],
  "tests/test_validate_scope.py 2/3": [6.5, 10],
  "tests/test_nightly_worktree.sh": [6.4, 23],
  "tests/test_parse_timesforthetimes.sh": [6.1, 14],
  "tests/test_own_lattice.py": [6, 9],
  "tests/test_inplace_puzzle_writers.py": [5.8, 8],
  "tests/test_json_merge.sh": [5.8, 8],
  "tests/test_annotate_disclosure.py": [5.7, 7],
  "tests/test_reframed_grid.py": [5.7, 7],
  "tests/test_view_digest.py": [5.7, 10],
  "tests/test_vlm_reader.py": [5.7, 9],
  "tests/test_puzzle_invariants.py 1/3": [5.4, 14],
  "tests/test_puzzle_invariants.py 2/3": [5.4, 9],
  "tests/test_discard_clue_rows.sh": [5.3, 10],
  "tests/test_gale_mephisto_read.py": [5.3, 6],
  "tests/test_durable.sh 1/3": [5.2, 14],
  "tests/test_listener_grid.py": [5.2, 8],
  "tests/test_validate_speed.py": [5.2, 10],
  "tests/test_reprints.js": [5, 8],
  "tests/test_gale_fetch.py": [4.9, 6],
  "tests/test_share_url.js": [4.9, 9],
  "tests/test_shim_annotated_stamp.py 0/2": [4.6, 10],
  "tests/test_file_gale_listener.py": [4.5, 10],
  "tests/test_paper_mode.js 2/3": [4.5, 8],
  "tests/test_ctc_hintcheck.py": [4.4, 9],
  "tests/test_grow_saturated.py": [4.3, 7],
  "tests/test_shim_annotated_stamp.py 1/2": [4.3, 6],
  "tests/test_vote_speed_same.py": [4.3, 8],
  "tests/test_acquire_book.py": [4.1, 10],
  "tests/test_unclued_squares.js": [4, 9],
  "tests/test_puzzle_worker.sh": [3.8, 18],
  "tests/test_shim_format.py 2/3": [3.8, 9],
  "tests/test_coverage.py": [3.7, 5],
  "tests/test_shim_format.py 0/3": [3.6, 8],
  "tests/test_validate_shard.py": [3.6, 6],
  "tests/test_annotate_partial.py": [3.5, 6],
  "tests/test_letter_facts.sh 1/3": [3.5, 13],
  "tests/test_puzzle_rows.sh": [3.5, 8],
  "tests/test_recheck_withheld.py": [3.5, 11],
  "tests/test_shim_format.py 1/3": [3.5, 6],
  "tests/test_sub_bands.py": [3.5, 6],
  "tests/test_doc_pointers.py": [3.4, 4],
  "tests/test_puzzle_format.py": [3.4, 5],
  "tests/test_unverified_note.js": [3.4, 5],
  "tests/test_og_card_key.py": [3.3, 5],
  "tests/test_durable.sh 2/3": [3.2, 15],
  "tests/test_push_batch.sh": [3.2, 7],
  "tests/test_unit_queue.sh": [3.2, 23],
  "tests/test_held_clues_reread.py": [3.1, 6],
  "tests/test_prereset_pool.sh 1/3": [3.1, 29],
  "tests/test_reindex_changed.py": [3.1, 7],
  "tests/test_paper_mode.js 0/3": [3, 5],
  "tests/test_prereset_pool.sh 0/3": [3, 37],
  "tests/test_save_grid.js": [3, 5],
  "tests/test_clues_only.py": [2.9, 5],
  "tests/test_resume_view.js": [2.9, 5],
  "tests/test_worker_resume.sh": [2.9, 4],
  "tests/test_boot_from_head.js": [2.8, 6],
  "tests/test_drop_restores_hint.py": [2.8, 5],
  "tests/test_offline_library.js": [2.8, 9],
  "tests/test_privateeye_scans.py": [2.8, 3],
  "tests/test_showcase.py": [2.7, 5],
  "tests/test_sync_skip_published.sh": [2.7, 7],
  "tests/test_annotate_retry.sh": [2.6, 8],
  "tests/test_archive_org_jumbo.py": [2.6, 4],
  "tests/test_formula_hint.js": [2.6, 5],
  "tests/test_part_checkout.py": [2.6, 6],
  "tests/test_plan_parallel.py": [2.6, 8],
  "tests/test_archive_org_listener.py": [2.5, 3],
  "tests/test_durable.sh 0/3": [2.5, 12],
  "tests/test_frozen_usage.py": [2.5, 3],
  "tests/test_held_completion.py": [2.5, 4],
  "tests/test_web_clue_proof.py": [2.5, 3],
  "tests/test_gale_listener.py": [2.4, 3],
  "tests/test_genius_puzzles.py": [2.4, 3],
  "tests/test_puzzle_tag_badges.js": [2.3, 5],
  "tests/test_slices.py": [2.3, 3],
  "tests/test_apply_refusal.py": [2.2, 4],
  "tests/test_mend_misdirected_word.py": [2.2, 5],
  "tests/test_prereset_watch.sh": [2.2, 7],
  "tests/test_annotate_withheld.py": [2.1, 5],
  "tests/test_desktop_offload.py": [2.1, 3],
  "tests/test_jigsaw.js": [2.1, 4],
  "tests/test_solve_clock.js": [2.1, 4],
  "tests/test_ci_scope.py": [2, 3],
  "tests/test_ft_lattice.py": [2, 4],
  "tests/test_full_reindex_ban.py": [2, 2],
  "tests/test_neighbour_words.py": [2, 4],
  "tests/test_phone_scroll.js": [2, 14],
  "tests/test_straight_ladder.js": [2, 3],
  "tests/test_prereset_pool.sh 2/3": [1.2, 8],
  "tests/test_run_scripts.py": [1.1, 12],
  "tests/test_handed_index.py": [0.8, 6],
  "tests/test_corpus_queue.py": [0.6, 38],
  "tests/test_row_share.py": [0.6, 6],
  "tests/test_alert_claimed.sh": [0.5, 17],
  "tests/test_bg_job.sh": [0.1, 7],
  "tests/test_desktop_hosts.py": [0.1, 8],
  "tests/test_plan_fork_locks.py": [0.1, 5],
  "tests/test_sw_shell_recovery.js": [0.1, 8],
};
const DEFAULT_COST = 0.45;   // CPU seconds: the mean of the scripts with no row

// The scripts whose slices (tests/_slices.py, .js, .sh) are dealt out one by one, as
// "<script> <i>/<n>": side by side on one runner the queue's five were 160 s of a shard, each
// waiting for the others' cores. Any other sliced script starts its own slices.
const SLICED = { "tests/test_durable.sh": 3, "tests/test_edition_queue.py": 8,
  "tests/test_file_archive_org_puzzles.py": 3,"tests/test_file_trove_puzzles.sh": 3,
  "tests/test_prereset_pool.sh": 3, "tests/test_paper_mode.js": 3, "tests/test_letter_facts.sh": 3,
  "tests/test_shim_format.py": 3, "tests/test_shim_annotated_stamp.py": 2,
  "tests/test_validate_scope.py": 3, "tests/test_puzzle_invariants.py": 3 };
const deal = (files) => files.flatMap((f) => (SLICED[f]
  ? Array.from({ length: SLICED[f] }, (_, i) => `${f} ${i}/${SLICED[f]}`) : [f]));

// A slice with no row of its own yet is a share of its script's.
const row = (f) => COST[f] || (COST[f.split(" ")[0]] || [0, 0]).map((v) => v / (SLICED[f.split(" ")[0]] || 1));
const cost = (f) => row(f)[0] || DEFAULT_COST;
// The order a shard starts its scripts in: longest on the clock first, so that none that takes long there and little of
// a core is left to start last.
const longest = (mine) => mine.sort((a, b) => row(b)[1] - row(a)[1] || cost(b) - cost(a) || (a < b ? -1 : 1));

// `load`: what each shard already carries.
function shards(files, count, load = []) {
  const bins = Array.from({ length: count }, (_, i) => ({ i, cost: load[i] || 0, files: [] }));
  for (const f of [...files].sort((a, b) => cost(b) - cost(a) || (a < b ? -1 : 1))) {
    const bin = bins.reduce((least, b) => (b.cost < least.cost ? b : least));
    bin.cost += cost(f);
    bin.files.push(f);
  }
  return bins.map((b) => longest(b.files));
}

// The scripts that read what the index step builds: run after it, the rest beside it.
const lateSet = () => new Set(listed("needs_index.txt"));

// The scripts that read the index all go to the first LATE_SHARDS shards, the only ones that hold it:
// unpacking the shims takes a runner's disk and a core for 10 to 25 s, beside the scripts, for a fifth of their work.
const LATE_SHARDS = 3;
// CPU seconds it costs a shard to unpack the shims and take the index (tools/handed_index.py). While the index is on its
// way the shard has early scripts to run, so the wait itself is no cost.
const INDEX_COST = 27;

// The scripts that drive a real Chrome (tools/mobile_browser.js). The runners have none, so these go to shard 0, the
// one that fetches it (tools/arm_chrome.sh). They read the index, and start first there.
const CHROME = new Set(["tests/test_art_drawing.js", "tests/test_finish.js", "tests/test_frame_bars.js", "tests/test_grid_drawing.js", "tests/test_mobile_browser.js", "tests/test_net_lights.js", "tests/test_offline_library.js", "tests/test_phone_scroll.js",
  "tests/test_site_opens.js", "tests/test_square_values.js", "tests/test_tiles_drawing.js", "tests/test_turned_signs.js", "tests/test_typed_page.js"]);

// The fast tier's shards: fast-tests.yml's, and the last is run by tests.yml's `tests-passed`, once it has built the early
// index and before the others' verdicts are in, on a runner that did nothing meanwhile. Its scripts start some 20 s after
// the others', in which a shard does this many CPU seconds.
const VERDICT_LATE = 72;
// One that waits this many seconds on the clock, whatever its CPU, would end last of all if it started that late: the
// other shards have those.
const LONG = 30;
function fast(files, count) {
  const all = deal(files), others = Math.max(1, count - 1);
  const long = shards(all.filter((f) => row(f)[1] >= LONG), others);
  const load = long.map((mine) => mine.reduce((sum, f) => sum + cost(f), 0));
  if (count > others) load.push(VERDICT_LATE);
  return shards(all.filter((f) => row(f)[1] < LONG), count, load).map((mine, i) => longest([...(long[i] || []), ...mine]));
}

// The shards from LATE_SHARDS on read no index, and check out only the puzzles their scripts read (tools/part_checkout.py):
// they are dealt nothing that tests/part_puzzles.txt does not list, and start their scripts sooner than the others by the time
// in which a shard does this many CPU seconds.
const PART_SOONER = 28;
function partReads() {
  const rows = {};
  for (const line of listed("part_puzzles.txt")) {
    const at = line.indexOf(":");
    rows[line.slice(0, at)] = line.slice(at + 1).split(/\s+/).filter(Boolean).flatMap((p) => rows[p] || [p]);
  }
  const reads = (f) => rows[f] || rows[f.split(" ")[0]];
  // Each of these shards has one of the table's groups (@name) of large series for its own, and the scripts that read a
  // large series run where a group has all they read of those, so that no shard checks out most of the corpus.
  const groups = Object.keys(rows).filter((k) => k.startsWith("@")).map((k) => new Set(rows[k].map((p) => p.split("/")[1])));
  const large = new Set(groups.flatMap((g) => [...g]));
  const wants = (f) => reads(f).filter((p) => /[/*]/.test(p.split("/")[2] || "/")).map((p) => p.split("/")[1]).filter((s) => large.has(s));
  return { reads, groups, wants };
}

// The scripts off the index, dealt to level the shards, each of which already carries its `load`.
function dealEarly(files, count, load) {
  const { reads, groups, wants } = partReads();
  const bins = load.map((cost, i) => ({ part: i >= LATE_SHARDS, cost: cost - (i >= LATE_SHARDS ? PART_SOONER : 0), files: [] }));
  const parts = bins.filter((b) => b.part);
  const may = (b, f) => !b.part || (reads(f) && wants(f).every((s) => groups[parts.indexOf(b)].has(s)));
  const heaviest = (list) => list.sort((a, b) => cost(b) - cost(a) || (a < b ? -1 : 1));
  for (const f of [...heaviest(files.filter((x) => !reads(x))), ...heaviest(files.filter((x) => reads(x)))]) {
    const bin = bins.filter((b) => may(b, f)).reduce((least, b) => (b.cost < least.cost ? b : least));
    bin.cost += cost(f);
    bin.files.push(f);
  }
  return bins.map((b) => longest(b.files));
}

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
  return { late, early: dealEarly(deal(files.filter((f) => !set.has(f) && !CHROME.has(f))), count, load) };
}

const PARTS = {
  fast: (count) => fast(tiers().fast, count),
  alone: (count) => shards(deal(tiers().fast), count),
  early: (count) => parts(tiers().corpus, count).early,
  late: (count) => parts(tiers().corpus, count).late,
  all: (count) => shards(deal(tiers().all), count),
};

module.exports = { tiers, listed, deal, shards, fast, parts, partReads, lateSet, PAGES, PARTS, SLICED, LATE_SHARDS, CHROME };

if (require.main === module) {
  const [index, count, part] = [Number(process.argv[2]), Number(process.argv[3]), process.argv[4]];
  if (!Number.isInteger(index) || !Number.isInteger(count) || index < 0 || index >= count || !Object.hasOwn(PARTS, part)) {
    console.error(`usage: node ${process.argv[1]} <shard-index> <shard-count> ${Object.keys(PARTS).join("|")}`);
    process.exit(2);
  }
  const mine = PARTS[part](count)[index];
  if (mine.length) console.log(mine.join("\n"));
}
