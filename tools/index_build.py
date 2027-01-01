#!/usr/bin/env python3
"""The index build and its caches: each puzzle's row (index_row), puzzles/index.json and puzzles/idx/, and
bringing the deploy's index up to this checkout.

tools/fetch_puzzle.py keeps the command line (--reindex and friends) and imports index_row: the row cache keys its
rows as index_build.index_row."""

import fnmatch
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

import clue_types  # the closed list of clue types; see tools/clue_types.py
import enjoyment  # how much solvers enjoyed a puzzle; see tools/enjoyment.py
import provenance  # where each puzzle came from; see tools/provenance.py
import puzzle_paths  # where each file lives; see tools/puzzle_paths.py
import puzzle_style  # whether a puzzle is a cryptic at all
import puzzle_tags  # what is unusual about a puzzle; see tools/puzzle_tags.py
import series as series_meta  # what each series IS; see tools/series.py
import setters  # which setters have a page; see tools/setters.py
import shim_record  # each shim's hash, vouched for by its stat
import solver_pick  # the "Solvers' pick" mark: clues two or more commenters named; see tools/solver_pick.py
import style_profile  # its bands, which the views in an index row depend on
import whole_set  # one pass over the set at a time
from json_merge import write_atomic  # every puzzle file's layout, written whole or not at all
from puzzle_io import clue_coverage, puzzle_is_annotated, puzzle_is_solved, read_puzzle_view, stuck_unsolved, unannotated_clues
from puzzle_paths import puzzle_files, shim_path
from shims import COMPACT, has_blog_hints, shim_text, with_blog_facts
from source_rows import SOURCE_ANSWER_WRONG



def corpus_row(path):
    """What the corpus counts need from one puzzle: (series, annotated,
    blog, clues, annotated clues). The same reads as index_row() with none of its
    writes -- no shim, no hash, no difficulty -- so counting the corpus does not
    rebuild it."""
    p = read_puzzle_view(path)
    annotated = puzzle_is_annotated(p)
    blog = not annotated and has_blog_hints(with_blog_facts(p))
    entries = p.get("entries", [])
    return (p["series"], annotated, blog, len(entries),
            sum(1 for e in entries if e.get("annotation")))


def index_row(path):
    """Write the puzzle's shim and return its row of the index, all but the
    difficulty, which reindex() adds from the corpus-wide ratings. One read of
    the file does both: the row hashes the shim bytes just written."""
    import puzzle_integrity  # lazy: it imports this module
    p = read_puzzle_view(path)
    shim, text = shim_path(path), shim_text(path, p)
    data = text.encode("utf-8")
    # Most edits to this code change few shims, and in CI, where the disk is still taking the checkout, to write one waits
    # some 10 ms for it, twice what making the row takes. One that is the same already is only given the new time.
    if shim.exists() and shim.read_bytes() == data:
        os.utime(shim)
    else:
        shim.write_bytes(data)
    missing = len(unannotated_clues(p))
    annotated = puzzle_is_annotated(p)
    browser = with_blog_facts(p)
    blog = browser["blog"]["name"] if not annotated and has_blog_hints(browser) else None
    coverage = clue_coverage(p)
    return {
        "id": p["id"],
        "number": p["number"],
        "series": p["series"],
        "name": p["name"],
        **({"setter": p["setter"]} if "setter" in p else {}),
        # As in the file: `date` (YYYY-MM-DD) for a paper, `year` for a book.
        **{k: p[k] for k in ("date", "year") if k in p},
        # The generated shim, because that is what app.js injects — the
        # .json beside it is the source the shim was built from.
        "file": shim.name,
        # What a puzzle page is made from (build_seo_pages.page_key): the view
        # of the puzzle with its blog's facts, hashed. The page cache keys on
        # this instead of the solver's code, so a solver commit re-renders the
        # pages whose view it changed; likewise what the page says of answers that
        # are ours (provenance.unverified). Build-only: index_idx leaves it out.
        "pageView": view_hash([browser, provenance.unverified(browser)]),
        # Annotated clues per clue family (tools/clue_types.py family_hits),
        # written only where there are any. Build-only: write_index sums the
        # rows into each family's `n` in the index's clueTypes.
        **({"famHits": hits} if (hits := clue_types.family_hits(p)) else {}),
        # content hash → app.js appends it as ?v= so browsers never serve a
        # stale puzzle after a re-annotation (see docs/APP.md, cache busting)
        "v": hashlib.md5(text.encode("utf-8")).hexdigest()[:8],
        "annotated": annotated,
        # Written only on a puzzle that has hints and lacks some, most often
        # because a data fix cleared the clues it changed: how many it lacks.
        # The annotation queues take these first, since a run annotates only
        # the missing clues (tools/annotate_check.py to_write) and is cheap.
        **({"unannotated": missing}
           if missing and any("annotation" in e for e in p["entries"]) else {}),
        # Written only where some clue's hints are read off a blog's
        # write-up (has_blog_hints) and the puzzle is not all ours: the
        # blog's name, which it is badged "hints via" instead of "answers
        # only". Per puzzle, because nothing ties a series to one blog.
        **({"blog": blog} if blog else {}),
        "hasSolutions": (solved := puzzle_is_solved(p)),
        # Written only where a light is blank and the answer key is a blog's
        # write-up (provenance.writeup_keyed): the solve queues never offer it
        # (cold_solvable), since no model fill of it can be written.
        **({"writeupKeyed": True} if not solved and provenance.writeup_keyed(p) else {}),
        # Written only on a partial blog key (provenance.partial_lights): how
        # many lights the blog left out. The rest are answered, so the queues
        # treat the row as answered (prereset_plan.cold_row) and the solve
        # fills only these.
        **({"partial": n} if not solved and (n := len(provenance.partial_lights(p))) else {}),
        # A model's solve that left lights blank (provenance.model_partial): the solve is offered
        # once more for those lights (cold_solvable; the solve ledger stops a second try on the same
        # inputs), and the puzzle is hinted round them either way (prereset_plan.backlog).
        **({"modelPartial": True} if not solved and provenance.model_partial(p) else {}),
        # Why no run can finish its answers: /progress/ sets it aside (set_aside.on_site).
        **({"later": cause} if not solved and (cause := stuck_unsolved(p)) else {}),
        # Written only where every blank light is one whose printed clue we do not hold (clue.unsourced):
        # there is nothing to solve, so the hint queue takes the puzzle as it stands (cold_start_row).
        **({"unsourced": len(blank)} if not solved and (blank := [e for e in p["entries"] if not e.get("solution")])
           and all(e["clue"].get("unsourced") for e in blank) else {}),
        # Written only where the puzzle needs a preamble it does not hold
        # (puzzle_integrity.awaits_preamble): the annotation pickers leave it out.
        **({"awaitsPreamble": True} if puzzle_integrity.awaits_preamble(p) else {}),
        # Written only on a numerical puzzle (`numeric: true`, every answer
        # digits): the annotation pickers leave it out, since wordplay reads an
        # answer as A-Z only (wordplay.letters), so no hint can be checked.
        **({"numeric": True} if p.get("numeric") is True else {}),
        # Likewise only on a quotation quiz. progress.index_counts counts both complete (puzzle_io.takes_no_hints).
        **({"quotations": True} if p.get("quotations") is True else {}),
        # Clue coverage, written ONLY where some clue is unreadable: absent
        # means every entry carries a clue, which is nearly every puzzle. The
        # browser downloads all of index.js, so a field that would say "28 of
        # 28" on every row is weight on every first load to state the default.
        # Readers take the absence as full coverage; the puzzles with a gap
        # say so by name.
        **({"clues": coverage} if coverage["present"] < coverage["total"] else {}),
        # True where the grid was solved here by a model. The site says so
        # wherever it shows those answers: a learner checking their grid is
        # entitled to know whose answer they lost to. A blog's write-up
        # (timesforthetimes, fifteensquared) is a published solve that
        # anyone can look up, so it is not ours and is not badged.
        # False, True, or "prize" / "few" where the badge words it differently
        # (provenance.index_kind); the other counts reach the puzzle page by its shim.
        "solutionsUnofficial": provenance.index_kind(p),
        # What is unusual about the puzzle (tools/puzzle_tags.py), written only
        # where something is, like `clues`. reindex() adds "big-grid", which
        # needs the whole series, from `area`, and drops `area`.
        **({"tags": tags} if (tags := puzzle_tags.tags(p)) else {}),
        "area": puzzle_tags.grid_area(p),
        # Written only for a puzzle whose clues have no wordplay
        # (tools/puzzle_style.py): the app notes it and drops the cryptic rungs.
        **({"style": style} if (style := puzzle_style.style(p)) else {}),
        # Written only on a hinted puzzle difficulty.py leaves without a band: which reason of
        # puzzle_style.UNRATED (the index's `unrated`), said where the band would be.
        **({"unrated": why} if annotated and (why := puzzle_style.unrated(p)) else {}),
        # The papers that printed this puzzle again under their own numbers;
        # reindex() turns each into a `reprints` row and drops this.
        "reprintedIn": p.get("source", {}).get("reprintedIn", []),
    }


