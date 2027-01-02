#!/usr/bin/env python3
"""The coverage ledger: every series' puzzles that exist, the ones filed, and
each missing puzzle in exactly one cause bucket that names the module owning
its fix.

    python3 tools/coverage.py                  # the ranked ledger
    python3 tools/coverage.py --json out.json  # the same, machine-readable
    python3 tools/coverage.py daily [--dry-run] # save it, diff against the last
                                               # save, queue a note when there is work

Unit: one puzzle of one series, deduplicated. A daily series that
tools/archive_coverage.py counts by print date (PRINTED there) is keyed by
date, every other numbered series by its number, a book by its position. A
newspaper puzzle held as a book's file (tools/data/book_twins.json), or printed
again under a held puzzle (its source.reprintedIn), is filed.
Denominators:

  printed dailies   every print date back to the first crossword (archive_coverage),
                    less the dates the paper's own numbering says carried none
                    (surplus_dates), plus the numbers between two filed puzzles that no
                    print date has room for (undated_numbers, keyed "No <n>"), so the
                    total is the paper's own count where we hold its numbers
  numbered series   first_number() (series.py) to its last issue (lastIssue) if it has
                    ended, else to the number due today: the highest held, carried on
                    at the held run's pace (number_runs); a renumbered series counts
                    both runs; a day-count series (numberIsDayCount) its firstIssue to today's number
  canberra          print dates with a Trove article the filer read and did not skip as
                    no cryptic, or has not read yet (one puzzle a date: the series is
                    keyed by its print date)
  book              each book's printed_count (tools/data/books.json, where measured), else its
                    estimated_puzzle_count (tools/data/book_candidates.json, guessed from its
                    images, an upper bound), or the puzzles its last read split, if more
                    (book_length)

Each missing puzzle is claimed by the sources that know about it, and every
claim is a (source, cause) pair from CAUSES, read off the pipeline's own
fields, never its prose. A record that holds only prose gets that pipeline's
"*-no-cause" bucket: a gap in the record, owned by the module that wrote it.
A claim from a source that can still deliver beats one that cannot; a puzzle
no source claims is ("none", "no-source").

The ledger reads caches and files only; --commit takes the puzzles from git's
objects, so no puzzle file is needed. It is not a corpus job.
"""
import argparse
import bisect
import collections
import datetime
import fnmatch
import functools
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import archive_coverage
import canberra_london_numbers
import coverage_plans
import cryptic_epoch
import dir_cache
import downloads
import file_trove_puzzles
import ft_pdf_failed
import gitio
import media_manifest
import reprints
import scan_queue
import series as series_meta
import wake_room

ROOT = Path(__file__).resolve().parent.parent


HOME = Path.home()
STATE = Path(os.environ.get("COVERAGE_STATE", HOME / ".cache" / "coverage_ledger"))
BLOGS = downloads.ROOT
FT_PDF = BLOGS / "ft-pdf"
TROVE = downloads.TROVE
ROOM = "cryptic-crosswords"
TOP = 3

Cause = collections.namedtuple("Cause", "owner fix actionable unknown")

#: report.json puzzles[].status of a book position that was not filed.
BOOK_PUZZLE_STATUSES = [
    ("shortlist", "tools/grid_verdict.py", "two or three plausible fills: a person picks"),
    ("damaged-light-list", "tools/parse_penguin_book.py", "fills exist but the OCR lost clues: the book reader"),
    ("no-solution", "tools/parse_penguin_book.py", "no grid prints this light list: a misread enumeration or order"),
    ("budget-exhausted", "tools/acquire_book.py", "the search ran out (NODE_BUDGET, WALL_SECONDS)"),
    ("unparseable", "tools/reconstruct_grid.py", "the light spec was refused"),
    ("rejected-before-search", "tools/grid_verdict.py", "the spec failed the plausibility gate"),
    ("unique-refused", "tools/acquire_book.py", "exact-unique and the filer refused it: report.json filing_problems"),
    ("unique-not-filed", "tools/acquire_books.sh", "exact-unique and filed, yet the corpus lacks it: its publish failed (.books.log)"),
    ("clues-only-refused", "tools/clues_only.py", "the clues-only filer refused it: report.json filing_problems"),
    ("cut-short", "tools/acquire_books.sh", "the re-read's 90-minute bound ended the run before this search landed"),
    ("split-moved", "tools/acquire_book.py", "this read split the book differently: the leaf is filed under another position (report.json filed_as)"),
    ("id-taken", "tools/acquire_book.py", "this read split the book differently and another puzzle holds this leaf's id"),
    ("reprint", "tools/acquire_book.py", "the leaf is a held puzzle reprinted: kept as a reading of it (report.json reprint_of)"),
    ("duplicate-in-read", "tools/acquire_book.py", "the scan holds this leaf's page twice: filed once, under the first position (report.json same_as)"),
    ("unknown-status", "tools/acquire_book.py", "a status coverage.BOOK_PUZZLE_STATUSES does not list: add it"),
]


def ask_commit(commit):
    """Have the filed puzzles read off `commit`, for a process whose tree holds no puzzle files."""
    archive_coverage.COMMIT = commit


@functools.cache
def _committed(root, commit):
    """{series: {path: blob}} of the puzzles/<series>/<year>/*.json that `commit` of `root` holds."""
    out = collections.defaultdict(dict)
    for rec in gitio.out("ls-tree", "-r", "-z", commit, "--", "puzzles/", repo=root).split("\0"):
        meta, _, path = rec.partition("\t")
        parts = path.split("/")
        if len(parts) == 4 and path.endswith(".json"):
            out[parts[1]][path] = meta.split()[2]
    return dict(out)


@functools.cache
def _blobs(root):
    return gitio.Blobs(root)


def puzzle_files(root, series=None, name="*"):
    """puzzles/<series>/<year>/<name>.json (every series by default): the tree's, or those ask_commit's holds."""
    commit = archive_coverage.COMMIT
    if not commit:
        return list((root / "puzzles").glob(f"{series or '*'}/*/{name}.json"))
    held = _committed(root, commit)
    return [root / path for s in ([series] if series else held) for path in held.get(s, ())
            if fnmatch.fnmatchcase(path.rsplit("/", 1)[1], f"{name}.json")]


def puzzle_text(path):
    """The text of the puzzle or clue list file `path`; None where there is none."""
    commit = archive_coverage.COMMIT
    if commit and path.is_relative_to(ROOT / "puzzles"):
        rel = path.relative_to(ROOT).as_posix()
        blob = _committed(ROOT, commit).get(rel.split("/")[1], {}).get(rel)
        data = _blobs(ROOT).get(blob) if blob else None
        return None if data is None else data.decode("utf-8")
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def committed_text(series, n):
    """The text of the held `series`-n where ask_commit has it read off git; None for a reader to open the tree's."""
    if not archive_coverage.COMMIT:
        return None
    return next((puzzle_text(p) for p in puzzle_files(ROOT, series, f"{series}-{n}")), None)


_BEGAN = _LAPPED = time.monotonic()


def lap(step):
    """Say how long `step` took, at once: a run stopped at its limit shows in its log where it was."""
    global _LAPPED
    now = time.monotonic()
    print(f"coverage: {step} took {now - _LAPPED:.1f}s ({now - _BEGAN:.0f}s so far)", file=sys.stderr, flush=True)
    _LAPPED = now



def book_status(row):
    """The BOOK_PUZZLE_STATUSES key of an unfiled report row."""
    status, filing = row.get("status"), row.get("filing")
    if filing == "refused clues-only":
        return "clues-only-refused"
    if status == "exact-unique":
        return "unique-refused" if filing == "refused" else "unique-not-filed"
    if (status or "").startswith("shortlist-of-"):
        return "shortlist"
    return status if any(s == status for s, _, _ in BOOK_PUZZLE_STATUSES) else "unknown-status"


