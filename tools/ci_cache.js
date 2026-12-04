/* The per-puzzle result cache that decides which puzzles a push's smoke
   sweep checks.

   A result is cached per (check, puzzle). It stands while two hashes are
   unchanged: the puzzle file's git blob, and the check's CODE KEY, a hash of
   the git blobs of every file the check declares it depends on (CHECKS). A
   check that cannot name its dependencies declares `deps: null`, meaning every
   tracked file outside puzzles/. So a push that only adds or edits puzzles
   owes the check just those puzzles, and a push that changes a check's code
   owes it all of them, which runs then take MAX_UNCACHED a slice at a time.

   The cache is one JSON file, carried between runs by actions/cache in
   tests.yml (restored from the newest entry, saved under the commit):
     { "<check>": { code, pass: { "<puzzle path>": "<blob>" }, shapes,
                    run, seen: { "<puzzle path>": ["<blob tag>", <run>] } } }
   `pass` holds results for the current code key only. `seen` outlives a code
   change: for each puzzle, a tag of the content last checked and the number
   (`run`, one more each merge) of the run that checked it. It decides which
   uncached puzzles a capped run takes first (see byOwed).
   Only passing results go in it: a slice of the check writes its results file
   (resultsFor) only when it passed, and `merge` folds those into the restored
   cache, dropping every entry whose code key or blob is no longer current.

   Rare-shape checks ("the corpus holds an example of X") are statements about
   the whole corpus, so a slice that re-ran a few puzzles cannot make them. The
   shapes each passing slice saw are kept under the check's code key and
   unioned, and `merge` writes the union for tools/check_shapes.js. A code
   change re-runs every slice, so the union is rebuilt from scratch; between
   code changes it can still credit a shape to a puzzle that has since been
   edited, which nightly-smoke.yml's cache-free run catches.

   Usage:
     node tools/ci_cache.js --drop-cached <cache.json>   < test items
         prints the items still owing work: a slice "i/n" (i > 0) of a cached
         check is dropped when every puzzle in it is cached. Slice 0 always
         stays, since it carries the check's non-sweep assertions.
     node tools/ci_cache.js merge <cache.json> <results dir> <out.json> <shapes dir>
         folds the passing slices' results in, writes the new cache and the
         shape union, and fails when any puzzle is left unchecked. */
"use strict";
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const { execFileSync } = require("child_process");

const ROOT = path.join(__dirname, "..");