def view_hash(view):
    """A short hash of what a puzzle page is made from (build-only `pageView`)."""
    return hashlib.sha256(json.dumps(view, sort_keys=True, ensure_ascii=False, default=str)
                          .encode("utf-8", "surrogateescape")).hexdigest()[:16]


def index_row_deps(path, row):
    """What index_row() read or wrote besides the puzzle file
    (tools/row_cache.py): the puzzle's blog facts, whether a blog found a
    nina in it, and the shim on disk, so a deleted or overwritten shim is
    written again. The shim's hash comes off tools/shim_record.py, which
    reads only the shims whose stat moved. And the puzzle's rows of the repair queue
    (shape_queue.hidden reads them): a folder of shards is no keyed data file, so a
    queue change re-makes only the rows of the puzzles it touched.

    For a puzzle the queue lists, also the key of the code and data that decide whether
    a listed clue is still flagged (row_cache.verdict_code): that code is not in the row's
    code key (row_cache.VERDICTS), so a rule edit re-makes these rows and no others.

    And the puzzle's rows of SOURCE_ANSWER_WRONG (provenance.key_corrected reads them), a
    folder of shards too.

    And the clues of it that solvers picked (solver_pick.picks): a table with new puzzles in it every day,
    so it is not in the rows' key either (row_cache.VERDICTS)."""
    import row_cache
    import shape_queue
    listed = shape_queue.listed_ids(row["id"])
    return (sidecar_blob(path), row["id"] in puzzle_tags.blogged_ninas(), shim_record.md5(shim_path(path)),
            answer_rows(row["id"]), listed, sorted(solver_pick.picks(row["id"])),
            row_cache.verdict_code() if listed else None)


def index_deps_now():
    """index_row_deps() for a pass over the corpus: the same answers, from the sidecars' folders, the
    repair queue, the answer table and the shims' record read once (tests/test_row_cache.py)."""
    import blog_store
    import row_cache
    import shape_queue
    ninas, listed_by, kept_by = puzzle_tags.blogged_ninas(), shape_queue._listed_by_puzzle(), shape_queue._kept_by_puzzle()
    answer_rows("")
    answers, shim_md5 = _ANSWER_ROWS["by"], shim_record.reader()
    rels = puzzle_paths.relatives((), puzzle_paths.PUZZLE_DIR.parent)
    lead = puzzle_paths.PUZZLE_DIR.name + "/"
    there = _sidecars_there()

    def deps(path, row):
        rel, name = rels.get(path), os.fspath(path)
        if not rel or not rel.startswith(lead) or not name.endswith(".json"):
            return index_row_deps(path, row)
        pid, stem = row["id"], rel[rel.rindex("/") + 1:-len(".json")]
        side = None
        if name[:-len(".json")] + blog_store.SUFFIX in there:
            side = _SIDECAR_BLOBS.get(rel[:-len(".json")] + blog_store.SUFFIX) or sidecar_blob(path)
        listed = shape_queue._with_kept(pid, listed_by, kept_by)
        return (side, pid in ninas, shim_md5(f"{stem}.js"), answers.get(pid, []), listed,
                sorted(solver_pick.picks(pid)), row_cache.verdict_code() if listed else None)
    return deps


def _sidecars_there():
    """The path of every sidecar on disk, as text (tools/light_index.py lists them off git)."""
    import blog_store
    return {e.path for folder in {os.path.dirname(f) for f in puzzle_files()}
            for e in os.scandir(folder) if e.name.endswith(blog_store.SUFFIX)}


def answer_rows(pid):
    """SOURCE_ANSWER_WRONG's rows of puzzle `pid`, sorted: [(entry id, row)]. The table is grouped by puzzle
    once per size of it, since index_row_deps asks for every puzzle of the corpus."""
    rows = SOURCE_ANSWER_WRONG
    n = len(rows)
    if _ANSWER_ROWS.get("n") != n:
        by = {}
        for (p, eid), row in sorted(rows.items()):
            by.setdefault(p, []).append((eid, row))
        _ANSWER_ROWS.update(n=n, by=by)
    return _ANSWER_ROWS["by"].get(pid, [])


_ANSWER_ROWS = {}


#: A map over more puzzle files than this lists the sidecars' blob ids off
#: git (sidecar_blob) rather than reading each: the listing is a fixed ~1s.
SIDECAR_LISTING_MIN = 2000


def index_rows(paths, **kw):
    """row_cache.cached_map() of index_row over `paths` (kw: its other
    options), with the sidecars' blob ids listed for it when there are many,
    then the shim hashes it took kept for the next run (shim_record.save),
    raise or not."""
    import row_cache
    import shape_queue
    paths = list(paths)
    if len(paths) > SIDECAR_LISTING_MIN:
        _SIDECAR_BLOBS.update(_clean_sidecar_blobs())
    try:
        with shape_queue.steady():
            return row_cache.cached_map("fetch_puzzle", index_row, paths,
                                        roots={"index_row_deps"}, deps=index_row_deps,
                                        deps_now=index_deps_now, **kw)
    finally:
        _SIDECAR_BLOBS.clear()
        shim_record.save()


#: {sidecar path under the repo: git blob id} of each tracked sidecar git
#: calls unmodified, held only while index_rows() runs.
_SIDECAR_BLOBS = {}