def _causes():
    out = {}
    # The newspaper scans: archive_coverage's classes, for archive.org and the
    # Gale pages the same filer reads.
    for key, _means, fix, recoverable, owner in archive_coverage.CLASSES:
        if key == "no-scan":
            continue  # ("none", "no-source") below
        for source in (("trove",) if key == "canberra-reprint" else ("archive.org", "gale")):
            out[(source, key)] = Cause(owner, fix, recoverable, key == "refused-no-cause")
    out[("none", "no-form")] = Cause(
        "tools/data/form_parked.json", "waiting for a new puzzle form: build the form, then file the puzzle",
        False, False)
    out[("none", "cut-scan")] = Cause(
        "tools/data/better_scan.tsv", "its only scan cannot be read whole: waiting for a better one (tools/better_scan.py)",
        False, False)
    out[("none", "by-hand")] = Cause(
        "tools/data/better_scan.tsv", "read, and it needs a fix of its own: set aside (tools/better_scan.py)",
        False, False)
    out[("gale", "by-hand-only")] = Cause(
        "tools/gale_fetch.py", "only on Gale, not downloaded: tools/gale_fetch.py downloads it "
        "and the full pass files it", True, False)
    out[("gale", "not-listed")] = Cause(
        "tools/gale_docs.py", "looked up on Gale (gale_docs.CACHE): no issue that day, or its contents name no "
        "crossword; gale_docs.page_guess tries the likely pages", True, False)
    out[("gale", "page-held")] = Cause(
        "tools/ocr_full_pass.sh", "its page is downloaded and no puzzle filed: its reader's own ledger "
        "(gale_listener, gale_mephisto_read, gale_jumbo_read, gale_tls_read) says why; a reader fix rereads it",
        True, False)
    out[("gale", "downloaded")] = Cause(
        "tools/ocr_full_pass.sh", "its Gale page is downloaded and not yet read: the standing full pass "
        "(tools/ocr_full_pass.sh) lays it out and reads it", True, False)
    out[("archive.org", "page-held")] = Cause(
        "tools/edition_queue.py", "its magazine page was read and no puzzle filed: filed.jsonl says why", True, False)
    import genius_puzzles
    for key, words in genius_puzzles.LOST_CAUSES.items():
        out[("guardian", key)] = Cause("tools/genius_puzzles.py", words, False, False)
    import privateeye_wayback
    for key, words in privateeye_wayback.LOST_CAUSES.items():
        out[("wayback", key)] = Cause("tools/privateeye_wayback.py", words,
                                      key in ("not-read", "refused", "scan-not-read", "scan-unparsed"), False)
    import file_livejournal_puzzles
    for key, words in file_livejournal_puzzles.LOST_CAUSES.items():
        out[key] = Cause("tools/file_livejournal_puzzles.py", words, False, False)
    out[("times-feed", "cached-not-filed")] = Cause(
        "tools/fetch_times_feed.py", "the Times feed's copy is cached and never filed: "
        "fetch_times_feed.py --file (--daily-series, --jumbo-series or --series-file for the others)", True, False)
    out[("times-feed", "not-in-feed")] = Cause(
        "tools/fetch_times_feed.py", "searched for in the Times feed and not there (QUICK_LOST), and the blog's "
        "post prints no clue text; Cryptonite has all but one or two of its clues (listed there): "
        "another source has to print those", False, False)
    out[("none", "no-source")] = Cause(
        "tools/first_issue.py", "no source we know prints it: find one (tools/first_issue.py SOURCES)", False, False)
    out[("none", "reprint-page-missing")] = Cause(
        "tools/credit_canberra_reprints.py", "the Canberra Times reprinted it, on a day whose crossword page Trove does not "
        "have (canberra_london_numbers.NO_PAGE), and no other source we know prints it", False, False)
    out[("none", "no-issue-holiday")] = Cause(
        "tools/gale_docs.py", "no issue printed or held: a public holiday, and Gale's list of the paper's issues has "
        "none that day", False, False)
    out[("none", "no-issue")] = Cause(
        "tools/gale_docs.py", "no issue printed or held: Gale's list of the paper's issues has none that day (a strike, "
        "as in March-April 1955, or an issue lost to the archive), or the issue says no crossword was printed", False, False)
    out[("none", "not-in-gale")] = Cause(
        "tools/gale_docs.py", "not in Gale: its issue's contents name no such crossword (gale_docs.absent), and no other "
        "free source prints it", False, False)
    import file_blog_puzzles
    for blog, filer in (("timesforthetimes", "tools/file_times_puzzles.py"),
                        ("bigdave44", "tools/file_telegraph_puzzles.py")):
        out[(blog, "grid-not-tried")] = Cause(
            "tools/times_grids.py", f"rebuild its grid: times_grids.py --blog {blog} (the nightly "
            "tries every new post with clues; this bucket only fills when a run was skipped)", True, False)
        out[(blog, "answers-only")] = Cause(
            "tools/times_grids.py", "the post gives answers and wordplay, no clues (times_grids.has_clues), "
            "mostly 2007-2016: exhausted on the blog; only another source's clues can file it", False, False)
        out[(blog, "partial-post")] = Cause(
            "tools/times_grids.py", "the post hints only some of the clues: the grid search names "
            "lights no entry has (attempts.jsonl `how`: no light numbered N), more of them than "
            "times_grids.MAX_GAPS fills from the crossings (fewer is a no-grid retry); exhausted on the blog, "
            "only another source's clues can file it", False, False)
        out[(blog, "no-grid")] = Cause(
            "tools/times_grids.py", "the grid search found none (attempts.jsonl `how`); a parser fix "
            "that changes the post's lights makes it due (light_key), and a search fix needs "
            "--retry-failed", True, False)
        out[(blog, "grid-not-filed")] = Cause(
            filer, f"a grid is rebuilt and the filer's {file_blog_puzzles.FILINGS} has no row for it: "
            "run the filer, which writes one per grid", True, True)
        out[(blog, "filed")] = Cause(
            filer, "the filer filed it and puzzles/ lacks it: the nightly's commit or push lost it", True, False)
        for key, words in file_blog_puzzles.CAUSES.items():
            out[(blog, key)] = Cause(
                filer, f"the filer refused it: {words} ({file_blog_puzzles.FILINGS} `cause`)"
                + ("; a grid rebuilt from an answers-only post, exhausted on the blog" if key == "no-clue" else ""),
                key != "no-clue", False)
    import andlit_azed
    out[("andlit", "not-fetched")] = Cause(
        "tools/andlit_azed.py", "the nightly fetches its Guardian copy through andlit.org.uk's "
        "index (oldest first, 2s apart, until it is drained), then files it", True, False)
    out[("andlit", "not-read")] = Cause(
        "tools/andlit_azed.py", "its copy is cached and no filing run has tried it: andlit_azed.py file", True, False)
    for key, means in andlit_azed.CAUSES.items():
        out[("andlit", key)] = Cause(
            "tools/andlit_azed.py", f"held.json: {means}",
            key not in ("not-text", "other-puzzle", "copy-of-another", "form", "no-clue-list",
                        "special", "post-misses"), False)
    out[("ft-pdf", "not-fetched")] = Cause("tools/ft_pdf_puzzles.py", "fetch its PDF", True, False)
    import ft_pdf_puzzles
    for key, means in ft_pdf_puzzles.FETCH_CAUSES.items():
        out[("ft-pdf", key)] = Cause(
            "tools/ft_pdf_puzzles.py", f"fetch_failed.json `cause`: {means}"
            + ("; `ft_pdf_puzzles.py fetch` tries it again" if key == "transient" else "; exhausted"),
            key == "transient", False)
    out[("ft-pdf", "not-read")] = Cause("tools/ft_pdf_puzzles.py", "the PDF is fetched and never filed: run the filer", True, False)
    for key, means in ft_pdf_puzzles.REFUSAL_CAUSES.items():
        out[("ft-pdf", key)] = Cause(
            "tools/ft_pdf_puzzles.py", f"attempts.jsonl `cause`: {means}",
            key not in ("reprint", "wrong-number"), False)
    out[("ft-pdf", "refused-no-cause")] = Cause(
        "tools/ft_pdf_puzzles.py", "attempts.jsonl says filed false with prose only: "
        "`ft_pdf_puzzles.py file` rewrites its row with a `cause`", True, True)
    out[("trove", "not-read")] = Cause("tools/file_trove_puzzles.py", "fetched, never read: run the filer", True, False)
    for key, _outcome, _means, fix, recoverable, owner in file_trove_puzzles.CAUSES:
        out[("trove", key)] = Cause(owner, fix, recoverable, False)
    for outcome in ("pending", "refused"):
        out[("trove", f"{outcome}-no-cause")] = Cause(
            "tools/file_trove_puzzles.py",
            f"{outcome} with no `cause`: file_trove_puzzles.stamp_cause makes it due, the next read records one",
            True, True)
    out[("trove", "zones-arrived")] = Cause(
        "tools/file_trove_puzzles.py", "read before its clue columns were fetched; they are cached now, so "
        "the filer reads it again (due_reason ZONES_ARRIVED): nothing left to download", True, False)
    out[("trove", "zones-partial")] = Cause(
        "tools/fetch_trove.py", "some of the article's clue columns are cached, not all those its meta.json "
        "lists: `fetch_trove.py zones` downloads the missing ones", True, False)
    out[("trove", "written-not-filed")] = Cause(
        "tools/file_trove_puzzles.py", "the ledger has an id and no file holds it", True, False)
    import source_probes
    for cause, (owner, what) in source_probes.HANDOFFS.items():
        out[("discovered", cause)] = Cause(
            owner, f"a source was found by tools/source_discovery.py ({what}): {owner} takes it", True, False)
    # "no-credentials", "borrow-refused" and "lending-limit" are what reports written before
    # the borrow moved to tools/borrow_book_texts.py say.
    for status in ("no-saved-text", "no-credentials", "borrow-refused", "lending-limit", "text-not-public"):
        out[("book", status)] = Cause(
            "tools/acquire_book.py", f"archive.org said {status}: only a loan reads it, and a lent book is not copied for the site; "
            "a free copy files it (report.json status)", False, False)
    out[("book", "not-lendable")] = Cause(
        "tools/acquire_book.py", "archive.org lends no copy and will not let this account read it "
        "(book_reads.json not_lendable): out of the queue for good; only different access reads it", False, False)
    out[("book", "reread-due")] = Cause(
        "tools/acquire_books.sh", "read by an older reader, its text on disk: the hourly job reads every due "
        "book with text on disk (book_queue.py --reread), its grid searches on the desktop", True, False)
    out[("book", "loan-only")] = Cause(
        "tools/acquire_books.sh", "unread, or its text lost: only a loan reads it, and a lent book is not copied "
        "for the site; a free copy files it", False, False)
    out[("book", "not-split")] = Cause(
        "tools/parse_penguin_book.py", "no leaf of the read has this number: the splitter missed leaves, "
        "or the printed count runs high", True, False)
    out[("book", "media-down")] = Cause(
        "tools/acquire_book.py", "report.json lives on the media disk and it is not mounted: deferred, "
        "not a missing row; reads again once Media is back", True, False)
    out[("book", "read-no-report")] = Cause(
        "tools/acquire_book.py", "book_reads.json records a read under the reader in force and no report.json "
        "can be read to say why this position is unfiled", True, True)
    # A read book's per-puzzle status (tools/grid_verdict.py verdict(), and
    # the ones acquire_book.py sets itself), for each position not filed.
    for status, owner, fix in BOOK_PUZZLE_STATUSES:
        out[("book", status)] = Cause(owner, fix, status not in ("split-moved", "id-taken", "reprint", "duplicate-in-read"),
                                      status in ("unique-not-filed", "unknown-status"))
    return out


#: Every bucket a claim may land in: (source, cause) -> who owns the fix.
CAUSES = _causes()


class Ledger:
    """One series' puzzles: those that exist, those filed, and one claim per
    missing puzzle."""

    def __init__(self, name, unit):
        self.name, self.unit = name, unit
        self.exists, self.filed = set(), set()
        # The filed keys that are filed under another series (reprinted_ids, twin_ids): they are
        # in this ledger's exist and filed, and counted again by the series that holds them.
        self.reprinted = set()
        self.claims = {}
        self.notes = []
        # n -> estimated print date ordinal, for a numbered series (estimated_dates); None otherwise.
        self.estimate = None
        # n -> the ordinal print date drop_before_cryptics dates a number with no page by, for a numbered series.
        self.day = None
        # The lowest number filed from cryptic_epoch.EARLIEST_YEAR on: numbers ascend with date, so none above it is earlier.
        self.since = math.inf
        # n -> the print dates of its pages, for a numbered series.
        self.dates = collections.defaultdict(set)

    def claim(self, key, source, cause):
        if (source, cause) not in CAUSES:
            raise KeyError(f"{self.name}: ({source!r}, {cause!r}) is not in coverage.CAUSES")
        old = self.claims.get(key)
        if old is None or (not CAUSES[old].actionable and CAUSES[(source, cause)].actionable):
            self.claims[key] = (source, cause)

    def result(self):
        self.exists |= self.filed
        buckets = collections.defaultdict(list)
        for key in self.exists - self.filed:
            buckets[self.claims.get(key, ("none", "no-source"))].append(key)
        rows = []
        for (source, cause), keys in buckets.items():
            c = CAUSES[(source, cause)]
            rows.append({"source": source, "cause": cause, "puzzles": len(keys), "owner": c.owner,
                         "fix": c.fix, "actionable": c.actionable, "unknown": c.unknown,
                         "sample": sorted(map(str, keys))[:3]})
        rows.sort(key=lambda r: (not r["actionable"], -r["puzzles"]))
        return {"unit": self.unit, "exist": len(self.exists), "filed": len(self.filed),
                "missing": len(self.exists) - len(self.filed),
                "reprinted": len(self.reprinted & self.filed), "buckets": rows, "notes": self.notes}


def runs_of(keys, unsourced):
    """[[first, last]] runs of `unsourced` among `keys`: consecutive keys of
    `keys` (sorted, every key that exists) that are all in `unsourced`."""
    out = []
    for key in sorted(keys):
        if key in unsourced:
            if out and out[-1][2]:
                out[-1][1] = key
            else:
                out.append([key, key, True])
        elif out:
            out[-1][2] = False
    return [[a, b] for a, b, _ in out]


def no_source(ledgers):
    """{series: {"unit", "runs"}} of the keys only a new source can file (coverage_plans.outside:
    no source at all, or one that gives no clue text), runs in key order: print dates for a printed daily, numbers otherwise.
    Keys that are neither (an undated "No <n>") are left out. The standing
    source discovery job (tools/source_discovery.py) reads only this."""
    out = {}
    for s, led in sorted(ledgers.items()):
        if led.unit not in ("print dates", "numbers"):
            continue
        keys = {k for k in led.exists | led.filed if isinstance(k, int) or re.fullmatch(r"\d{4}-\d\d-\d\d", str(k))}
        lost = {k for k in keys - led.filed if coverage_plans.outside(*led.claims.get(k, ("none", "no-source")))
                and led.claims.get(k) not in (("none", "no-form"), ("none", "by-hand"))}
        if lost:
            runs = runs_of(keys, lost)
            out[s] = {"unit": led.unit, "count": len(lost), "runs": runs}
            if led.estimate:  # the estimated print dates of each run, for the discovery job's eras
                out[s]["dates"] = [[datetime.date.fromordinal(led.estimate(n)).isoformat() for n in run]
                                   if all(led.estimate(n) for n in run) else None for run in runs]
    return out