// Each cached check, by the test file that runs it, and the files its result
// depends on (path prefixes), or null for "everything outside puzzles/".
//
// smoke_test.js's list is every file it requires or reads, directly or through
// the code it runs: the JS it requires, the app and pages it boots, the Python
// that builds the pages and index it reads (build_seo_pages.py, fetch_puzzle.py,
// build_abbreviations.py and every tools/ module they import) and the data
// under tools/data/. Left out on purpose: puzzles/ (keyed per puzzle), docs/,
// the *.md files, scratch/, household-plugins/, .github/ and the rest of
// tools/. The shelled-out sub-tests are made by slice 0,
// which is never skipped, so a docs-only push still gets them and they need no key. tests/test_ci_cache_deps.js keeps the list from going stale:
// it fails when a file the smoke test reaches is not named here.
// Over-including costs a re-run; under-including serves a stale pass.
const SMOKE_DEPS = [
    "app-core.js", "app-view.js", "app-play.js", "app-teach.js", "app-paint.js", "app-picker.js", "app-boot.js", "tools/app_src.", "reader.js", "analytics.js", "landing.js", "appnav.js", "index.html", "style.css", "qr.js", "quotes.js", "idx.js", "sw.js", "site.webmanifest",
    "favicon", "apple-touch-icon", "icon-192.png", "icon-512.png", "og.png", "sync/", "vendor/",
    "tools/acquire_book.py", "tools/alert.sh", "tools/annotation.py", "tools/annotation_backlog.json",
    "tools/turn_cost.py", "tools/requeue_drift.py", "tools/refusal_replay.py", "tools/annotate_ledger.py", "tools/annotate_audit.py", "tools/gitlog_cache.py", "tools/grid_symmetry.py", "tools/mtime_cache.py",
    "tools/wordplay.py", "tools/wordplay_fodder_mend.py", "tools/mend_run_on_clues.py", "tools/fix_reasons.py", "tools/sharded_table.py", "tools/reasons/", "tools/tree_normalize.py", "tools/clue_shapes.py", "tools/tidy_wordplay_shapes.py",
    "tools/fix_shape_gaps.py", "tools/shape_queue.py", "tools/shape_suspects.py", "tools/crop_window.py",
    "tools/app_tables.py", "tools/apply_solution.py", "tools/archive_coverage.py", "tools/blog_facts.py", "tools/blog_store.py",
    "tools/blog_facts_gold.jsonl", "tools/book_queue.py", "tools/book_twins.py", "tools/boilerplate.py", "tools/lesson_checks.py", "tools/ios_barred.py", "tools/ios_columns.py","tools/listener_grid.py","tools/pale_grid.py","tools/build_abbreviations.py",
    "tools/build_lexicon.js", "tools/build_readme.py", "tools/build_seo_pages.py", "tools/byline.py", "tools/canberra_london_numbers.py",
    "tools/check_shapes.js", "tools/ci_cache.js", "tools/clue_answer_fit.py", "tools/clue_index.py", "tools/clue_text.py", "tools/clue_types.py", "tools/clues_only.py", "tools/jigsaw_fit.py", "tools/local_config.py",
    "tools/clueability.py", "tools/code_reach.py", "tools/compare_mc.py", "tools/corroborate.py", "tools/ctc_transcripts.py",
    "tools/daily_fetch.py", "tools/daily_update.sh", "tools/dashes.py", "tools/data/", "tools/definitions.py", "tools/deleted_paths.py", "tools/desktop_busy.py", "tools/desktop_hosts.py", "tools/difficulty.py",
    "tools/difficulty_check.py", "tools/difficulty_page.html", "tools/dir_cache.py", "tools/downloads.py", "tools/edition_commit.py", "tools/enumeration.py",
    "tools/errata.py", "tools/fake_dom.js", "tools/fetch_lexicon.sh",
    "tools/fetch_archive_org_editions.py", "tools/fetch_ia_book.py", "tools/fetch_nation.py", "tools/nation_images.py", "tools/fetch_privateeye.py", "tools/fetch_puzzle.py", "tools/http_fetch.py", "tools/fetch_times_listing.py",
    "tools/file_archive_org_puzzles.py", "tools/file_penguin_puzzle.py", "tools/fix_shape_suspects.py", "tools/repairs.py", "tools/fix_shape_base.py", "tools/fix_shape_leaves.py", "tools/fix_shape_indicators.py", "tools/fix_shape_container.py", "tools/fix_shape_cuts.py", "tools/fix_shape_ana.py", "tools/fix_shape_notes.py", "tools/flatten_anagram_fodder.py",
    "tools/file_trove_puzzles.py", "tools/find_answer_leaks.py", "tools/grid_fill.py", "tools/grid_ocr_cache.py", "tools/grid_verdict.py",
    "tools/groups.py", "tools/hidden_messages.py", "tools/indicator_keys.py", "tools/index_idx.py", "tools/json_merge.py", "tools/leading_quote.py", "tools/mem_gate.py",
    "tools/letter_facts.py", "tools/light_spec.py", "tools/make_og.sh", "tools/make_og_card.py", "tools/media_manifest.py",
    "tools/nightly_worktree.sh", "tools/normalise_linked_enumerations.py", "tools/ocr_clues.py", "tools/ocr_retry.py",
    "tools/ocr_full_pass.sh", "tools/ocr_gpu.py", "tools/ocr_remote.py", "tools/og_card.html",
    "tools/og_page_card.html", "tools/page_cache.py", "tools/page_card.py", "tools/parallel.py", "tools/parse_penguin_book.py", "tools/post_index.py", "tools/progress.py",
    "tools/prereset_backfill.sh", "tools/provenance.py", "tools/push_puzzle_commit.sh",
    "tools/puzzle_integrity.py", "tools/puzzle_paths.js", "tools/puzzle_paths.py",
    "tools/punctuation.py", "tools/puzzle_schema.py", "tools/puzzle_style.py", "tools/puzzle_tags.py", "tools/quotes.py", "tools/reconstruct_grid.py", "tools/redaction.py", "tools/reprints.py",
    "tools/reindex.js", "tools/repair_fetched.py", "tools/puzzle_rows.py", "tools/renamed_ids.py", "tools/replace_held_pair.py", "tools/row_cache.py", "tools/shim_record.py", "tools/git_ancestry.py", "tools/gale_citation.py", "tools/budget.py", "tools/scan_crop.py", "tools/scan_queue.py", "tools/series.py",
    "tools/showcase.py", "tools/smoke_test.js", "tools/smoke/", "tools/stamp_assets.py", "tools/style_profile.py",
    "tests/test_alert_claimed.sh", "tests/test_nightly_worktree.sh",
    "tests/test_notify_race.js", "tests/test_prereset_paths.sh", "tests/test_push_hold.js",
    "tools/clue_cutoff.py", "tools/clue_repair.py", "tools/trove_grid.py", "tools/trove_solution_ocr.py",
    "tools/tutorial.html", "tools/unstage_unparsable.sh", "tools/validate_annotations.py", "tools/validate_anagram.py", "tools/validate_answers.py", "tools/validate_base.py", "tools/validate_blocks.py", "tools/validate_blog.py", "tools/validate_committed.py", "tools/validate_definition.py", "tools/validate_features.py", "tools/validate_hidden.py", "tools/validate_indicator.py", "tools/validate_link.py", "tools/validate_shape_base.py", "tools/validate_shape_folds.py", "tools/validate_shape_inside.py", "tools/validate_shape_leaf.py", "tools/validate_shape_ops.py", "tools/validate_shape_order.py", "tools/validate_shape_warn.py", "tools/validate_sound.py", "tools/validate_walkthrough.py", "tools/vlm_reader.py",
    // clues_only's Genius jigsaw builder (genius_puzzles.promote_jigsaw) and what it imports.
    "tools/genius_puzzles.py", "tools/ft_pdf_puzzles.py", "tools/ft_puzzles.py", "tools/file_blog_puzzles.py",
    "tools/fetch_fifteensquared.py", "tools/fetch_wp_blog.py", "tools/times_grids.py",
    "tools/parse_timesforthetimes.py", "tools/barred_grid.py", "tools/unit_queue.py", "tools/unit_more.py", "tools/file_times_puzzles.py",
];
// Files under a declared prefix that no result depends on: the work queue the
// burn jobs rewrite thousands of times a day (tools/ci_scope.py's QUEUE_STATE;
// tests/test_ci_scope.py keeps the two lists equal). Left in the key, every
// "Annotate" push would re-run the whole smoke test.
const INERT = ["tools/data/shape_reannotate.json", "tools/data/shape_reannotate/*.json"];
// A path is INERT when it is one of them, or a file a "<dir>/*.json" entry names.
const inert = (p) => INERT.some((i) => {
  const [head, tail] = i.split("*");
  return tail === undefined ? p === i : p.startsWith(head) && p.endsWith(tail) && !p.slice(head.length).includes("/");
});
const CHECKS = {
  "tools/smoke_test.js": { deps: SMOKE_DEPS },
};