def _clean_sidecar_blobs():
    """{path under the repo: git blob id} of every tracked blog-facts sidecar
    git's own stat check (`ls-files -m`) calls unmodified; {} outside a git
    checkout."""
    import puzzle_integrity  # lazy: it imports this module
    import blog_store
    spec = f"{puzzle_paths.PUZZLE_DIR.name}/*{blog_store.SUFFIX}"
    try:
        listed = puzzle_integrity._git("ls-files", "-s", "-z", "--", spec)
        dirty = set(puzzle_integrity._git("ls-files", "-m", "-z", "--", spec))
    except (OSError, subprocess.CalledProcessError):
        return {}
    out = {}
    for rec in listed:
        meta, name = rec.split("\t", 1)
        _mode, blob, stage = meta.split()
        if stage == "0" and name not in dirty:
            out[name] = blob
    return out


def sidecar_blob(path):
    """The git blob id of the blog-facts sidecar beside the puzzle file `path`
    (the one blog_store.row_for reads), None with none. A tracked sidecar git
    calls unmodified gives its index entry's id, which names its exact bytes
    (git re-reads a file whose stat moved, or one written in the second its
    index was); a dirty, untracked or unlisted one is read and hashed as git
    hashes a blob, so the same bytes give the same id either way."""
    import blog_store
    side = blog_store.sidecar_of(path)
    if _SIDECAR_BLOBS:
        hit = _SIDECAR_BLOBS.get(puzzle_paths.relative(side, puzzle_paths.PUZZLE_DIR.parent))
        if hit:
            return hit
    try:
        data = side.read_bytes()
    except FileNotFoundError:
        return None
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def reprint_name(series, number):
    """"Globe and Mail cryptic crossword No 3,146": the name the reprinting
    paper printed over the puzzle, in the shape its own feed's names take."""
    pub, kind = series_meta.publisher(series), series_meta.kind(series)
    lead = pub if kind.lower() == pub.lower() else f"{pub} {kind.lower()}"
    return f"{lead} crossword {series_meta.display_number(series, number)}"


def reprint_rows(puzzles, renamed=None):
    """One row per paper that reprinted a puzzle, newest reprint first, taking
    each row's `reprintedIn` off it.

    The corpus holds the original only; a reprint row names the reprinting
    paper's own number and date and points at the original by id, so the paper
    stays listed while every link to it opens the one copy.

    A puzzle of a series that carries reprints (a book, the Globe and Mail,
    the Canberra Times) renamed to the puzzle it reprints (renamed, the
    {old id: new id} of tools/data/renamed_ids.json) is such a row too, at its
    old id, so its series still lists it at its own number."""
    rows = []
    for p in puzzles:
        for r in p.pop("reprintedIn"):
            rows.append({"id": series_meta.puzzle_id(r["series"], r["number"]),
                         "series": r["series"], "number": r["number"],
                         "date": r["date"],
                         "name": reprint_name(r["series"], r["number"]),
                         "reprintOf": p["id"], "originalDate": p.get("date")})
    rows += renamed_reprint_rows(puzzles, renamed or {}, {r["id"] for r in rows})
    rows.sort(key=lambda r: (series_meta.puzzle_day(r) or date.min, r["number"]), reverse=True)
    return rows


def renamed_reprint_rows(puzzles, renamed, taken):
    """A reprint row at each old id renamed to the puzzle of another series it
    reprints (renamed_ids.reprinted_in), shaped as its series' other reprint
    rows: a book's with the book's `year` and its name for the puzzle, a
    paper's with reprint_name and the print date its number names (Canberra);
    a paper whose number names no date (the Globe and Mail, whose date only
    its source.reprintedIn holds) gets the row undated. An old id in `taken`,
    already a row off a reprintedIn, gets none."""
    import renamed_ids
    by_id = {p["id"]: p for p in puzzles}
    rows = []
    for old, now in sorted(renamed_ids.reprinted_in(renamed, by_id.keys()).items()):
        if old in taken:
            continue
        series, number = series_meta.parse_id(old)
        if series_meta.is_book(series):
            when = {"year": series_meta.published(series, number)}
            name = series_meta.puzzle_name(series, number)
        else:
            day = series_meta.number_date(series, number)
            when = {"date": day.isoformat()} if day else {}
            name = reprint_name(series, number)
        rows.append({"id": old, "series": series, "number": number, **when, "name": name,
                     "reprintOf": now, "originalDate": by_id[now].get("date")})
    return rows


#: A local rebuild that finds more missing index rows than this is a cold
#: rebuild (~63k rows, ~2000 CPU-s), not a tick: it stops unless allowed.
FULL_SCAN_MISSES = 5000
FULL_SCAN_ADVICE = (
    "A full rebuild of the puzzle index costs ~2000 CPU-s. Use one of:\n"
    "  tools/low_cpu.sh python3 tools/fetch_puzzle.py --reindex-from-deploy   (the live CI index + what changed)\n"
    "  python3 tools/fetch_puzzle.py --reindex-changed                        (only files newer than the index)\n"
    "Only if a full local scan is really wanted: CT_ALLOW_FULL_REINDEX=1 (or --force-full).")


def full_reindex_allowed():
    """CI (free minutes) and an explicit CT_ALLOW_FULL_REINDEX=1 may rebuild every row."""
    return bool(os.environ.get("GITHUB_ACTIONS") or os.environ.get("CT_ALLOW_FULL_REINDEX"))


def plain_reindex_allowed():
    """May a plain --reindex start? CT_ALLOW_PLAIN_REINDEX=1 permits the command
    but keeps the miss guard (a cold row cache still stops it); only
    full_reindex_allowed() skips the guard."""
    return full_reindex_allowed() or bool(os.environ.get("CT_ALLOW_PLAIN_REINDEX"))


def reindex():
    """_reindex(), with the corpus listed once for its three maps, and the cycle collector off: every row
    lives until the index is written, and each full collection walked them all."""
    import row_cache
    with puzzle_paths.holding(), row_cache._collector_off():
        return _reindex()


#: The command that ends once the browser's puzzle files (the shims) are in puzzles/, set where they are still
#: being unpacked when the reindex starts (tools/ci_corpus_index.sh). Only the index's own rows read or write a
#: shim, so the view digests are done before it is asked, and the ratings, which need no shim and no row of the
#: index, are made in a process of their own beside the wait and the rows.
SHIMS_WAIT = "CT_SHIMS_WAIT"
#: A file to make once the index is written, for a page build started beside this run (build_seo_pages.INDEX_WAIT).
INDEX_READY = "CT_INDEX_READY"
#: "module.function"s, spaces between, to call with the index, each in a process of its own, while it is written: CI's
#: prune_shims.prune_named, and the smoke job's build_seo_pages.write_home. Named by the caller, not here: every queue
#: and scan unit loads what this module may import, and none of them builds a page.
INDEX_BESIDE = "CT_INDEX_BESIDE"


def _beside(named, index):
    import importlib
    module, _, name = named.rpartition(".")
    getattr(importlib.import_module(module), name)(index)


def _views_first():
    """The corpus listing and every view's digest, which the ratings and the index's rows both start from:
    read before the two part, so neither makes them again (puzzle_paths.snapshot)."""
    import puzzle_integrity
    import view_digest
    view_digest.digests(puzzle_files(), puzzle_integrity.listing())


def _badges():
    """_scores(), each rating cut to what a row of the index says of it."""
    ratings, snitch = _scores()
    return {pid: _badge(r) for pid, r in ratings.items()}, snitch


def _badge(rating):
    return {k: rating[k] for k in ("band", "index", "percentile", "basis")}