def jsonl(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [json.loads(ln) for ln in f if ln.strip()]
    except OSError:
        return []


def own_numbers(series):
    """The numbers of `series` with a file of their own, in puzzles/ or clues_only/."""
    out = set()
    for p in [*puzzle_files(ROOT, series, f"{series}-*"),
              *(ROOT / "clues_only" / series).glob(f"{series}-*.json")]:
        try:
            out.add(int(p.stem.rsplit("-", 1)[1]))
        except ValueError:
            pass
    return out


def held_numbers(series):
    """The numbers of `series` filed in puzzles/ or held clues-only, read off
    the file names, those held as a book's puzzle (twin_ids), and, for a series
    that carries reprints, those filed as the original they reprint
    (reprinted_ids): one puzzle, filed in both, so a rename out of the series
    is no loss. Specials (series.is_special) are
    outside the sequence and left out."""
    out = own_numbers(series)
    if series_meta.carries_reprints(series):
        out |= {series_meta.parse_id(i)[1] for i in reprinted_ids(series)}
    out |= {series_meta.parse_id(i)[1] for i in twin_ids(series)}
    return sequence_numbers(series, out)


def sequence_numbers(series, numbers):
    """`numbers` of `series` without its specials."""
    return {n for n in numbers if not series_meta.is_special(series, n)}


def twin_ids(series):
    """The ids of `series` whose puzzle we hold under another id, so it is not missing:
    a book file the newspaper copy was refused as (tools/book_twins.py), or any held
    puzzle that records this print (source.reprintedIn, tools/reprints.py)."""
    return {i for i in _twin_ids(ROOT) | _print_dates(ROOT).keys() if series_meta.parse_id(i)[0] == series}


@functools.cache
def _print_dates(root):
    commit = archive_coverage.COMMIT
    files = [*([] if commit else puzzle_files(root)), *(root / "clues_only").glob("*/*.json")]
    return reprints.print_dates(files, "coverage-print-dates", commit, root)


@functools.cache
def _twin_ids(root):
    """Every newspaper id of book_twins whose book file is held, under its own id
    or the one it was renamed to. The newspaper id is not followed through
    renamed_ids: its rows move files, and this id never had one."""
    import book_twins
    import renamed_ids
    held = {p.stem for p in [*puzzle_files(root, series_meta.BOOK_SERIES),
                             *(root / "clues_only" / series_meta.BOOK_SERIES).glob("*.json")]}
    table = root / "tools" / "data" / "renamed_ids.json"
    now = renamed_ids.current(renamed_ids.read(table), held) if table.exists() else {}
    return frozenset(v for book, v in book_twins.read(root).items() if book in held or now.get(book) in held)


def claim_twins(led, series, by_number, today):
    """Count each twin_ids puzzle of a date-keyed ledger filed: the date its recorded print
    names, else its "No <n>" key, else the
    missing print date its number falls on, counted in print days from the filed puzzle
    before it (the nearest missing date between its filed neighbours)."""
    days = list(archive_coverage.printed_dates(series, today))
    known = sorted((n, d) for n, d in by_number.items() if d in led.filed)
    for n in sorted({series_meta.parse_id(i)[1] for i in twin_ids(series)} - by_number.keys()):
        key = f"No {n}"
        printed = _print_dates(ROOT).get(series_meta.puzzle_id(series, n))
        if key not in led.exists and printed in led.exists:
            key = printed
        elif key not in led.exists:
            i = bisect.bisect(known, (n,))
            lo, hi = known[i - 1] if i else None, known[i] if i < len(known) else None
            free = [d for d in led.exists - led.filed
                    if not d.startswith("No ") and (not lo or d > lo[1]) and (not hi or d < hi[1])]
            if not free or not (lo or hi):
                continue
            number, day = lo or hi
            want = bisect.bisect_left(days, day) + n - number
            key = min(free, key=lambda d: (abs(bisect.bisect_left(days, d) - want), d))
        led.filed.add(key)
        led.reprinted.add(key)


def reprinted_ids(series):
    """The ids of `series` (one that carries reprints) filed as the puzzle of
    another series they reprint: renamed to it (renamed_ids.reprinted_in) or
    recorded on it as source.reprintedIn (tools/reprints.py), the reprint rows
    index_build.reprint_rows lists under the series."""
    return {i for i in _reprinted_ids(ROOT) if series_meta.parse_id(i)[0] == series}


def _renamed(root):
    """(renamed_ids.json's rows, the ids live to them). A clue list or book held at a renamed id is not live: it is a copy of
    the puzzle its row names (clues_only.fold_copies)."""
    import renamed_ids
    path = root / "tools" / "data" / "renamed_ids.json"
    rows = renamed_ids.read(path) if path.exists() else {}
    grids = renamed_ids.without_copies(puzzle_files(root), rows)
    return rows, ({p.stem for p in grids}
                  | {p.stem for p in (root / "clues_only").glob("*/*.json")} - rows.keys())


def _other_books():
    """The book numbers whose puzzle another book holds: each is renamed to it, its own clue list held or not."""
    import renamed_ids
    now = renamed_ids.current(*_renamed(ROOT))
    return {series_meta.parse_id(a)[1] for a, b in now.items()
            if series_meta.is_book(series_meta.parse_id(a)[0]) and series_meta.is_book(series_meta.parse_id(b)[0])
            and not renamed_ids.same_book(a, b)}


@functools.cache
def _reprinted_ids(root):
    import renamed_ids
    commit = archive_coverage.COMMIT
    files = [*([] if commit else puzzle_files(root)), *(root / "clues_only").glob("*/*.json")]
    out = set(renamed_ids.reprinted_in(*_renamed(root)))
    out |= reprints.printed_ids(files, "coverage-reprinted", commit, root)
    return frozenset(out)


def day_after(date):
    return (datetime.date.fromisoformat(date) + datetime.timedelta(days=1)).isoformat()


def partial(how, max_gaps):
    """Is this attempt's outcome a post that hints too few clues to rebuild?
    A light list missing at most `max_gaps` numbers is one times_grids'
    tolerant search puts back from the crossings (with_gaps), so an older
    attempt that stopped at the gap is a retry, not an exhausted post
    (sundaytough 2, whose blog skipped 23d)."""
    if not how.startswith("no grid: no light numbered"):
        return False
    return len(re.findall(r"\d+", how)) > max_gaps


# ------------------------------------------------------------ the sources

def blog_rows():
    """(blog, series, number, print-date candidates, cause) of every blog post
    our series key claims. A post's date is its print date or the day before."""
    import file_blog_puzzles
    import file_times_puzzles
    import times_grids
    for blog in ("timesforthetimes", "bigdave44"):
        d = BLOGS / blog
        grids = {r["post_id"] for r in jsonl(d / "grids.jsonl")}
        tried = {r["post_id"]: r.get("how") or "" for r in jsonl(d / "attempts.jsonl")}
        filings = {r["post_id"]: r["cause"] for r in jsonl(d / file_blog_puzzles.FILINGS)}
        for r in jsonl(d / "parsed.jsonl"):
            if not isinstance(r.get("number"), int):
                continue
            if blog == "timesforthetimes":
                if r.get("series") not in file_times_puzzles.LABELS:
                    continue
                key, dated = file_times_puzzles.target(r)
            else:
                key, dated = r.get("series"), True
            pid = r["post_id"]
            if pid in grids:
                cause = filings.get(pid, "grid-not-filed")
            else:
                cause = ("answers-only" if not times_grids.has_clues(r) else
                         "grid-not-tried" if pid not in tried else
                         "partial-post" if partial(tried[pid], times_grids.MAX_GAPS) else
                         "no-grid")
            day = r.get("printed") or (r.get("date") or "")[:10]
            dates = ([day] if r.get("printed") else [day, day_after(day)]) if dated and day else []
            yield blog, key, r["number"], dates, cause


def ft_pdf_rows():
    """(number, date, cause) of every FT puzzle the PDF index lists."""
    try:
        index = json.loads(media_manifest.ssd_file(FT_PDF / "index.json", "ft-pdf-index.json",
                                                   move=False).read_text())["puzzles"]
    except (OSError, ValueError, KeyError):
        return
    try:
        failed = ft_pdf_failed.load(media_manifest.ssd_file(FT_PDF / "fetch_failed.json",
                                                    "ft-pdf-fetch_failed.json", move=False))
    except OSError:
        failed = {}
    # The PDFs fetched, off the ft-pdf manifest (ft_pdf_puzzles.fetch_one
    # appends to it): no stat of each number's file on the media disk.
    pdfs = media_manifest.folder_files("ft-pdf", FT_PDF / "pdf", "*.pdf")
    last = {}
    for r in jsonl(media_manifest.ssd_file(FT_PDF / "attempts.jsonl", "ft-pdf-attempts.jsonl", move=False)):
        last[str(r.get("number"))] = r
    for n, meta in index.items():
        a = last.get(n)
        if a is not None:
            cause = None if a.get("filed") else a.get("cause") or "refused-no-cause"
        elif f"{n}.pdf" in pdfs:
            cause = "not-read"
        else:
            cause = failed[n]["cause"] if n in failed else "not-fetched"
        if cause:
            yield int(n), meta.get("date"), cause


def andlit_rows():
    """(number, cause) of every Azed andlit.org.uk's index lists, unfiled or not."""
    import andlit_azed
    try:
        held = {int(k): v for k, v in json.loads(andlit_azed.HELD.read_text()).items()}
    except (OSError, ValueError):
        held = {}
    for n in andlit_azed.index():
        cause = held.get(n) or ("not-read" if andlit_azed.cached(n) else "not-fetched")
        yield n, cause


#: What a Gale page's claim cause says of it: "downloaded, awaiting reading"
#: (no ledger row, or a row the filer scanned and has not read), else "read,
#: incomplete" (the filer read it and no puzzle filed); a filed one is "filed".
GALE_AWAITING = ("downloaded", "not-read")
GALE_STATES = ("downloaded, awaiting reading", "read, incomplete", "filed")


def gale_state(cause, filed):
    """Which of GALE_STATES a Gale page is in: `cause` is its claim cause,
    `filed` whether its issue is filed."""
    return GALE_STATES[2] if filed else GALE_STATES[0] if cause in GALE_AWAITING else GALE_STATES[1]


def gale_series(prod, date):
    """The series a Gale document of product `prod` printed on `date` belongs
    to, or None for a product with no series here (the Listener's LSNR). The
    Sunday papers sit inside TGRH and INDA, told by the weekday."""
    import gale_inbox
    if prod == "TTDA":
        return "times"
    sunday = gale_inbox.SUNDAYS.get(prod)
    if sunday and datetime.date.fromisoformat(date).weekday() == 6:
        return sunday.series
    other = gale_inbox.OTHERS.get(prod)
    return other.series if other else None


def printed_weekdays(series):
    """The weekdays `series` prints on (its Gale archive's, gale_inbox), or None for every day."""
    import gale_inbox
    for other in (*gale_inbox.OTHERS.values(), *gale_inbox.SUNDAYS.values()):
        if other.series == series and other.printed:
            return other.printed[0]
    return None


def gale_anchors(by_number):
    """[(ordinal date, number)] of the filed puzzles in `by_number` {number:
    date}, date order: gale_number's anchors."""
    return sorted((datetime.date.fromisoformat(day).toordinal(), n)
                  for n, day in by_number.items() if day and isinstance(n, int))


def gale_number(series, date, anchors):
    """The estimated puzzle number of `series`' issue of `date`: the nearest
    anchor's (gale_anchors) plus the print days between, signed. None with no
    anchor."""
    if not anchors:
        return None
    days = printed_weekdays(series) or range(7)
    at = datetime.date.fromisoformat(date).toordinal()
    i = bisect.bisect_left(anchors, (at, -1))
    near = min(anchors[max(i - 1, 0):i + 1], key=lambda a: abs(a[0] - at))
    lo, hi = sorted((near[0], at))
    between = sum(1 for o in range(lo + 1, hi + 1) if datetime.date.fromordinal(o).weekday() in days)
    return near[1] + (between if at >= near[0] else -between)


def published_url(series, n):
    """The page the filed `series`-n says it was read from, or None."""
    import puzzle_paths
    text = committed_text(series, n)
    if text is None:
        path = puzzle_paths.find(f"{series}-{n}")
        text = Path(path).read_text(encoding="utf-8") if path else "{}"
    return (json.loads(text).get("source") or {}).get("url")


def page_series(filer, paper, row):
    """The series a Gale ledger row's page is counted in: the one its paper's pages file as, but the paper's own where the
    puzzle on this very page is published there. The Independent on Sunday's pages file as the Beelzebub, and some hold
    the Prize Crossword instead (indysunday-1028): such a page stood for a Beelzebub 1028 still to land. The two series
    share numbers, and in the early years dates too, and an old row's id may name the wrong one, so the Gale document
    decides: the page's own and the published puzzle's are the same."""
    series, n = filer.filing_series(paper), page_number(row)
    if series == paper.series or n in archive_coverage.corpus(series)[1] or n not in archive_coverage.corpus(paper.series)[1]:
        return series
    try:
        doc = filer.gale_doc(filer.pages_facts(archive_coverage.CACHE / row["edition"])[0])
    except (OSError, ValueError):
        return series   # its page is not here to ask
    return paper.series if doc and doc == filer.gale_doc(published_url(paper.series, n)) else series


def gale_pages(filer):
    """(series, date, cause, number) of every Gale page downloaded and its
    issue not known filed here: a ledger row of any Gale<Paper><year> item
    (the filer's verdict as archive_coverage.verdict_class has it; number
    the one its scan read, or None), and a document in gale_fetch's
    fetched.json with no row ("downloaded"; number None)."""
    import gale_fetch
    import gale_log
    papers = [p for p in (*filer.FILERS.values(), *(x for v in filer.ALSO.values() for x in v))
              if p.key.startswith("gale")]
    seen = set()
    for row in archive_coverage.ledger().values():
        item, _, day = row["edition"].partition("/")
        paper = next((p for p in papers if p.item.match(item)), None)
        if paper is None:
            continue
        series = page_series(filer, paper, row)
        seen |= {(series, day[:10]), (filer.filing_series(paper), day[:10])}
        yield series, day[:10], archive_coverage.verdict_class(row, archive_coverage.corpus(series)[1]), page_number(row)
    prize = prize_docs()
    for key, doc in gale_log.rows(gale_fetch.FETCHED).items():
        series = "indysunday" if key.upper() in prize else gale_series(doc.get("prod", "TTDA"), doc["date"])
        if series and (series, doc["date"]) not in seen:
            seen.add((series, doc["date"]))
            yield series, doc["date"], "downloaded", None


def page_number(row):
    """The puzzle number a Gale ledger row's page prints: its verdict's, else its scan's, else None. A row
    from before the Independent on Sunday's two series were split names its puzzle indysunday-N or
    beelzebub-N; only the number is read, never that id. Without the verdict's number a page whose puzzle
    is filed was counted by its date's estimate, against a neighbour it says nothing of. A number the filer
    refused as not that date's is a misread one, and says nothing: the page goes by its date (a Sunday Times
    of 1984 whose title read "12" stood for No 12 of 1925, and its own puzzle for one with no page)."""
    verdicts = row.get("verdicts") or []
    v = next((v for v in verdicts if v.get("id")), verdicts[0] if verdicts else {})
    if v.get("cause") == "number-date-mismatch":
        return None
    puzzles = (row.get("scan") or {}).get("puzzles") or []
    return next((n for n in (v.get("number"), puzzles[0].get("number") if puzzles else None)
                 if isinstance(n, int)), None)


@functools.cache
def gale_keys():
    """{series: gale_docs.CACHE key prefixes its issue of a date is looked up under}. The Independent on
    Sunday's own prize puzzle (indysunday) has its own; its Sundays' plain entries are the Beelzebub's."""
    import gale_docs
    import gale_inbox
    out = {"times": ("TTDA/",), "listener": ("LSNR/", f"TTDA/{gale_docs.LISTENER_KIND}/"),
           "mephisto": (f"STHA/{gale_docs.MEPHISTO_KIND}/",),
           "indysunday": (f"INDA/{gale_docs.INDA_PRIZE_KIND}/",), "timesjumbo": (f"TTDA/{gale_docs.JUMBO_KIND}/",)}
    for table in (gale_inbox.OTHERS, gale_inbox.SUNDAYS):
        out |= {other.series: (f"{prod}/",) for prod, other in table.items()}
    return out


@functools.cache
def _gale_docs():
    """(gale_docs.CACHE, the documents gale_fetch holds by its own count: gale_fetch.have_docs, so one kept
    only in an edition, set aside or staged is not listed for download again), both read once."""
    import gale_docs
    import gale_fetch
    import gale_inbox
    import gale_log
    # A machine with neither an editions manifest nor fetched records (CI) never ran the downloader: nothing is
    # held beyond those records. With records and no manifest, have_docs stops: held pages would read as to download.
    if not media_manifest.path(gale_inbox.EDITIONS).exists() and not os.path.exists(gale_fetch.FETCHED):
        print("coverage: no editions manifest or fetched records here, so Gale pages count from the fetched "
              "records alone (none)", file=sys.stderr)
        return gale_docs.load(), {d.upper() for d in gale_log.rows(gale_fetch.FETCHED)}
    return gale_docs.load(), gale_fetch.have_docs()


def gale_cause(series, date, slack=0):
    """The "gale" cause of `series`' issue of `date` (ISO) that no filed page answers, off the lookups:
    "page-held" when its document is downloaded, "not-listed" when Gale was asked and names no crossword
    or no issue, else "by-hand-only". With `slack` days (an estimated date) the nearest issues count too."""
    docs, got = _gale_docs()
    day, seen = datetime.date.fromisoformat(date), set()
    for back in range(-slack, slack + 1):
        for prefix in gale_keys().get(series, ()):
            e = docs.get(prefix + (day + datetime.timedelta(days=back)).isoformat())
            if e:
                seen.add("not-listed" if "doc" not in e else
                         "page-held" if e["doc"].upper() in got else "by-hand-only")
    return next((c for c in ("page-held", "by-hand-only", "not-listed") if c in seen), "by-hand-only")


def prize_docs():
    """The documents looked up as the Independent on Sunday's own prize puzzle and not also as its Beelzebub:
    fetched.json names a document's product and date, which the two share."""
    docs, head = _gale_docs()[0], gale_keys()["indysunday"][0]
    return {e["doc"].upper() for k, e in docs.items() if k.startswith(head) and "doc" in e
            and (docs.get("INDA/" + k[len(head):]) or {}).get("doc") != e["doc"]}


@functools.cache
def _prize_absent():
    import gale_docs
    return gale_docs.absent("INDA", gale_docs.INDA_PRIZE_KIND, _gale_docs()[0])


def not_in_gale(series, date):
    """Whether the Sunday nearest `date` (ISO, estimated) is one whose issue Gale holds no Prize Crossword of
    (gale_docs.absent). Only indysunday: another paper's unlisted dates may still have their page guessed."""
    if series != "indysunday":
        return False
    day = datetime.date.fromisoformat(date) + datetime.timedelta(days=3)
    return (day - datetime.timedelta(days=(day.weekday() + 1) % 7)).isoformat() in _prize_absent()


#: Where a reader that runs on another machine publishes its ledger's rows ({"number"}), beside TROVE_LIVE.
READER_LIVE = downloads.page_folder(downloads.ROOT / "_manifests")


@functools.cache
def pages_read(series):
    """{number} of the puzzles a magazine-page reader's own ledger names: pages downloaded and read, whatever
    came of them. The Listener's ledger is on the media share; another reader's is read where its machine
    publishes it (READER_LIVE/gale-<series>.live.jsonl), and without one its pages are known by gale_cause."""
    import gale_listener
    path = gale_listener.STORE / gale_listener.LEDGER if series == "listener" else READER_LIVE / f"gale-{series}.live.jsonl"
    return {r["number"] for r in jsonl(path) if isinstance(r.get("number"), int)}


@functools.cache
def gale_spans():
    """{series: (first, last)} print dates the portal's Gale archives hold a
    series' crossword in, read off the modules that fetch them (gale_inbox's
    TTDA years and its OTHERS and SUNDAYS rows, gale_listener's and
    gale_mephisto's years), so no span is kept here. A date archive.org lacks
    inside one is there by hand only. The Times Digital Archive's portal issue
    lists hold nothing from 2015 on (read 2026-10-21), so gale_inbox.YEARS
    ends 2014."""
    import gale_inbox
    import gale_jumbo
    import gale_listener
    import gale_mephisto

    def span(first_year, last_year):
        return f"{first_year}-01-01", f"{last_year}-12-31"

    out = {"times": span(gale_inbox.YEARS[0], gale_inbox.YEARS[-1]),
           "listener": span(gale_listener.FIRST_YEAR, gale_listener.TIMES_LAST_YEAR),
           "mephisto": (gale_mephisto.FIRST.isoformat(), gale_mephisto.LAST.isoformat()),
           "timesjumbo": (gale_jumbo.FIRST.isoformat(), gale_jumbo.LAST.isoformat())}
    for other in (*gale_inbox.OTHERS.values(), *gale_inbox.SUNDAYS.values()):
        out[other.series] = span(other.years[0], other.years[-1])
    # The Independent on Sunday's numbered series is the INDA Sundays; its last issue came before its last year's end.
    beelzebub = gale_inbox.SUNDAYS["INDA"].series
    out[beelzebub] = out["indysunday"] = (out[beelzebub][0], gale_inbox.LAST_PRINTED["INDA"].isoformat())
    return out


#: The dailies whose dates with no issue in Gale's own issue list leave the target (no_issue): the Telegraph's were
#: checked 2026-12-26 (214: 148 public holidays, 21 of the 1955 strike, 45 others, mostly the stoppages of 1970-74); the
#: Times' unlisted dates of 1930-72 are Good Fridays, Boxing Days and strikes too, but for 3 with an issue.
NO_ISSUE_SERIES = ("telegraph", "times")
NO_ISSUE = "Gale has no issue that day"
#: Dates whose issue is held and says on its own page that no crossword was printed, counted as "no-issue".
NO_CROSSWORD_PRINTED = {"telegraph": ("1977-01-03",)}


def public_holiday(day):
    """Whether `day` is a day the British dailies mostly did not print for: Good Friday, the days round Christmas and
    New Year."""
    a, (b, c) = day.year % 19, divmod(day.year, 100)
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    easter = datetime.date(day.year, (h + k - 7 * m + 114) // 31, (h + k - 7 * m + 114) % 31 + 1)
    return day == easter - datetime.timedelta(days=2) or (day.month, day.day) in ((12, 26), (12, 27), (1, 1), (1, 2))


def no_issue(series, date):
    """The "none" cause of `series`' print date `date` when Gale's list of the paper's issues, asked for that very day,
    has none (its lookup's "why"); else None. An issue whose contents name no crossword is not one."""
    if series not in NO_ISSUE_SERIES:
        return None
    if date in NO_CROSSWORD_PRINTED.get(series, ()):
        return "no-issue-holiday" if public_holiday(datetime.date.fromisoformat(date)) else "no-issue"
    docs = _gale_docs()[0]
    if not any((docs.get(prefix + date) or {}).get("why") == NO_ISSUE for prefix in gale_keys().get(series, ())):
        return None
    return "no-issue-holiday" if public_holiday(datetime.date.fromisoformat(date)) else "no-issue"


def scanless(series, date):
    """The (source, cause) of a print date no archive.org item holds."""
    if cause := no_issue(series, date):
        return "none", cause
    span = gale_spans().get(series)
    return ("gale", gale_cause(series, date)) if span and span[0] <= date <= span[1] else ("none", "no-source")


def estimated_dates(by_number):
    """A function n -> estimated ordinal print date of puzzle number n, off
    `by_number` {number: ISO date} of the filed ones: interpolated between
    the filed numbers either side, else carried on from the nearest end at
    the pace of its last (or first) 20. None with fewer than two dated."""
    pts = sorted((n, datetime.date.fromisoformat(d).toordinal()) for n, d in by_number.items()
                 if d and isinstance(n, int))
    if len(pts) < 2:
        return lambda n: None
    nums = [n for n, _ in pts]

    def pace(a, b):
        return (b[1] - a[1]) / max(b[0] - a[0], 1)

    low, high = pace(pts[0], pts[min(20, len(pts) - 1)]), pace(pts[max(len(pts) - 21, 0)], pts[-1])

    def at(n):
        i = bisect.bisect_left(nums, n)
        if i == 0:
            return round(pts[0][1] - (pts[0][0] - n) * low)
        if i == len(pts):
            return round(pts[-1][1] + (n - pts[-1][0]) * high)
        (n1, d1), (n2, d2) = pts[i - 1], pts[i]
        return round(d1 + (n - n1) * (d2 - d1) / max(n2 - n1, 1))
    return at


#: How far (days) a number's estimated date may sit from an archive.org
#: periodical issue's date for the issue to be taken as that number's.
ISSUE_SLACK = 4


def periodical_dates(series):
    """Sorted ISO dates of the issues of `series` an archive.org periodical
    collection holds that nothing here fetched yet: pub_listener (the
    editions fetcher's listener group listing) and pub_nation (fetch_nation_scans'
    ids.json). Empty where the listing was never cached."""
    import fetch_archive_org_editions as fe
    import fetch_nation_scans
    import scan_fetch
    if series == "listener":
        docs = (fe.held_rows(fe.IA_GROUPS).get("listener") or {}).get("docs") or []
        # One item per issue: an issue already read at this version is not there to fetch.
        done = dir_cache.appended(media_manifest.path(fe.IA_DONE), set, fe._fold_done_row)
        return sorted({str(d["date"])[:10] for d in docs
                       if d.get("date") and (d.get("identifier"), d.get("identifier")) not in done})
    if series == "nation":
        try:
            ids = json.loads((downloads.NATION_SCANS / fetch_nation_scans.LISTING).read_text())["ids"]
        except (OSError, ValueError, KeyError):
            return []
        return sorted({d for i in ids if (d := scan_fetch.issue_date(i))})
    return []


def laid_out_dates(series):
    """{ISO date: whether its page was read} of the magazine issues of `series` whose crossword page
    fetch_nation_scans laid out."""
    import fetch_nation_scans
    if series != "nation":
        return {}
    rows = archive_coverage.ledger()
    return {r["date"]: "inputs" in rows.get(r["edition"], ())
            for r in jsonl(downloads.NATION_SCANS / fetch_nation_scans.scan_fetch.LEDGER)
            if r.get("date") and r.get("leaves")}


def listener_dates():
    """{number: print date, or None for a week the paper printed no crossword} of the Listener, from its
    index pages already on disk (gale_listener.index); a year whose page is not there has none."""
    import gale_listener
    return {r["number"]: r["date"] if gale_listener.printed(r) else None
            for r in gale_listener.index(fetch=False, times=True)}


def last_printed(series):
    """The date of the last issue of the Sunday paper `series` was printed in alone, None for one that still runs. The
    Independent on Sunday's Beelzebub ended with the paper; its cryptic (indysunday) went on, weekly, on the web."""
    import gale_inbox
    return next((gale_inbox.LAST_PRINTED[prod] for prod, row in gale_inbox.SUNDAYS.items()
                 if row.series == series and prod in gale_inbox.LAST_PRINTED), None)


#: Numbers a paper went past with no puzzle, on paper or web. The Independent on Sunday's 1361 was in its last issue
#: (20 March 2016); its website, a week behind, ran 1361 on 27 March and 1363 on 3 April. The Sunday Times printed
#: 2535 on 30 September 1973 and 2537 on 7 October; 2819 on 30 March 1980 and 2821 on 6 April.
#: indysunday 274: read off the Prize Crossword pages of consecutive Sundays: 30 April 1995 prints No 273, 7 May No 275.
#: 171 and 172 were printed: the pages of 2, 9 and 16 May 1993 misprint 173, 174 and 175. By the run (25 April is 170,
#: 23 May 174, 30 May 175) they are 171, 172 and 173, and are filed so.
#: 297 was printed: the page of 15 October 1995 misprints it "No. 295" (294 is 24 September, 295 is 1 October,
#: 296 is 8 October, 298 is 22 October), so the puzzle of the 15th is filed as indysunday-297.
#: independent 2522: 17 November 1994 prints No 2521 and 18 November No 2523. 3574: 31 March 1998 prints No 3572, the
#: paper of 1 April runs that puzzle and heading again, 2 April prints 3573 and 3 April 3575.
#: 6391: the paper of 11 April 2007 runs Tuesday's No 6390 again, and that of 12 April prints No 6392 under a note
#: saying so. 3182: the paper of 31 December 1996 apologises for having no crosswords the day before; 28 December
#: printed 3181 and the 31st 3183.
#: 688 was printed: the pages of 23 and 24 December 1988 misprint 689 and 690, and that of 27 December 691. By the
#: run (687 is the 22nd, 691 the 28th) they are 688, 689 and 690, and are filed so.
#: 5105 was printed: by the run (5102 is 24 February 2003, 5106 the 28th) the pages of 26 and 27 February, printing
#: 5103 and 5104, are 5104 and 5105, and are filed so.
#: 978 was printed: the page of 28 November 1989 misprints it 979; 27 November is 977 and the 29th 979, so it is filed so.
#: 6758 (13 June 2008) was printed only on the paper's website: Gale's list of that day's issue has no cryptic.
#: listener 398 to 433: The Listener gave these numbers of 1937-38 to a writing competition, headed "Competition No. 398"
#: (27 October 1937) to "No. 433" (30 June 1938); the one grid on each page is the solution of the puzzle two numbers
#: back. 415 (23 February 1938) is one of them. 306 is "Secret Codes", two sentences in cipher with no grid and no clues.
SKIPPED_NUMBERS = {"independent": {2522, 3182, 3574, 6391, 6758}, "indysunday": {274, 1362}, "sundaytimes": {2536, 2820},
                   # The Listener printed writing competitions under these numbers, and under No 306 two sentences in cipher.
                   "listener": {306, 398, 402, 406, 411, 415, 420, 424, 428, 433},
                   # The Times Jumbo became weekly on Saturday 6 September 1997, printed as No 126 with Brian Greer's
                   # column announcing it (Gale IF0501241285, p28). The holiday Jumbos of 1997 before it print no
                   # number, so no page gives an unfiled number below 126 its date. One filed or read still counts.
                   "timesjumbo": set(range(1, 126))}

#: Series whose SKIPPED_NUMBERS were settled by opening each number's own page: a reading of that page is of whatever
#: it prints instead (a Listener competition page carries an older puzzle's solution grid), not of the number's puzzle.
SKIPS_SEEN_ON_PAGE = {"listener"}

#: Numbers whose issue's page we hold without their puzzle: only another print gives them, and a neighbouring
#: day's held page (gale_cause's slack) is not theirs. The Independent's page of 26 February 1991 prints only
#: Concise No 1362 (tools/gale_rejected.txt).
NOT_ON_HELD_PAGE = {"independent": {1362}}


def never_printed(led, series, read):
    """The numbers of `led` that never appeared: SKIPPED_NUMBERS, and those whose estimated date is past the paper's
    last issue (last_printed): the count runs to the highest number we hold, which one misread number carries past
    the end. Not one filed, nor one a page was `read` as, but for the skips of SKIPS_SEEN_ON_PAGE."""
    missing = led.exists - led.filed - read
    gone = (led.exists - led.filed if series in SKIPS_SEEN_ON_PAGE else missing) & SKIPPED_NUMBERS.get(series, set())
    last = last_printed(series)
    if last is None:
        return gone
    end = last.toordinal() + ISSUE_SLACK
    return gone | {n for n in missing if (day := led.estimate(n)) is not None and day > end}


def claim_numbered_sources(led, series, by_number):
    """Claim each missing number of `series` no recoverable source claimed yet:
    its page read (pages_read) or, by its estimated print date, downloaded
    (gale page-held, or archive.org page-held or not-read: laid_out_dates); else on an archive.org periodical issue (archive.org
    not-fetched: fetch_archive_org_editions takes it); else inside a Gale
    archive's years (gale_cause)."""
    span = gale_spans().get(series)
    issues = periodical_dates(series)
    laid = laid_out_dates(series)
    led.estimate = led.day = estimated_dates(by_number)
    led.since = min((n for n, d in by_number.items() if d and isinstance(n, int)
                     and not cryptic_epoch.before_cryptics(d)), default=math.inf)
    if not span and not issues and not laid:
        return
    at = led.estimate
    if series == "timesjumbo":  # its holidays shift the weekly pace: gale_jumbo counts them
        import gale_jumbo

        def at(n):
            return gale_jumbo.date_of(n)[0].toordinal()
    elif series == "mephisto":  # fortnightly for years: an estimate falls between the Sundays that were looked up
        import gale_mephisto
        found = gale_mephisto.dated(by_number, _gale_docs()[0])

        def at(n):
            return found[n].toordinal() if n in found else led.estimate(n)
    elif series == "listener":  # its index dates every number: an estimate misses the double issues by weeks
        dates = listener_dates()
        led.exists -= {n for n, d in dates.items() if d is None} - led.filed

        def at(n):
            return dates[n].toordinal() if dates.get(n) else led.estimate(n)
    led.day = at
    read = pages_read(series) if span else set()
    led.exists -= never_printed(led, series, read)
    ordinals = [datetime.date.fromisoformat(d).toordinal() for d in issues]
    held = {datetime.date.fromisoformat(d).toordinal(): done for d, done in laid.items()}
    held_days = sorted(held)

    def near(days, day):
        """The day of sorted `days` nearest `day` within ISSUE_SLACK, or None."""
        i = bisect.bisect_left(days, day)
        return min((o for o in days[max(i - 1, 0):i + 1] if abs(o - day) <= ISSUE_SLACK),
                   key=lambda o: abs(o - day), default=None)
    for n in sorted(led.exists - led.filed):
        if n in led.claims and CAUSES[led.claims[n]].actionable:
            continue
        if n in NOT_ON_HELD_PAGE.get(series, ()):
            led.claim(n, "gale", "by-hand-only")
            continue
        if n in read:
            led.claim(n, "gale", "page-held")
            continue
        if series == "mephisto":
            import gale_mephisto
            if n in gale_mephisto.ABSENT:
                led.claim(n, "none", "not-in-gale")
                continue
        day = at(n)
        if day is None:
            continue
        iso = datetime.date.fromordinal(day).isoformat()
        gale = gale_cause(series, iso, ISSUE_SLACK) if span and span[0] <= iso <= span[1] else None
        issue = near(held_days, day)
        if issue is not None:
            led.claim(n, "archive.org", "page-held" if held[issue] else "not-read")
        elif gale != "page-held" and near(ordinals, day) is not None:
            led.claim(n, "archive.org", "not-fetched")
        elif gale == "not-listed" and not_in_gale(series, iso):
            led.claim(n, "none", "not-in-gale")
        elif gale:
            led.claim(n, "gale", gale)


def printed(series, paper, today):
    """A daily counted by print date: archive_coverage's classes, then the
    blogs, the FT PDFs and Gale where they can deliver what the scans cannot."""
    led = Ledger(series, "print dates")
    pageless = canberra_london_numbers.reprint_dates(series, page=False)
    reprinted = canberra_london_numbers.held_dates(series, map(puzzle_text, puzzle_files(ROOT, "canberra", "canberra-*")))
    for date, cls, _ed in archive_coverage.unfiled(paper, today):
        led.exists.add(date)
        if cls is None:
            led.filed.add(date)
        elif date in reprinted:
            led.filed.add(date)
            led.reprinted.add(date)
        elif cls == "no-scan":
            led.claim(date, *(("none", "reprint-page-missing") if date in pageless else scanless(series, date)))
        else:
            led.claim(date, "trove" if cls == "canberra-reprint" else "archive.org", cls)
    by_number = archive_coverage.corpus(series)[1]
    first = next(archive_coverage.printed_dates(series, today), None)
    for date in surplus_dates(led, by_number, first):
        led.exists.discard(date)
        led.claims.pop(date, None)
    led.exists |= set(undated_numbers(led, by_number, first))
    claim_twins(led, series, by_number, today)
    return led


#: The order surplus_dates() gives up a print date in: the claims with the
#: least evidence that a puzzle was printed that day first.
SURPLUS_ORDER = [("none", "no-issue-holiday"), ("none", "no-issue"), ("none", "no-source"), ("archive.org", "no-crossword-found"),
                 ("gale", "no-crossword-found"), ("gale", "not-listed"), ("gale", "by-hand-only")]


def number_spans(led, by_number, first):
    """[(n1, n2, span, extra)] between consecutive filed puzzles whose numbers
    and dates both rise (and before the first, from No 1 on `first`): `span` is
    the missing print dates there and `extra` how many more of them there are
    than the paper's numbering has puzzles, negative where it has more."""
    chain, last = [], ""
    for n, d in sorted(by_number.items()):
        if d and d > last and d in led.filed:
            chain.append((n, d))
            last = d
    if first is None or not chain:
        return []
    missing = sorted(led.exists - led.filed)
    filed = sorted(led.filed)
    out = []
    for (n1, d1), (n2, d2) in zip([(0, first)] + chain, chain):
        span = missing[bisect.bisect_right(missing, d1) if n1 else bisect.bisect_left(missing, d1):
                       bisect.bisect_left(missing, d2)]
        held = bisect.bisect_left(filed, d2) - bisect.bisect_right(filed, d1)
        out.append((n1, n2, span, len(span) - max(n2 - n1 - 1 - held, 0)))
    return out


def surplus_dates(led, by_number, first):
    """The missing print dates of a printed daily that its own numbering says
    carried no crossword. Between two filed puzzles whose numbers and dates
    both rise, n1 on d1 and n2 on d2, exactly n2 - n1 - 1 puzzles were
    printed; before the first filed one, n - 1 since `first` (No 1's date).
    The days a strike, a holiday or a blank page left without one are the
    surplus of missing dates over the missing numbers, given up in
    SURPLUS_ORDER, oldest first within a claim."""
    rank = {c: i for i, c in enumerate(SURPLUS_ORDER)}
    out = []
    for _n1, _n2, span, extra in number_spans(led, by_number, first):
        if extra > 0:
            span.sort(key=lambda d: (rank.get(led.claims.get(d, ("none", "no-source")), len(rank)), d))
            out += span[:extra]
    return out


def undated_numbers(led, by_number, first):
    """{key: number} of the puzzles the paper's numbering has between two
    filed ones that no print date of ours has room for (a Sunday issue, a
    date we print wrong). Keyed "No <n>", the lowest numbers not held, so the
    total is the paper's own count; each is a missing puzzle with no source."""
    out = {}
    for n1, n2, _span, extra in number_spans(led, by_number, first):
        free = [n for n in range(n1 + 1, n2) if n not in by_number]
        for n in free[:-extra if extra < 0 else 0]:
            out[f"No {n}"] = n
    return out


def claim_dated(led, source, dates, cause):
    """Claim the first of `dates` that `led` has missing."""
    for d in dates:
        if d in led.exists and d not in led.filed:
            led.claim(d, source, cause)
            return


def claim_posts(ledgers, numbered, rows, held):
    """Claim each blog post's (blog, series, number, dates, cause) for its gap.
    A dated series' post whose number `held(series)` already lists claims
    nothing: an undated post's dates are its own day and the next, so a filed
    Tuesday's post would otherwise claim a missing Wednesday."""
    have = {}
    for blog, s, n, dates, cause in rows:
        if series_meta.is_special(s, n):
            continue
        if s in ledgers:
            if s not in have:
                have[s] = held(s)
            if n not in have[s]:
                claim_dated(ledgers[s], blog, dates, cause)
        elif s in numbered:
            numbered[s][2].add((n, blog, cause))


def build(today=None):
    return render(collect(today))


def collect(today=None):
    """{series: Ledger} of every series' puzzles and claims as of `today`."""
    import file_archive_org_puzzles as filer  # slow (the OCR stack), once
    today = today or datetime.datetime.now().astimezone().date()
    lap("loading the filer")
    _print_dates(ROOT), _reprinted_ids(ROOT)
    lap("reprints recorded on held puzzles")
    ledgers = {}
    for paper in filer.PAPERS.values():
        if paper.series in archive_coverage.PRINTED and paper.series not in ledgers:
            ledgers[paper.series] = printed(paper.series, paper, today)
    lap("dailies by print date")
    pages = list(gale_pages(filer))
    numbered = {}
    for s in series_meta.SERIES:
        first = series_meta.first_number(s)
        if first is not None and s not in ledgers:
            numbered[s] = (first, held_numbers(s), set())
    lap("Gale pages and held numbers")
    gale_seen = collections.defaultdict(collections.Counter)
    anchors, dated = {}, collections.defaultdict(lambda: collections.defaultdict(set))
    for s, date, cls, n in pages:
        if s in ledgers:
            claim_dated(ledgers[s], "gale", [date], cls)
            gale_seen[s][gale_state(cls, date in ledgers[s].filed)] += 1
        elif s in numbered:
            n = n if isinstance(n, int) else gale_number(s, date, anchors.get(s) or anchors.setdefault(
                s, gale_anchors(archive_coverage.corpus(s)[1])))
            if n is not None:
                numbered[s][2].add((n, "gale", cls))
                dated[s][n].add(date)
    claim_posts(ledgers, numbered, blog_rows(), held_numbers)
    lap("blog posts")
    import fetch_times_feed
    for s, n, date in fetch_times_feed.cached_numbers():
        if s in ledgers:
            led = ledgers[s]
            if date in led.exists - led.filed and fetch_times_feed.prints_held(s, n, date, committed_text(s, n)):
                led.filed.add(date)
                led.reprinted.add(date)
            claim_dated(led, "times-feed", [date], "cached-not-filed")
        elif s in numbered:
            numbered[s][2].add((n, "times-feed", "cached-not-filed"))
    if "timesquick" in numbered:
        for n in fetch_times_feed.QUICK_LOST:
            numbered["timesquick"][2].add((n, "times-feed", "not-in-feed"))
    lap("cached feeds")
    if "genius" in numbered:
        import genius_puzzles
        for n, cause in genius_puzzles.LOST.items():
            numbered["genius"][2].add((n, "guardian", cause))
    if "cyclops" in numbered:
        import privateeye_wayback
        for n, cause in privateeye_wayback.lost().items():
            numbered["cyclops"][2].add((n, "wayback", cause))
    if "timesclub" in numbered:
        import file_livejournal_puzzles
        for n, (source, cause) in file_livejournal_puzzles.lost().items():
            numbered["timesclub"][2].add((n, source, cause))
    if "azed" in numbered:
        for n, cause in andlit_rows():
            numbered["azed"][2].add((n, "andlit", cause))
    for s in series_meta.SERIES:
        if series_meta.meta(s).get("numberIsDayCount") and s not in ledgers:
            numbered[s] = (1, held_numbers(s), set())
    for s, (_first, held, listed) in numbered.items():
        led = Ledger(s, "numbers")
        led.dates = dated[s]
        led.exists = {n for a, b in number_runs(s, held, today) for n in range(a, b + 1)}
        led.filed = held & led.exists
        # Filed under another series: a reprint kept as its original, or a puzzle whose only file is a book's.
        led.reprinted = {series_meta.parse_id(i)[1] for i in twin_ids(s)} - own_numbers(s)
        if series_meta.carries_reprints(s):
            led.reprinted |= {series_meta.parse_id(i)[1] for i in reprinted_ids(s)}
        for n, blog, cause in listed:
            if n in led.exists:
                led.claim(n, blog, cause)
                if blog == "gale":
                    gale_seen[s][gale_state(cause, n in led.filed)] += 1
        claim_numbered_sources(led, s, archive_coverage.corpus(s)[1])
        ledgers[s] = led
    if "ftcryptic" in ledgers:
        for _n, date, cause in ft_pdf_rows():
            if date:
                claim_dated(ledgers["ftcryptic"], "ft-pdf", [date[:10]], cause)
    for s, tally in gale_seen.items():
        ledgers[s].notes.append("Gale pages downloaded: " + ", ".join(
            f"{tally[k]} {k}" for k in GALE_STATES if tally[k]))
    lap("numbered series")
    ledgers["canberra"] = trove()
    lap("canberra")
    ledgers["book"] = books()
    lap("books")
    claim_discovered(ledgers)
    claim_parked(ledgers)
    claim_cut_scans(ledgers)
    drop_before_cryptics(ledgers)
    return ledgers


def drop_before_cryptics(ledgers):
    """Leave out of each ledger the missing puzzles printed before cryptics were (cryptic_epoch): none can be
    filed, so none is missing. A date-keyed puzzle is dated by its key. A number is dated by its downloaded
    pages' dates, every one early; with no page, by led.day (the Listener's index, else an estimate from the
    filed numbers and dates); never one above led.since. A key with no date (a "No <n>", a book's) stays."""
    for led in ledgers.values():
        for key in led.exists - led.filed:
            if isinstance(key, str):
                days = [key]
            elif key > led.since:
                continue
            elif not (days := led.dates.get(key)):
                day = led.day(key) if led.day else None
                days = [] if day is None else [datetime.date.fromordinal(max(day, 1)).isoformat()]
            if days and all(map(cryptic_epoch.before_cryptics, days)):
                led.exists.discard(key)
                led.claims.pop(key, None)


def claim_parked(ledgers):
    """Claim each missing puzzle parked for its form (scan_queue.FORM_PARKED) as ("none", "no-form"), over any
    other claim: no page or new source files it. One filed is not missing, so claims nothing."""
    import scan_queue
    for pid in scan_queue.by_hand(scan_queue.FORM_PARKED):
        series, n = series_meta.parse_id(pid)
        led = ledgers.get(series)
        if led is not None and n in led.exists and n not in led.filed:
            led.claims[n] = ("none", "no-form")


def claim_cut_scans(ledgers, waiting=None):
    """Claim each missing puzzle set aside (tools/better_scan.py) as ("none", "cut-scan"), or ("none", "by-hand") for one
    that needs work by hand, over any claim but a source discovered since. One filed, or with a scan beyond those
    judged, keeps its own claim."""
    import better_scan
    if waiting is None:
        entries = better_scan.load()
        waiting = better_scan.waiting(entries, better_scan.held_scans(entries))
    for e in waiting:
        led = ledgers.get(e.series)
        if led is None:
            continue
        key = better_scan.key_in(led.unit, e)
        if key in led.exists - led.filed and led.claims.get(key, ("",))[0] != "discovered":
            led.claims[key] = ("none", "by-hand" if e.reason == better_scan.BY_HAND else "cut-scan")


def claim_discovered(ledgers):
    """Claim each key tools/source_discovery.py confirmed a source for (found.json) that is still missing
    here as ("discovered", <hand-off>): actionable, owned by the fetcher the hand-off names. A row whose
    keys are all filed claims nothing."""
    import source_probes
    for row in source_probes.found_rows():
        led = ledgers.get(row["series"])
        if led is None:
            continue
        for key in row.get("keys") or []:
            if key in led.exists and key not in led.filed:
                led.claim(key, "discovered", row["handoff"])


def render(ledgers):
    """The ledger document of `ledgers` ({series: Ledger}): collect()'s."""
    return {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "series": {s: led.result() for s, led in sorted(ledgers.items())}}


def number_date(series, n):
    """The print date of `series`-n's file, or None (no file, or undated)."""
    for p in [*puzzle_files(ROOT, series, f"{series}-{n}"), ROOT / "clues_only" / series / f"{series}-{n}.json"]:
        if (text := puzzle_text(p)) is None:
            continue
        try:
            day = json.loads(text).get("date")
        except ValueError:
            continue
        if day:
            return datetime.date.fromisoformat(day)
    return None


def due_number(series, held, today, dated=number_date):
    """The number `series` is due to have reached by `today`: the highest held,
    carried on from its print date at the pace the held run kept (its lowest
    and highest dated numbers, `dated(series, n)`). A series still running
    counts every issue printed since our newest, not just the ones filed; one
    whose run we hold no two dates of stops at its highest held. A series
    with issuesPerWeek counts forward weekly from its newest known number."""
    nums = sorted(sequence_numbers(series, held))
    m = series_meta.meta(series)
    if "issuesPerWeek" in m:
        anchor = max([(n, datetime.date.fromisoformat(d)) for n, d in [m.get("knownIssue") or (0, "1900-01-01")]]
                     + [(n, d) for n in nums[-1:] if (d := dated(series, n))])
        return max(nums[-1], anchor[0] + max((today - anchor[1]).days, 0) * m["issuesPerWeek"] // 7)
    top = next(((n, d) for n in reversed(nums[-20:]) if (d := dated(series, n))), None)
    low = next(((n, d) for n in nums[:20] if (d := dated(series, n))), None)
    if not top or not low or top[1] <= low[1]:
        return max(nums, default=0)
    (top, last), (low, start) = top, low
    pace = (top - low) / (last - start).days
    return max(nums[-1], top + int(max((today - last).days, 0) * pace))


def number_runs(series, held, today, dated=number_date):
    """[(first, last)] numbers of `series` that exist by `today`, from
    first_number() (a day-count series' firstIssue, else 1). An ended series (series.py
    lastIssue) stops at its last issue; a running one reaches its due_number(),
    or for a day-count series today's number. A renumbered series
    (renumberedBelow) ended its old run at its highest held number there, and
    its newer run, from renumberedFrom, is the running one."""
    m = series_meta.meta(series)
    held = sequence_numbers(series, held)
    if m.get("noArchive"):
        return [(n, n) for n in sorted(held)]
    if m.get("numberIsDayCount"):
        return [(m.get("firstIssue", 1), max(series_meta.day_count_number(series, today), max(held, default=0)))]
    first = series_meta.first_number(series)
    if "lastIssue" in m:
        return [(first, m["lastIssue"])]
    below = m.get("renumberedBelow")
    if below is None:
        return [(first, due_number(series, held, today, dated))]
    old, new = {n for n in held if n >= below}, {n for n in held if n < below}
    start = m["renumberedFrom"]
    return [(first, max(old, default=first - 1)),
            (start, max(due_number(series, new, today, dated), start - 1))]


def trove_dates(root=None):
    """{article id: print date} from fetch_trove.py's search listings
    (index/<year>.jsonl, "Thursday 11 December 1980"), off the trove-dates
    manifest once complete (media_manifest.trove_hits)."""
    out = {}
    for art, date in media_manifest.trove_hits(root or TROVE):
        try:
            out[art] = datetime.datetime.strptime(date, "%A %d %B %Y").date()
        except (TypeError, ValueError):
            pass
    return out


def trove_key(art, dates):
    """An unfiled Trove article's ledger key: the id its print date files as
    (canberra-YYMMDD), since the series holds one puzzle a date and a date's
    other articles (its quick, a local cryptic, a news item) must not count as
    more; article-<id> when no listing dates it."""
    day = dates.get(art)
    if day is None:
        iso = file_trove_puzzles.article_date(TROVE / art)
        day = datetime.date.fromisoformat(iso) if iso else None
    return series_meta.puzzle_id("canberra", int(day.strftime("%y%m%d"))) if day else f"article-{art}"


def trove_articles():
    """The fetched Trove articles (a dir holding meta.json): off the
    trove-titles manifest once `media_manifest.py build trove-titles` has
    completed it (fetch_trove appends to it), else listed."""
    if media_manifest.on_media(TROVE) and media_manifest.complete(media_manifest.TROVE_TITLES):
        return sorted(a for a in media_manifest.memo(media_manifest.TROVE_TITLES, "article", "title") if a)
    return _trove_listed()


def _trove_listed():
    return [p.parent.name for p in TROVE.glob("*/meta.json")]


#: The desktop's live Trove filer ledger, published (tmp name, then rename) to
#: its mirror, from which tools/pc_ledgers.py copies it to TROVE_LIVE_HERE; to
#: the share (TROVE_LIVE) until then. The desktop files
#: Trove, so its ledger is the current one; the copy on this host's SSD is
#: only what was last copied to it (Oct 17 on 2026-12-12, before the desktop's
#: re-reads of the zones-not-fetched rows).
TROVE_LIVE = READER_LIVE / Path(downloads.TROVE_LIVE).name
TROVE_LIVE_HERE = downloads.TROVE_LIVE_HERE
#: A Trove ledger older than this (days) is flagged in the canberra notes.
TROVE_STALE_DAYS = 3


def trove_ledger_path():
    """(path, age in days) of the newest Trove filer ledger this host can
    read: media_manifest.trove_ledger(TROVE) or the desktop's published
    one (TROVE_LIVE_HERE, TROVE_LIVE while there is no such copy)."""
    now = datetime.datetime.now().timestamp()
    found = []
    live = TROVE_LIVE_HERE if TROVE_LIVE_HERE and TROVE_LIVE_HERE.exists() else TROVE_LIVE
    for path in (media_manifest.trove_ledger(TROVE), live):
        try:
            found.append((path.stat().st_mtime, path))
        except OSError:
            pass
    if not found:
        return media_manifest.trove_ledger(TROVE), None
    at, path = max(found)
    return path, (now - at) / 86400


def trove():
    led = Ledger("canberra", "Trove articles read as a cryptic")
    ledger_path, age = trove_ledger_path()
    if age is not None and age > TROVE_STALE_DAYS:
        led.notes.append(f"Trove filer ledger read is {age:.0f} days old ({ledger_path.name}): zones-arrived "
                         "counts rows read before their clue columns landed and re-read since by the desktop")
    # A reprint filed as the London Times or Guardian puzzle it is counts too.
    led.filed = ({p.stem for p in puzzle_files(ROOT, "canberra", "canberra-*")}
                 | reprinted_ids("canberra"))
    led.reprinted = set(reprinted_ids("canberra"))
    twins = twin_ids("canberra")
    read = set()
    dates = trove_dates()
    zones = file_trove_puzzles.zones_of(TROVE)
    for r in scan_queue.ledger_rows(ledger_path, "article").values():
        art = str(r.get("article"))
        read.add(art)
        if r.get("skip"):
            continue
        if r.get("id"):
            led.exists.add(r["id"])
            led.claim(r["id"], "trove", "written-not-filed")
            continue
        key = trove_key(art, dates)
        led.exists.add(key)
        file_trove_puzzles.stamp_cause(r, zones)
        if r.get("refused") or r.get("pending"):
            cause = r.get("cause") or ("refused-no-cause" if r.get("refused") else "pending-no-cause")
            if file_trove_puzzles.zones_held(art, zones) and not file_trove_puzzles.zones_complete(art, zones, TROVE):
                cause = "zones-partial"  # some columns cached: the rest are a download
            elif cause == "zones-not-fetched" and file_trove_puzzles.zones_held(art, zones):
                cause = "zones-arrived"  # all landed after the read: a re-read is due
            led.claim(key, "trove", cause)
    unread = [a for a in trove_articles() if a not in read]
    for art in unread:
        led.exists.add(trove_key(art, dates))
        led.claim(trove_key(art, dates), "trove", "not-read")
    led.reprinted |= twins & led.exists - led.filed
    led.filed |= twins & led.exists
    if unread:
        led.notes.append(f"{len(unread)} fetched articles are unread; some may prove not to be cryptics")
    return led


#: The book statuses of a leaf whose puzzle is held already, under another id or position: none is missing.
BOOK_ELSEWHERE = ("reprint", "duplicate-in-read", "split-moved")


def book_length(printed, estimate, split, rows, held):
    """How many puzzles a book prints: its measured count, which a misnumbered read never raises; with none,
    the estimate, or past it the most its reads `split`, its report's `rows` or the `held` positions prove."""
    return printed or max([estimate or 0, split, *(n for n in rows if isinstance(n, int)), *held])


def books():
    import acquire_book
    import book_queue
    led = Ledger("book", "book positions (estimated_puzzle_count, an upper bound)")
    registry = json.loads((ROOT / "tools" / "data" / "books.json").read_text())["books"]
    try:
        est = {r["identifier"]: r.get("estimated_puzzle_count")
               for r in json.loads((ROOT / "tools" / "data" / "book_candidates.json").read_text())["ranking"]}
    except (OSError, ValueError, KeyError):
        est = {}
    reads = book_queue.reads()
    filed = collections.defaultdict(set)
    led.reprinted = {f"{n // 1000}:{n % 1000}" for n in
                     (series_meta.parse_id(i)[1] for i in reprinted_ids("book"))}
    # A position whose puzzle another book holds with its grid (clues_only.fold_copies): that book counts it.
    twice = _other_books()
    for n in held_numbers("book") - twice:
        filed[n // 1000].add(n % 1000)
    unmeasured, no_id = [], []
    for b in registry:
        i, ident = b["book_index"], b["identifier"]
        if b.get("out_of_scope"):
            continue  # not a cryptic book we collect: nothing in it is missing
        quick = book_queue.quick_positions(ident)
        got = filed.get(i, set()) - quick
        led.filed |= {f"{i}:{p}" for p in got}
        report_path = acquire_book.DEFAULT_OUT / ident / "report.json"
        try:
            report = json.loads(downloads.read_text(report_path))
            report_deferred = False
        except (OSError, ValueError):
            report = {}
            # No report because the disk holding it is not mounted says nothing about the book.
            report_deferred = media_manifest.on_media(report_path) and downloads.disk_missing()
        rows = {r.get("book_number"): r for r in report.get("puzzles", [])}
        split = (reads.get(ident) or {}).get("found") or 0
        count = book_length(b.get("printed_count"), est.get(ident), split, rows, got)
        if not count:
            unmeasured.append(ident)
        due = book_queue.due(ident)
        stop = report.get("status")
        if not due:
            no_id += [f"{i}:{n}" for n, r in rows.items() if r.get("status") == "id-taken"]
        # A leaf whose own number another of the book's puzzles holds is reported past the printed count
        # (acquire_book.number_puzzles), or held there: it is a leaf of the positions with no row, the ones still
        # missing first.
        past = iter([*sorted((book_status(r) for n, r in rows.items()
                              if isinstance(n, int) and n > count and n not in got and n not in quick),
                             key=lambda cause: cause in BOOK_ELSEWHERE),
                     *("split-moved" for n in got if n > count)])
        for p in range(1, count + 1):
            if p in got or p in quick or i * series_meta.POSITIONS_PER_BOOK + p in twice:
                continue
            if book_queue.not_lendable(ident):
                cause = "not-lendable"
            elif stop and ("book", stop) in CAUSES and not book_queue.text_of(ident):
                cause = stop  # the read stopped at the text: a loan refused
            elif due:
                # A report from an older reader numbers its leaves that
                # reader's way, so its rows are not this position's.
                cause = "reread-due" if book_queue.text_of(ident) else "loan-only"
            elif p in rows:
                cause = book_status(rows[p])
            elif split and p > split:
                cause = "not-split"  # book_reads.json's count says so with no report to read
            elif report_deferred:
                cause = "media-down"
            else:
                # A report with no row for a number: its split gave no leaf that number (it found too few, or a
                # held puzzle kept a number and the leaf is reported past it).
                cause = next(past, "not-split" if "puzzles" in report else "read-no-report")
            if cause in BOOK_ELSEWHERE or b.get("reprints"):
                continue  # a book of one series' puzzles (books.json `reprints`): that series counts each of them
            led.exists.add(f"{i}:{p}")
            led.claim(f"{i}:{p}", "book", cause)
    if no_id:
        # Not a position: the position is filed, by another puzzle of the book.
        led.notes.append(f"{len(no_id)} book puzzles are unfiled because a re-read split moved another "
                         f"puzzle onto their id (report.json id-taken; tools/acquire_book.py): {', '.join(no_id[:5])}")
    if unmeasured:
        led.notes.append(f"{len(unmeasured)} of {len(registry)} books have no puzzle count until their first "
                         f"read (never sampled for book_candidates.json, no printed_count): {', '.join(unmeasured[:5])}"
                         + (" ..." if len(unmeasured) > 5 else ""))
    return led


# ------------------------------------------------------------ reading it

def ranked(ledger, actionable=True):
    """Every (series, bucket) of the ledger, largest first."""
    out = [(s, b) for s, row in ledger["series"].items() for b in row["buckets"]
           if b["actionable"] == actionable]
    return sorted(out, key=lambda sb: -sb[1]["puzzles"])


def report(ledger, top=25):
    rows = ledger["series"].values()
    out = [(f"Coverage ledger {ledger['at']}: {sum(r['filed'] for r in rows):,} filed of "
            f"{sum(r['exist'] for r in rows):,} puzzles that exist."),
           "", "Missing puzzles by bucket, those a module can still recover first:"]
    for s, b in ranked(ledger)[:top]:
        out.append(f"  {b['puzzles']:7,}  {s:<12} {b['source']:<16} {b['cause']:<20} {b['owner']}: {b['fix']}")
    out += ["", "Not recoverable by any pipeline we have:"]
    for s, b in ranked(ledger, False)[:10]:
        out.append(f"  {b['puzzles']:7,}  {s:<12} {b['source']:<16} {b['cause']:<20} {b['fix']}")
    out += ["", f"{'series':<14}{'unit':<22}{'exist':>8}{'filed':>8}{'missing':>9}"]
    for s, r in ledger["series"].items():
        out.append(f"{s:<14}{r['unit'][:21]:<22}{r['exist']:8,}{r['filed']:8,}{r['missing']:9,}")
        out += [f"    note: {n}" for n in r["notes"]]
    return "\n".join(out)


def regressions(ledger, previous):
    """What got worse since `previous`: a series filing fewer puzzles, and
    every no-cause bucket that was empty before."""
    out = []
    before = (previous or {}).get("series", {})
    for s, r in ledger["series"].items():
        p = before.get(s)
        if p is None:
            continue
        if r["filed"] < p["filed"]:
            out.append(f"{s} filed {p['filed']:,} -> {r['filed']:,} ({r['filed'] - p['filed']:+,})")
        was = {(b["source"], b["cause"]) for b in p["buckets"] if b["puzzles"]}
        for b in r["buckets"]:
            if b["unknown"] and b["puzzles"] and (b["source"], b["cause"]) not in was:
                out.append(f"new no-cause bucket: {s} {b['source']} {b['cause']} {b['puzzles']:,} "
                           f"({b['owner']}: {b['fix']})")
    return out


#: The saved nights moved() looks back over.
HISTORY_DAYS = 45


def history(ledger=None):
    """[(day, ledger)] of the saved nightly ledgers (STATE), oldest first, `ledger` standing for its own day."""
    days = {}
    for path in sorted(STATE.glob("20??-??-??.json"))[-HISTORY_DAYS:]:
        try:
            days[path.stem] = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
    if ledger:
        days[ledger["at"][:10]] = ledger
    return sorted(days.items())


def pile_counts(ledger):
    """{(series, coverage_plans key): puzzles} of the ledger's buckets in the target."""
    out = collections.Counter()
    for s, r in ledger["series"].items():
        for b in r["buckets"]:
            if not coverage_plans.outside(b["source"], b["cause"]):
                out[(s, coverage_plans.plan_key(b["source"], b["cause"]))] += b["puzzles"]
    return +out


def moved(nights):
    """{(series, key): the day its count last fell} for the piles of the last of `nights` (history()), the first
    night a pile was seen where it never fell."""
    return coverage_plans.last_fell([(day, pile_counts(ledger)) for day, ledger in nights])


def piles_by_key(ledgers, items=None, aliases=None):
    """{series: {coverage_plans key: [print date or number]}} of the target's missing puzzles, each once: which pile
    each is in, for tools/pile_track.py. `aliases`, a dict, gets the other names of those puzzles, {series: {key:
    [print date]}}: a numbered series' page dates, kept apart so that a puzzle is never counted again under its date.
    `items`, a list, also gets one row a puzzle from the same walk: [series, number or print date, pile,
    "source/cause", the print dates of its pages, the estimated print date or None]."""
    out = {}
    for s, led in ledgers.items():
        piles = collections.defaultdict(list)
        for key in led.exists - led.filed:
            bucket = led.claims.get(key, ("none", "no-source"))
            if coverage_plans.outside(*bucket):
                continue
            pile, dates = coverage_plans.plan_key(*bucket), sorted(led.dates.get(key, ()))
            piles[pile].append(key)
            if aliases is not None and dates:
                aliases.setdefault(s, {}).setdefault(pile, []).extend(dates)
            if items is not None:
                day = led.estimate(key) if led.estimate and isinstance(key, int) else None
                items.append([s, key, pile, "/".join(bucket), dates,
                              datetime.date.fromordinal(day).isoformat() if day else None])
        if piles:
            out[s] = {pile: sorted(keys, key=str) for pile, keys in piles.items()}
    return out


def write_piles(ledgers):
    """Save piles_by_key() for the pile tracker (piles.json) and its row a puzzle (missing.json)."""
    at, items = datetime.datetime.now().astimezone().isoformat(timespec="seconds"), []
    aliases = {}
    keys = piles_by_key(ledgers, items, aliases)
    for name, held in (("piles", {"keys": keys, "dates": aliases}), ("missing", {"items": items})):
        tmp = STATE / f"{name}.tmp"
        tmp.write_text(json.dumps({"at": at, **held}, separators=(",", ":")))
        tmp.replace(STATE / f"{name}.json")


def unplanned(ledger):
    """The nonzero buckets of the ledger /progress/ has no plan for (tools/coverage_plans.py), said in full."""
    return [f"{s}: {b['puzzles']:,} puzzles in {b['source']} {b['cause']} have no plan in tools/coverage_plans.py"
            for s, r in ledger["series"].items() for b in r["buckets"]
            if b["puzzles"] and coverage_plans.plan_key(b["source"], b["cause"]) not in coverage_plans.PLANS]


def note(ledger, previous):
    """The note for the room, or None when there is nothing to act on. It
    carries the work itself: the top buckets and any regression."""
    top = ranked(ledger)[:TOP]
    regs = regressions(ledger, previous) + unplanned(ledger)
    if not top and not regs:
        return None
    before = (previous or {}).get("series", {})
    lines = ["Coverage ledger (tools/coverage.py): puzzles lost, largest recoverable buckets first."]
    for s, b in top:
        p = next((x["puzzles"] for x in before.get(s, {}).get("buckets", [])
                  if (x["source"], x["cause"]) == (b["source"], b["cause"])), None)
        delta = "" if p is None or p == b["puzzles"] else f" ({b['puzzles'] - p:+,} since last run)"
        lines.append(f"- {b['puzzles']:,} {s} puzzles, {b['source']} {b['cause']}{delta}: "
                     f"{b['owner']}, {b['fix']}. e.g. {', '.join(b['sample'])}")
    if regs:
        lines.append("Regressions since the last run:")
        lines += [f"- {r}" for r in regs]
    return "\n".join(lines)


def daily(dry):
    ledgers = collect()
    ledger = render(ledgers)
    try:
        previous = json.loads((STATE / "latest.json").read_text())
    except (OSError, ValueError):
        previous = None
    print(report(ledger))
    text = note(ledger, previous)
    lap("report and note")
    if not dry:
        STATE.mkdir(parents=True, exist_ok=True)
        (STATE / f"{ledger['at'][:10]}.json").write_text(json.dumps(ledger, indent=1))
        if (STATE / "latest.json").exists():
            os.replace(STATE / "latest.json", STATE / "previous.json")
        (STATE / "latest.json").write_text(json.dumps(ledger, indent=1))
        (STATE / "no_source.json").write_text(json.dumps(no_source(ledgers), indent=1))
        write_piles(ledgers)
        lap("saving the ledger and piles")
    if text is None:
        print("\nno recoverable bucket and no regression: no note")
        return ledger, None
    print("\n" + ("[dry run] would queue for #" + ROOM + ":\n" if dry else "") + text)
    if not dry:
        rc = wake_room.wake(text, ROOM)
        if rc:
            print(f"wake.sh exited {rc}", file=sys.stderr)
            sys.exit(rc)
    return ledger, text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", choices=["daily", "piles"],
                    help="daily: save, diff and queue the note; piles: only save which pile each puzzle is in")
    ap.add_argument("--dry-run", action="store_true", help="daily: neither save nor queue")
    ap.add_argument("--json", type=Path, help="write the ledger here")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--commit", help="read the filed puzzles off this commit, for a tree with no puzzle files")
    args = ap.parse_args(argv)
    if args.commit:
        ask_commit(args.commit)
    if args.cmd == "daily":
        ledger, _ = daily(args.dry_run)
    elif args.cmd == "piles":
        write_piles(collect())
        return
    else:
        ledger = build()
        print(report(ledger, args.top))
    if args.json:
        args.json.write_text(json.dumps(ledger, indent=1))


if __name__ == "__main__":
    main()