// Every tracked file as path -> blob, read from the commit's tree, so it needs
// no blob on disk (a blob:none clone has the trees) and ignores build output.
let treeMemo = null;
function tree() {
  if (treeMemo) return treeMemo;
  treeMemo = new Map();
  const out = execFileSync("git", ["-C", ROOT, "ls-tree", "-r", "-z", "HEAD"],
    { encoding: "utf8", maxBuffer: 1 << 28 });
  for (const rec of out.split("\0")) {
    const tab = rec.indexOf("\t");
    if (tab > 0) treeMemo.set(rec.slice(tab + 1), rec.slice(0, tab).split(" ")[2]);
  }
  return treeMemo;
}

const isPuzzle = (p) => p.startsWith("puzzles/") && p.endsWith(".json");
const idOf = (p) => path.basename(p, ".json");

/* puzzle path -> blob, every puzzle in the commit. */
function puzzles() {
  // The key joins the puzzle's blog-facts sidecar (<id>.blog), which its checks read.
  const t = tree();
  return new Map([...t].filter(([p]) => isPuzzle(p)).map(([p, blob]) => [p, blob + (t.get(p.slice(0, -5) + ".blog") || "")]));
}

const keyMemo = {};
function codeKey(check) {
  if (keyMemo[check]) return keyMemo[check];
  const deps = CHECKS[check].deps;
  const h = crypto.createHash("sha256").update(check + "\n");
  for (const [p, blob] of [...tree()].sort(([a], [b]) => (a < b ? -1 : 1))) {
    if (p.startsWith("puzzles/")) continue;
    if (deps && !deps.some((d) => p.startsWith(d))) continue;
    if (deps && inert(p)) continue;
    h.update(`${blob} ${p}\n`);
  }
  return (keyMemo[check] = h.digest("hex"));
}