def _scores(scoped=False):
    """(every puzzle's rating, the SNITCH ranges a badge quotes); ({}, {}) for a scoped index or when they cannot be had."""
    try:
        if scoped:
            raise RuntimeError("scoped index")
        from difficulty import all_scores, snitch_ranges
        ratings = all_scores()
        # The NITCH each band's SNITCH-rated Times puzzles typically got,
        # which a Times badge quotes; recomputed from the ratings every time.
        return ratings, snitch_ranges(ratings)
    except Exception as err:  # any raise: the index is written without ratings, never not at all
        print(f"difficulty scoring skipped: {type(err).__name__}: {err}")
        return {}, {}


def _reindex():
    """Rebuild puzzles/index.json and puzzles/idx/ from the puzzle files on disk.

    Both are generated and untracked, so this is the one entry point: every
    local tool rebuilds through it before reading the index, rather than each
    remembering to. `--reindex` on the command line is this function, and
    tools/reindex.js is the same call for the node harnesses."""
    # Difficulty needs every puzzle at once (each rating is relative to the
    # others), so it is scored in one pass here rather than per-file. It stays
    # optional so that a checkout missing any of its data still gets a working
    # index, with the ratings left off rather than the whole file unwritten.
    # CT_REINDEX_IDS (comma-separated puzzle ids, set by tools/reindex.js
    # scoped()) indexes just those puzzles: a tool that boots the app on a few
    # puzzles need not pay for 57k. Ratings are relative to the whole corpus, so
    # a scoped index carries none.
    only = {i for i in os.environ.get("CT_REINDEX_IDS", "").split(",") if i}
    _phase("start")
    import parallel
    import renamed_ids
    import row_cache
    scored = None
    if os.environ.get(SHIMS_WAIT) and not only:
        _views_first()
        _phase("view digests, before the shims")
        scored = parallel.aside(_badges)
        subprocess.run(os.environ[SHIMS_WAIT], shell=True, check=True, stdout=sys.stderr)
        _phase("waiting for the shims")
    if only:
        puzzles = [index_row(f) for f in puzzle_files() if f.stem in only]
    else:
        # The rows first, so the miss guard stops a local cold rebuild before
        # the (also expensive) corpus-wide scoring starts.
        try:
            puzzles = index_rows(renamed_ids.without_copies(puzzle_files()),
                                 max_miss=None if full_reindex_allowed() else FULL_SCAN_MISSES)
        except row_cache.TooManyMisses as err:
            raise SystemExit(f"refusing a local full scan: {err}.\n{FULL_SCAN_ADVICE}")
    _phase("rows")
    big = puzzle_tags.big_grids([(row["id"], row["series"], row.pop("area")) for row in puzzles])
    reprints = reprint_rows(puzzles, renamed_ids.read())
    for row in puzzles:
        if row["id"] in big:
            row["tags"] = [k for k in puzzle_tags.TAGS if k in row.get("tags", []) or k == "big-grid"]
    if not only:
        stamp_annotated(puzzles, _deployed_index())
    joy = enjoyment.ratings()
    for row in puzzles:
        row["difficulty"] = None   # its place in the row; what it is comes below
        # What solvers said of it; no key where they said too little.
        if row["id"] in joy:
            row["joy"] = joy[row["id"]]
    mark_setter_fans(puzzles, joy)
    # Newest first BY DATE, not by number. The series' sequences are unrelated —
    # quiptic 1,393 and cryptic 30,073 came out the same week — and sorting on the number would bury every quiptic below every cryptic
    # forever. Ties (a Monday publishes both) put the cryptic first, so the daily
    # cryptic stays the puzzle the site opens on.
    puzzles.sort(key=lambda p: (series_meta.puzzle_day(p) or date.min,
                                p["series"] == "cryptic", p["number"]),
                 reverse=True)
    # Which paper each series belongs to, carried here rather than looked up.
    # sync/worker.js has to name the paper in a push notification — "Cryptic
    # crossword No 30,106" never says Guardian — and a Worker cannot import
    # tools/series.py or app.js. One line per series in the file it already
    # fetches beats a second table of papers that would go stale.
    #
    # A book series answers "", because one shelf reprints a dozen papers and
    # there is no one answer. That is not a hole: every book puzzle's own name
    # opens with the paper that printed it ("Guardian cryptic crossword,
    # Penguin book 5 No 18"), so CTNotify.title() has nothing to add and adds
    # nothing.
    unlisted = [dict(p, unlisted=True) for p in puzzles if series_meta.unlisted(p["series"])]
    puzzles = [p for p in puzzles if not series_meta.unlisted(p["series"])]
    _phase("tags, reprints, order")
    # Asked for only here: they are made beside all of the above, and end after it.
    ratings, snitch = scored() if scored else _scores(scoped=bool(only))
    for row in puzzles + unlisted:
        rating = ratings.get(row["id"])
        # Absent for puzzles with too little to go on — an unrated puzzle
        # shows no badge rather than a made-up one, and a hinted one says why
        # (`unrated`; tests/test_unrated_says_why.py).
        row["difficulty"] = rating and _badge(rating)
    _phase("difficulty, or the wait for it")
    # A reprint series is listed by its `reprints` rows alone, and is a paper
    # in the picker all the same.
    papers = {s: series_meta.publisher(s)
              for s in sorted({p["series"] for p in puzzles + reprints})}
    # The picker's heading for each series, beside `papers` rather than in it:
    # `papers` names the paper in a notification title, and "Times" is not the
    # Sunday Times' name.
    groups = {s: series_meta.group(s) for s in papers}
    # The browser's half of tools/data/books.json, for the same reason and by
    # the same route: app.js has to print "Penguin book 5 No 18" beside a
    # stored number and cannot read a file under tools/. Written from the
    # registry on every reindex, so the shelf is named in one place and
    # mirrored nowhere.
    books = {str(i): {k: r[k] for k in ("shelf", "volume", "was") if k in r}
             for i, r in sorted(series_meta.BOOKS.items())}
    # The series whose number is a print date (numberIsDate), each with its
    # row name ("Canberra Times"): app.js prints the day in the date
    # column and this in the title slot, as hub_row() does, and cannot read
    # series.py.
    dated = series_meta.date_numbered()
    # The series once date-numbered, each with the last day whose puzzle also
    # answers to <series>-YYYYMMDD: app.js legacyIds() mirrors
    # series.legacy_ids() off it, so a saved grid or link keeps resolving.
    date_ids = {s: series_meta.meta(s)["dateIdsUntil"] for s in sorted(series_meta.SERIES)
                if "dateIdsUntil" in series_meta.meta(s)}
    # Each puzzle whose number the paper printed twice, with the number a reader
    # is shown for it (series.printed_number).
    twice = {series_meta.puzzle_id(s, n): series_meta.printed_number(s, n)
             for s in sorted(series_meta.SERIES) for n in series_meta.meta(s).get("printedTwice", {})}
    # The clue types, their families and blurbs: app.js names and explains a
    # type from this and has no table of its own.
    index = {"latest": puzzles[0]["id"] if puzzles else None,
             "papers": papers, "groups": groups, "books": books, "dateNumbered": dated,
             "dateIdsUntil": date_ids, "printedTwice": twice,
             "formerIds": {s: series_meta.meta(s)["formerIds"] for s in sorted(series_meta.SERIES)
                           if "formerIds" in series_meta.meta(s)},
             # Each setter who has a page (tools/setters.py), by the name the
             # files spell, with its /setters/<slug>/: open.js links the
             # name under the puzzle's title from it.
             "setterPages": setters.table(puzzles),
             "tags": puzzle_tags.TAGS,
             "unrated": puzzle_style.UNRATED,
             "snitchRanges": snitch, "puzzles": puzzles, "reprints": reprints,
             "unlisted": unlisted}
    if not only:
        index["build"] = index_build()
    _phase("the tables beside the rows")
    beside = [parallel.aside(_beside, named, index) for named in os.environ.get(INDEX_BESIDE, "").split()]
    write_index(index)
    for wait in beside:
        wait()
    if not only:  # every row made or reused with the shim it hashed: none left unchecked
        (puzzle_paths.PUZZLE_DIR / LAZY_SHIMS).unlink(missing_ok=True)
    if os.environ.get(INDEX_READY):
        Path(os.environ[INDEX_READY]).touch()
    _phase("write")
    return index


_PHASE = [None]


def _phase(what):
    """reindex()'s seconds since the last phase, on stderr, when
    row_cache.TIMES_ENV is set (the deploy sets it)."""
    import row_cache
    now = time.monotonic()
    if os.environ.get(row_cache.TIMES_ENV) and _PHASE[0] is not None:
        print(f"reindex: {what} {now - _PHASE[0]:.1f}s", file=sys.stderr, flush=True)
    _PHASE[0] = now


#: The worker's config, where the live site's address is written once (SITE).
WRANGLER_TOML = Path(__file__).resolve().parent.parent / "sync" / "wrangler.toml"


def deployed_index_url():
    """The live site's puzzles/index.json, which the deploy builds in full; the
    host is sync/wrangler.toml's SITE, the one place it is written."""
    import tomllib
    with open(WRANGLER_TOML, "rb") as f:
        return tomllib.load(f)["vars"]["SITE"] + "/puzzles/index.json"


#: What the index's corpus-wide parts (reprints, papers, books, the row order)
#: are made by, beside the rows the build's `rows` key covers: a change to
#: any since the deployed commit makes the deployed index unusable here.
INDEX_SHAPE_FILES = ("tools/index_build.py", "tools/series.py", "tools/data/renamed_ids.json",
                     "tools/data/books.json")


def stamp_annotated(rows, before, today=None):
    """Write `annotatedOn` ("YYYY-MM-DD", the day this build first saw it) on the
    rows of puzzles that are news, off `before`, the index the last build
    published (None when it could not be had, and nothing is stamped).

    sync/worker.js announces a stamped puzzle once, and nothing else: the stamp
    is the one record of "first annotated", written here because the build is
    the only place that sees an index before and after. A row keeps the stamp it
    had. A new stamp goes to an annotated puzzle that was absent or unannotated
    before AND is no older than the newest annotated puzzle of its series then,
    so the annotation backfill, which works backwards through the archive, stamps
    none of what it fills, and a puzzle annotated before stamps existed never has
    one."""
    if before is None:
        return
    prior = {r["id"]: r for key in ("puzzles", "unlisted") for r in before.get(key, [])}
    newest = {}
    for r in prior.values():
        day = series_meta.puzzle_day(r)
        if r.get("annotated") and day and day > newest.get(r["series"], date.min):
            newest[r["series"]] = day
    today = today or datetime.now(timezone.utc).date().isoformat()
    for row in rows:
        was = prior.get(row["id"])
        if was and was.get("annotatedOn"):
            row["annotatedOn"] = was["annotatedOn"]
        elif row.get("annotated") is True and not (was and was.get("annotated")):
            day = series_meta.puzzle_day(row)
            if day and day >= newest.get(row["series"], date.min):
                row["annotatedOn"] = today


def index_build():
    """{"commit": the checkout's HEAD, "rows": the row cache's code key for
    index_row}: what reindex_from_deploy() needs to tell whether this index is
    the one another checkout would build."""
    try:
        head = _git("rev-parse", "HEAD").strip()
    except (OSError, subprocess.CalledProcessError):
        head = None
    return {"commit": head, "rows": _rows_code()}


def _rows_code():
    """What a row of the index is made by: the row cache's key for index_row, and the code
    of the shape verdict that key leaves to each listed puzzle's deps (row_cache.VERDICTS). A
    deployed index is taken whole, so it must be the same on both."""
    import row_cache
    # index_row's key leaves the view's code out (row_cache.VIEWED; each row's deps hold the view's
    # digest instead): a deployed index made by other view code has other views in its rows.
    return (row_cache.code_for("fetch_puzzle", "index_row", {"index_row_deps"}) + "+" + row_cache.verdict_code()
            + "+" + row_cache.code_for("view_digest", "digest_row")
            + "".join("+" + hashlib.sha1(f.read_bytes()).hexdigest()[:16] for f in (style_profile.DATA, solver_pick.DATA)))


def _git(*args):
    return subprocess.run(["git", *args], cwd=puzzle_paths.PUZZLE_DIR.parent, check=True,
                          capture_output=True, text=True, timeout=120).stdout


#: The pauses, in seconds, before each further try of a fetch the network failed.
FETCH_PAUSES = (2, 5, 10)


def _deployed_index():
    """The live site's index, or None with the reason printed."""
    url = deployed_index_url()
    req = urllib.request.Request(url, headers={"User-Agent": "cryptic-teacher-reindex"})
    for pause in (*FETCH_PAUSES, None):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except (OSError, ValueError) as err:
            # a network failure (a name not resolved, a reset, a 5xx) may pass; a 404 or a bad body is the site's answer
            passing = isinstance(err, OSError) and not (isinstance(err, urllib.error.HTTPError) and err.code < 500)
            if pause is None or not passing:
                print(f"deployed index: could not fetch {url}: {err}")
                return None
            time.sleep(pause)


def _deployed_usable(index):
    """The commit the deployed index was built at, when this checkout would
    build the same rows from the same files (else None, the reason printed)."""
    build = index.get("build") or {}
    commit = build.get("commit")
    if not commit or not build.get("rows"):
        print("deployed index: carries no build stamp")
        return None
    import git_ancestry
    try:
        if git_ancestry.newer_than_by_a_day(puzzle_paths.PUZZLE_DIR.parent, commit, "HEAD"):
            raise OSError("newer than HEAD")
        _git("merge-base", "--is-ancestor", commit, "HEAD")
    except (OSError, subprocess.CalledProcessError):
        print(f"deployed index: built at {commit[:11]}, not an ancestor of HEAD here")
        return None
    if subprocess.run(["git", "diff", "--quiet", commit, "--", *INDEX_SHAPE_FILES],
                      cwd=puzzle_paths.PUZZLE_DIR.parent).returncode:
        print(f"deployed index: {' / '.join(INDEX_SHAPE_FILES)} moved since {commit[:11]}")
        return None
    # The repair queue drains every few minutes, so the deploy is nearly always
    # behind on it. It is no part of the key: a row's deps carry the puzzle's own
    # queue rows (index_row_deps), and _queue_moved_ids() names the rows to re-make.
    if build["rows"] != _rows_code():
        print(f"deployed index: index_row's code or data moved since {commit[:11]}")
        return None
    return commit


def _queue_by_puzzle(rows):
    """{puzzle id: {clue: reason}} of the queue's rows: all of the queue a
    puzzle's row reads (not `tried`, `tries`, which hide nothing)."""
    out = {}
    for r in rows or []:
        pid, _, clue = r["id"].partition("#")
        out.setdefault(pid, {})[clue] = r.get("reason", "")
    return out