// FNV-1a of the puzzle id: stable across runs and machines. The one slicing
// rule, shared with tools/smoke_test.js's CI_SLICE.
function inSlice(id, i, n) {
  let h = 2166136261;
  for (const c of String(id)) h = Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0;
  return h % n === i;
}

function readCache(file) {
  try { return JSON.parse(fs.readFileSync(file, "utf8")); } catch (e) {
    if (e.code === "ENOENT") return {};
    throw e;
  }
}

// A short tag of a puzzle's key (its blob and its sidecar's): enough to tell
// that the content changed since it was last checked, at a tenth of the size.
const tag = (blob) => crypto.createHash("sha1").update(blob).digest("hex").slice(0, 10);

/* The order a capped run takes uncached puzzles in. First every puzzle whose
   content no run has checked (new, or edited since its last check, whatever
   code checked it), so an edit is checked by the next push. Then the rest by
   how long ago a run last checked them, oldest first, so successive runs walk
   the whole slice instead of re-checking the same head of it after every
   code change. Ties keep tree order. */
function byOwed(entry, list) {
  const seen = (entry && entry.seen) || {};
  const rank = ([p, blob]) => {
    const s = seen[p];
    return s && s[0] === tag(blob) ? s[1] : -1;
  };
  return list.map((pb, n) => [rank(pb), n, pb]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map((r) => r[2]);
}

/* The ids in slice i/n whose cached result for `check` is missing or stale,
   in the order byOwed gives. */
function uncached(cache, check, i, n) {
  const entry = cache[check];
  const pass = entry && entry.code === codeKey(check) ? entry.pass : {};
  const owed = [...puzzles()].filter(([p, blob]) => inSlice(idOf(p), i, n) && pass[p] !== blob);
  return byOwed(entry, owed).map(([p]) => idOf(p));
}

/* The results file a passing slice writes: the puzzles it checked, by id. */
function resultsFor(check, ids, shapes, deferred) {
  const byId = new Map([...puzzles()].map(([p, blob]) => [idOf(p), [p, blob]]));
  const pass = {};
  for (const id of ids) if (byId.has(id)) pass[byId.get(id)[0]] = byId.get(id)[1];
  const later = {};
  for (const id of deferred || []) if (byId.has(id)) later[byId.get(id)[0]] = byId.get(id)[1];
  return { check, code: codeKey(check), pass, shapes, deferred: later };
}

/* How many uncached puzzles one slice checks per run: the push suite's
   budget for corpus coverage. The code key covers most of tools/, so nearly
   every code push leaves the whole corpus (~96k puzzles) uncached, and no
   per-run budget a push can afford refills it: the cache does not converge on
   master, and the cap, not the corpus, sets what a run costs. A slice spends
   ~3.7 minutes booting and loading and ~2.3 s per puzzle it sweeps; with the
   sample every slice carries (tools/smoke/corpus.js) and this many more, a
   slice fits tests.yml's run target beside the page build. The run checks
   SLICES x this many, new and edited puzzles first, then the longest
   unchecked (byOwed); the rest are `deferred` (named in each results file, so
   merge does not take them for a slice that never ran). The cache-free sweep
   of the whole corpus is nightly-smoke.yml's. CT_MAX_UNCACHED overrides it. */
const MAX_UNCACHED = 25;
function capUncached(ids) {
  const max = +process.env.CT_MAX_UNCACHED || MAX_UNCACHED;
  return { now: ids.slice(0, max), deferred: ids.slice(max) };
}

function merge(cacheFile, resultsDir, outFile, shapesDir) {
  const cache = readCache(cacheFile);
  const all = puzzles();
  const results = fs.existsSync(resultsDir)
    ? fs.readdirSync(resultsDir).filter((f) => f.endsWith(".json"))
      .map((f) => JSON.parse(fs.readFileSync(path.join(resultsDir, f), "utf8")))
    : [];
  const out = {};
  let bad = 0;
  for (const check of Object.keys(CHECKS)) {
    const code = codeKey(check);
    const old = cache[check] && cache[check].code === code ? cache[check] : { pass: {}, shapes: {} };
    // `seen` and `run` carry across a code change; `pass` and `shapes` do not.
    const run = ((cache[check] && cache[check].run) || 0) + 1;
    const seen = {};
    for (const [p, s] of Object.entries((cache[check] && cache[check].seen) || {})) if (all.has(p)) seen[p] = s;
    const entry = { code, pass: {}, shapes: { ...old.shapes }, run, seen };
    let fresh = 0;
    for (const [p, blob] of Object.entries(old.pass)) if (all.get(p) === blob) entry.pass[p] = blob;
    for (const r of results.filter((r) => r.check === check && r.code === code)) {
      for (const [p, blob] of Object.entries(r.pass)) {
        if (all.get(p) === blob) { fresh += entry.pass[p] ? 0 : 1; entry.pass[p] = blob; seen[p] = [tag(blob), run]; }
      }
      for (const [k, v] of Object.entries(r.shapes || {})) entry.shapes[k] = entry.shapes[k] || v;
    }
    out[check] = entry;
    // A puzzle a passing slice deliberately left for a later run (capUncached)
    // is owed, not failed; one no slice mentions is a slice that failed.
    const deferred = new Set();
    for (const r of results.filter((r) => r.check === check && r.code === code)) {
      for (const [p, blob] of Object.entries(r.deferred || {})) if (all.get(p) === blob) deferred.add(p);
    }
    const unchecked = [...all.keys()].filter((p) => !entry.pass[p]);
    const missing = unchecked.filter((p) => !deferred.has(p));
    const owed = unchecked.length - missing.length;
    console.log(`${check}: ${all.size - unchecked.length} of ${all.size} puzzles pass `
      + `(${fresh} newly passed in this run, ${owed} deferred to later runs)`);
    if (missing.length) {
      bad++;
      console.error(`FAIL: ${check} has no passing result for ${missing.length} puzzle(s), e.g. `
        + missing.slice(0, 5).join(", ") + " (a slice failed or never ran)");
    }
    if (shapesDir) {
      fs.mkdirSync(shapesDir, { recursive: true });
      fs.writeFileSync(path.join(shapesDir, path.basename(check, ".js") + ".json"),
        JSON.stringify({ slice: 0, of: 1, shapes: entry.shapes, partial: owed > 0 }));
    }
  }
  fs.writeFileSync(outFile, JSON.stringify(out));
  return bad;
}

module.exports = { CHECKS, SMOKE_DEPS, INERT, codeKey, puzzles, inSlice, readCache, uncached, resultsFor, idOf,
  capUncached, merge, byOwed, tag, MAX_UNCACHED };

if (require.main === module && process.argv[2] === "--drop-cached") {
  const cache = readCache(process.argv[3]);
  for (const item of fs.readFileSync(0, "utf8").split("\n").filter(Boolean)) {
    const [file, slice] = item.split(" ");
    const m = /^(\d+)\/(\d+)$/.exec(slice || "");
    if (CHECKS[file] && m && +m[1] > 0 && !uncached(cache, file, +m[1], +m[2]).length) {
      console.error(`${item}: every puzzle cached, skipped`);
      continue;
    }
    console.log(item);
  }
} else if (require.main === module && process.argv[2] === "merge") {
  process.exit(merge(...process.argv.slice(3, 7)) ? 1 : 0);
} else if (require.main === module) {
  console.error("usage: node tools/ci_cache.js --drop-cached <cache> | merge <cache> <results dir> <out> [<shapes dir>]");
  process.exit(2);
}