def _queue_moved_ids(commit):
    """The ids of puzzles whose entries in the repair queue differ from the
    queue at `commit`."""
    import shape_queue
    # read() leaves out a row asking only for a mechanical repair; so does the old side here
    old = _queue_by_puzzle([r for r in shape_queue.at_commit(commit, cwd=puzzle_paths.PUZZLE_DIR.parent) or []
                            if not r.get("reason") or shape_queue.model_reason(r["reason"])])
    try:
        new = _queue_by_puzzle(shape_queue.load_all())
    except (OSError, ValueError):
        new = {}
    return {pid for pid in old.keys() | new.keys() if old.get(pid) != new.get(pid)}


def _changed_ids(commit):
    """The puzzle ids whose files (the .json or its .blog sidecar) differ here
    from `commit`: committed since, uncommitted, or untracked."""
    rel = puzzle_paths.PUZZLE_DIR.name
    names = _git("diff", "--name-only", "--no-renames", commit, "--", rel).split()
    specs = puzzle_paths.corpus_pathspecs()
    if specs:
        names += _git("ls-files", "--others", "--exclude-standard", "-z", "--", *specs).split("\0")
    return {Path(n).name.split(".", 1)[0] for n in names if n}


def _shim_hash(path):
    """Write the puzzle's shim: (its md5[:8], the inode written)."""
    text = shim_text(path, read_puzzle_view(path))
    ino = write_atomic(shim_path(path), text)
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:8], ino


#: A shim whose ctime is this recent when it is checked is not vouched for by
#: its stat next time: a rewrite in the same clock tick could leave it alike.
SIG_RACY_NS = 2 * 10**9


def _git_dir_of(tree):
    """The git dir of the checkout at `tree` (its .git, or what a worktree's
    .git file points to), read off disk with no git process."""
    dot = Path(tree) / ".git"
    if dot.is_dir():
        return dot
    try:
        line = dot.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return (Path(tree) / line[len("gitdir:"):].strip()) if line.startswith("gitdir:") else None


def _shim_sig_file(tree=None):
    """A tree's record of the shims it has hashed: in its own git dir
    (.git/worktrees/<name> for a worktree), outside the working tree. This
    tree's without `tree`."""
    if tree is not None:
        d = _git_dir_of(tree)
        return d / "shim-sigs.json" if d else None
    return Path(_git("rev-parse", "--path-format=absolute", "--git-dir").strip()) / "shim-sigs.json"


def _read_shim_sigs(sig_file=None):
    """{shim name: [md5[:8], mtime ns, ctime ns, size, inode]}: what each shim
    hashed to when its stat was that, {} when there is no record. This tree's
    record, or the one at `sig_file`."""
    try:
        f = sig_file or _shim_sig_file()
        sigs = json.loads(f.read_text(encoding="utf-8")) if f else {}
    except (OSError, ValueError, subprocess.CalledProcessError):
        return {}
    return sigs if isinstance(sigs, dict) else {}


def _write_shim_sigs(sigs):
    try:
        write_atomic(_shim_sig_file(), json.dumps(sigs, separators=COMPACT))
    except (OSError, subprocess.CalledProcessError):
        pass


def _stat_sig(path):
    st = path.stat()
    return [st.st_mtime_ns, st.st_ctime_ns, st.st_size, st.st_ino]


def _shim_current(path, v, sigs=None, seen=None, read=True):
    """Does the puzzle's shim hash (md5[:8]) to v? Hashing every shim read all
    ~78k (1.6 GB) on every run whatever had changed (11-14, the IO monitor).
    `sigs` (_read_shim_sigs) holds what each shim hashed to at a stat: a shim
    whose stat is the recorded one is answered unread, current or not, so a
    deploy that moves every row's `v` costs no reads here either (11-15, 1.8 GB
    a run: the record then held only `v`, and a new `v` re-read every shim).
    Any write changes the stat, and only then is the shim read. `seen`
    collects the record for _write_shim_sigs. With `read` false a shim whose
    stat the record does not vouch for is not read: None, "not known", is
    answered (a missing shim is still False)."""
    shim = shim_path(path)
    try:
        sig = _stat_sig(shim)
    except OSError:
        return False
    known = (sigs or {}).get(shim.name)
    if known and known[1:] == sig:
        if seen is not None:
            seen[shim.name] = known
        return known[0] == v
    if not read:
        return None
    try:
        got = hashlib.md5(shim.read_bytes()).hexdigest()[:8]
    except OSError:
        return False
    if seen is not None and time.time_ns() - sig[1] > SIG_RACY_NS:
        seen[shim.name] = [got, *sig]
    return got == v


def _sibling_shim_dirs():
    """(puzzles/ dir, record file) of each other tree of this repo, the main
    checkout first (git worktree list order); trees without a puzzles/ are
    skipped, and the record file is None where the git dir cannot be found."""
    try:
        out = _git("worktree", "list", "--porcelain")
    except (OSError, subprocess.CalledProcessError):
        return []
    here = puzzle_paths.PUZZLE_DIR.resolve()
    trees = [Path(line[9:]) for line in out.splitlines() if line.startswith("worktree ")]
    return [(t / puzzle_paths.PUZZLE_DIR.name, _shim_sig_file(t)) for t in trees
            if (t / puzzle_paths.PUZZLE_DIR.name).is_dir()
            and (t / puzzle_paths.PUZZLE_DIR.name).resolve() != here]


def _copy_current_shim(path, v, d, record):
    """Make the puzzle's shim by copying the same-named one in sibling
    puzzles/ dir `d`, when that tree's `record` (_read_shim_sigs) vouches it
    hashes to `v` at its current stat; written whole or not at all, and never
    a file that is not `v`. A shim no record vouches for is not read: probing
    every sibling read up to ~20 trees' shims per stale one (11-15). The
    inode written, or None if not copied."""
    dest = shim_path(path)
    src = d / dest.name
    known = record.get(dest.name)
    if not known or known[0] != v:
        return None
    try:
        if _stat_sig(src) != known[1:]:
            return None
        data = src.read_bytes()
    except OSError:
        return None
    if hashlib.md5(data).hexdigest()[:8] != v:
        return None
    return write_atomic(dest, data)


def _copy_from_siblings(stale, dirs):
    """Copy what it can of `stale` [(puzzle path, v)] from the sibling trees
    `dirs` (_sibling_shim_dirs), one tree's record in memory at a time (each
    is ~7 MB of JSON). ([(shim, v, inode)] copied, [(path, v)] left)."""
    made, todo = [], list(stale)
    for d, sig_file in dirs:
        if not todo:
            break
        record = _read_shim_sigs(sig_file) if sig_file else {}
        if not record:
            continue
        left = []
        for p, v in todo:
            ino = _copy_current_shim(p, v, d, record)
            if ino is None:
                left.append((p, v))
            else:
                made.append((shim_path(p), v, ino))
        todo = left
    return made, todo


def _record_made(seen, made):
    """Add to `seen` the shims this run wrote [(shim, md5[:8], inode)], each
    still the file written (same inode: every writer replaces, never edits in
    place) and past SIG_RACY_NS, so the next run, here or in a sibling copying
    from here, need not read them."""
    now = time.time_ns()
    for shim, h, ino in made:
        try:
            sig = _stat_sig(shim)
        except OSError:
            continue
        if sig[3] == ino and now - sig[1] > SIG_RACY_NS:
            seen[shim.name] = [h, *sig]


#: Left in puzzles/ by a reindex_from_deploy() that did not check every shim
#: against its row (lazy): some shim there may not be the row's `v`. Nothing
#: reads a shim's content in Python; the node harnesses that do boot through
#: tools/reindex.js, which sees this file and brings the shims up (or, for a
#: few puzzles, writes theirs: --write-shims). Cleared by a rebuild that
#: leaves every shim as its row says.
LAZY_SHIMS = "shims.lazy"

#: Set to 1 by tools/nightly_worktree.sh in a job's tree: the lazy rebuild makes
#: no missing shim there either (~110k of them were ~3 GB a tree).
SHIMS_ON_DEMAND = "CT_SHIMS_ON_DEMAND"


def write_shims(ids):
    """Write the shim of each puzzle in `ids` that is not already what
    shim_text() makes (the on-demand path of a harness that reads a few).
    Returns how many were written."""
    files = {f.stem: f for f in puzzle_files()}
    n = 0
    for pid in ids:
        f = files.get(pid)
        if f is None:
            continue
        text = shim_text(f, read_puzzle_view(f))
        try:
            if shim_path(f).read_text(encoding="utf-8") == text:
                continue
        except OSError:
            pass
        write_atomic(shim_path(f), text)
        n += 1
    return n


def reindex_from_deploy(lazy=True):
    """The index the deploy built (pages.yml's full reindex, live at
    deployed_index_url()), brought up to this checkout, instead of making every row
    here: a change to the code a row reaches makes all ~63k rows again, ~2000
    CPU-s a time on this machine, and CI makes the same rows for every
    deploy. Used when the deployed index was built at an ancestor of HEAD by
    the same row code and index shape (_deployed_usable); then only the
    puzzles changed since that commit get their rows made here, a puzzle no
    longer on disk loses its row, and a shim missing or not the row's `v` is
    copied from another tree whose record vouches for it, else written (~5 ms
    each, ~340 CPU-s for a tree with none). Otherwise
    reindex_changed(). Returns a line saying which.

    `lazy` (the default) makes only the shims that are missing and those of
    the puzzles whose rows it makes: of the rest, a shim the tree's record
    shows is not the row's `v` is left, and one it cannot tell without
    reading is not read. That is the 2 GB a rebuild of a tree with ~100k
    shims read and wrote after a change to what every shim holds, for files
    only a node harness reads. LAZY_SHIMS says so, and tools/reindex.js has
    the harness that reads them bring them up (lazy=False, --with-shims).
    CI makes every row, so every shim, itself."""
    index = _deployed_index()
    commit = index and _deployed_usable(index)
    if not commit:
        rebuilt = reindex_changed()
        line = "no index: full reindex" if rebuilt is None else f"re-read {rebuilt} changed puzzle file(s)"
        # A harness (not lazy) reads every shim, and a job's tree keeps none.
        made = 0 if lazy else write_shims([f.stem for f in puzzle_files() if not shim_path(f).exists()])
        return f"{line}, wrote {made} missing shim(s)" if made else line
    files = {f.stem: f for f in puzzle_files()}
    changed = (_changed_ids(commit) | _queue_moved_ids(commit)) & files.keys()
    kept = {key: [r for r in index[key] if r["id"] in files] for key in ("puzzles", "unlisted")}
    dropped = sum(len(index[key]) - len(kept[key]) for key in kept)
    index.update(kept)
    ids = {r["id"] for key in kept for r in kept[key]}
    index["reprints"] = [r for r in index["reprints"] if r.get("reprintOf") in ids]
    sigs = _read_shim_sigs()
    # A record is only ever used on a stat match, so the entries of shims not
    # checked this run (the changed rows') stay: dropping them re-read those.
    names = {shim_path(f).name for f in files.values()}
    seen = {k: s for k, s in sigs.items() if k in names}
    stale, unchecked = [], 0
    on_demand = lazy and os.environ.get(SHIMS_ON_DEMAND) == "1"
    for key in kept:
        for r in kept[key]:
            if r["id"] in changed:
                continue
            cur = _shim_current(files[r["id"]], r.get("v"), sigs, seen, read=not lazy)
            if cur is None or (cur is False and lazy and (on_demand or shim_path(files[r["id"]]).exists())):
                unchecked += 1   # lazy: not known, known stale, or not wanted until read; left as it is
            elif not cur:
                stale.append((files[r["id"]], r["v"]))
    import parallel
    # A stale shim is often current in another tree (the unit trees go days
    # between rebuilds): copy that one, and only make the shims no tree has.
    made, todo = _copy_from_siblings(stale, _sibling_shim_dirs())
    copied = len(made)
    written = parallel.pmap(_shim_hash, [p for p, _ in todo])
    made += [(shim_path(p), got, ino) for (p, _), (got, ino) in zip(todo, written)]
    # A shim that comes out other than the row says is a row that would too.
    changed |= {p.stem for (p, v), (got, _) in zip(todo, written) if got != v}
    changed |= files.keys() - ids
    _merge_rows(index, [files[i] for i in sorted(changed)])
    _record_made(seen, made)  # after the merge: by then most are past SIG_RACY_NS
    _write_shim_sigs(seen)
    mark = puzzle_paths.PUZZLE_DIR / LAZY_SHIMS
    if unchecked:
        write_atomic(mark, f"{unchecked}\n")
    else:
        mark.unlink(missing_ok=True)
    return (f"deployed index from {commit[:11]}: re-made {len(changed)} row(s), "
            f"copied {copied} shim(s), wrote {len(todo)} shim(s), left {unchecked} unchecked or stale, "
            f"dropped {dropped} row(s) with no file here")


def _fresh_stamp():
    """What makes this tree's index current, for a run waiting on another:
    HEAD, index.json's and the repair queue's mtimes, and how many puzzle
    files there are. None when any cannot be read."""
    try:
        return {"head": _git("rev-parse", "HEAD").strip(),
                "index": (puzzle_paths.PUZZLE_DIR / "index.json").stat().st_mtime_ns,
                "queue": [list(f) for f in __import__("shape_queue").stamp()],   # JSON-stable, compared after a round trip
                "files": len(puzzle_files())}
    except (OSError, subprocess.CalledProcessError):
        return None


def _fresh_stamp_file():
    return Path(_git("rev-parse", "--path-format=absolute", "--git-dir").strip()) / "reindex-fresh.json"


def _index_fresh():
    """Is this tree's index the one the last run here left, with HEAD, the
    queue and the puzzle files as they were then (no file written since)?"""
    try:
        was = json.loads(_fresh_stamp_file().read_text(encoding="utf-8"))
    except (OSError, ValueError, subprocess.CalledProcessError):
        return False
    now = _fresh_stamp()
    return bool(now) and now == was and not _files_newer(now["index"])


def reindex_from_deploy_once(lazy=True):
    """reindex_from_deploy(lazy), one at a time on this box: two at once (11-14)
    each read the corpus in parallel on a swapping host. A second run waits
    for the first; if that left this tree's index current (_index_fresh) it
    returns without doing it again. The lock is ~/.cache's, shared by every
    tree; its file stays open for the run."""
    import fcntl
    d = Path.home() / ".cache"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "reindex_from_deploy.lock", "w") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("reindex-from-deploy already running; waiting for it", file=sys.stderr)
            fcntl.flock(fh, fcntl.LOCK_EX)
            if _index_fresh() and (lazy or not (puzzle_paths.PUZZLE_DIR / LAZY_SHIMS).exists()):
                return "index already current here (a concurrent run made it)"
        # A tree waits for its index, and a unit for its tree: ten minutes at most behind another pass over the set.
        with whole_set.turn("an index made off the deploy's", most=600):
            line = reindex_from_deploy(lazy)
        stamp = _fresh_stamp()
        if stamp:
            try:
                write_atomic(_fresh_stamp_file(), json.dumps(stamp))
            except (OSError, subprocess.CalledProcessError):
                pass
        return line


def log_rebuild(mode, outcome):
    """Append "time mode outcome cpu=Ns" to reindex.log in the git common dir
    (shared by every tree, outside the working tree): the callers send this
    process's output to /dev/null, so whether the deploy's rows were reused
    and what the run cost would otherwise be unknowable."""
    import resource
    own, kids = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = own.ru_utime + own.ru_stime + kids.ru_utime + kids.ru_stime
    try:
        common = Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir").strip())
        with open(common / "reindex.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} {mode} {outcome} cpu={cpu:.0f}s\n")
    except (OSError, subprocess.CalledProcessError):
        pass


def write_index(index):
    """index.json and puzzles/idx/ from the index dict. The clue types are put
    in here, whichever way the rows were made (a full reindex, the deploy's
    index brought up to date, a few rows swapped in): each family's `n` is
    the sum of the rows' `famHits`, never a count kept in a file. A scoped
    index (CT_REINDEX_IDS) counts only its own puzzles.

    `series` ({key: {name, blurb}}) and `words` (tools/data/site_words.json,
    the hint steps' labels in ladder order) are put in the same way."""
    index["clueTypes"] = clue_types.with_counts(index["puzzles"] + index["unlisted"])
    data = Path(__file__).resolve().parent / "data"
    blurbs = json.loads((data / "series_blurbs.json").read_text(encoding="utf-8"))
    index["series"] = {k: {"name": series_meta.badge(k), "blurb": v} for k, v in blurbs.items()}
    index["words"] = json.loads((data / "site_words.json").read_text(encoding="utf-8"))
    # The progressive index beside it (tools/index_idx.py): build output too, made while the whole one is.
    import index_idx
    import parallel
    split = parallel.aside(index_idx.write, index, puzzle_paths.PUZZLE_DIR)
    compact = json.dumps(index, ensure_ascii=False, separators=COMPACT)
    write_atomic(puzzle_paths.PUZZLE_DIR / "index.json", compact + "\n", sync=False)   # a reader beside it sees a whole one
    split()
    # index.html is left alone: it is tracked and stored unstamped, and the
    # deploy workflow stamps its own checkout. A stamp written here would dirty
    # every tree that reindexed, the main checkout included, and a dirty main
    # checkout is one the job starts cannot fast-forward.
    return index


def reindex_changed():
    """reindex() for a start that only needs the index current: with no
    index.json, the full reindex; with one, only the puzzle files modified
    since it was written are re-read and their rows swapped in. Every other
    row, and the corpus-wide parts (difficulty, big-grid, reprints), are kept
    as written, so a new puzzle has no difficulty or big-grid tag until the
    next full reindex. Returns the number of rows rebuilt, or None when it
    fell back to the full pass."""
    path = puzzle_paths.PUZZLE_DIR / "index.json"
    try:
        stamp = path.stat().st_mtime_ns
        index = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        reindex()
        return None
    changed = _files_newer(stamp)
    if not changed:
        return 0
    return _merge_rows(index, changed)


def _files_newer(stamp):
    """puzzle_files() modified after `stamp` (ns), in its order: one scandir
    pass that stats each entry and makes a Path only of what changed, half
    the ~3.2 CPU-s of listing ~64k Paths and statting each (every daily tick
    runs this). The same files as its glob: pathlib's * matches dotfiles
    and follows linked folders, as is_dir() does."""
    out = []
    try:
        for top in os.scandir(puzzle_paths.PUZZLE_DIR):
            if not top.is_dir():
                continue
            for year in os.scandir(top.path):
                if not year.is_dir():
                    continue
                for e in os.scandir(year.path):
                    if (fnmatch.fnmatchcase(e.name, "*-[0-9]*.json")
                            and e.stat().st_mtime_ns > stamp):
                        out.append(Path(e.path))
    except (FileNotFoundError, NotADirectoryError):
        pass
    return sorted(out)


def mark_setter_fans(rows, joy):
    """`setterFans` ([loved or liked, rated]) on the rows of puzzles nobody rated whose setter's
    other puzzles solvers mostly loved or liked (enjoyment.setter_fans); dropped from every other row."""
    fans = enjoyment.setter_fans(rows, joy)
    for row in rows:
        row.pop("setterFans", None)
        if row["id"] in fans:
            row["setterFans"] = fans[row["id"]]


def _merge_rows(index, changed):
    """Make the rows of the puzzle files `changed` and swap them into index
    (a new puzzle added in date order), keeping each one's difficulty and
    big-grid tag from its old row; write the index. Returns how many.

    What solvers enjoyed (`joy`) is not kept from the old row: it is read from
    tools/data/enjoyment.json now, for the new rows and for every old one, since
    that file moves daily and an old word would outlive the rating that gave it
    (a puzzle that lost its rating, or a new one that earned one)."""
    rows = index_rows(changed)
    old = {r["id"]: r for key in ("puzzles", "unlisted") for r in index[key]}
    joy = enjoyment.ratings()

    def rated(row):
        row = {k: v for k, v in row.items() if k != "joy"}
        if row["id"] in joy:
            row["joy"] = joy[row["id"]]
        return row

    fresh = {}
    for row in rows:
        row.pop("area", None)
        row.pop("reprintedIn", None)   # reprint_rows() turns it into `reprints`, kept as written
        before = old.get(row["id"])
        if before:
            row["difficulty"] = before.get("difficulty")
            if "big-grid" in before.get("tags", []):
                row["tags"] = [k for k in puzzle_tags.TAGS if k in row.get("tags", []) or k == "big-grid"]
        else:
            row["difficulty"] = None
        fresh[row["id"]] = rated(row)
    stamp_annotated(list(fresh.values()), index)
    listed = [fresh.get(r["id"]) or rated(r) for r in index["puzzles"]]
    unlisted = [dict(fresh[r["id"]], unlisted=True) if r["id"] in fresh else rated(r)
                for r in index["unlisted"]]
    for row in fresh.values():
        if row["id"] not in old:
            (unlisted if series_meta.unlisted(row["series"]) else listed).append(
                dict(row, unlisted=True) if series_meta.unlisted(row["series"]) else row)
    listed.sort(key=lambda p: (series_meta.puzzle_day(p) or date.min,
                               p["series"] == "cryptic", p["number"]),
                reverse=True)
    mark_setter_fans(listed + unlisted, joy)
    index["puzzles"], index["unlisted"] = listed, unlisted
    index["latest"] = listed[0]["id"] if listed else None
    index["papers"] = {s: series_meta.publisher(s)
                       for s in sorted({p["series"] for p in listed + index["reprints"]})}
    index["groups"] = {s: series_meta.group(s) for s in index["papers"]}
    write_index(index)
    return len(fresh)
