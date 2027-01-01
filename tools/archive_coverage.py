#!/usr/bin/env python3
"""How far each newspaper series' archive years are from a full year, and why.

    python3 tools/archive_coverage.py                 # every scanned series, ranked
    python3 tools/archive_coverage.py --series times  # one series
    python3 tools/archive_coverage.py --json out.json # the same, machine-readable
    python3 tools/archive_coverage.py --save          # also keep it for tomorrow's deltas

The goal (docs/ARCHIVE_COVERAGE.md): every archive year holds about as many
puzzles as a modern year, about 300 for a Mon-Sat daily. For each series and
year this counts:

  printed   editions the paper printed (PRINTED below: weekdays, gaps)
  scanned   printed editions archive.org holds a scan of (the cached item
            listings of tools/fetch_archive_org_editions.py)
  filed     printed dates with a puzzle file in puzzles/<series>/

and gives every printed, unfiled edition one reason, read off the filer's
ledgers (downloads.ARCHIVE_ORG/filed.jsonl, downloads.GALE_LEDGER): no scan, scan not
fetched, not yet read, no grid, no reading parses, blank clues held back, ...
The classes are ranked: recoverable ones (a fetch, a reader fix, a re-read)
first, by size.

--save writes ~/.cache/archive_coverage/latest.json (the previous one becomes
previous.json), from which the per-year deltas are printed.
"""
import argparse
import collections
import datetime
import functools
import json
import os
import re
import subprocess
from pathlib import Path

import canberra_london_numbers
import downloads
import fetch_archive_org_editions as fetcher
import media_manifest
import mtime_cache
import puzzle_paths
import series as series_meta

ROOT = Path(__file__).resolve().parent.parent


CACHE = downloads.ARCHIVE_ORG
#: The archive.org editions' ledger and the Gale Times pages' (one row an
#: edition, keyed "<item>/<edition>", no edition in both).
LEDGERS = [downloads.ledger("filed.jsonl", CACHE), downloads.GALE_LEDGER]
STATE = Path(os.path.expanduser("~/.cache/archive_coverage"))

#: Which days each series printed: the weekdays (0 = Monday), the first day
#: of its crossword, and the spans it did not appear at all. Christmas Day
#: is never printed. A series is counted only once it has a row here.
PRINTED = {
    "times": {"weekdays": range(6), "first": "1930-02-01",
              # The Times was shut by the lock-out of 1 Dec 1978 to 12 Nov 1979.
              "gaps": [("1978-12-01", "1979-11-12")]},
    "cryptic": {"weekdays": range(6), "first": "1929-01-05", "gaps": []},
    # The FT's numbers keep step with its print days from the first scan on
    # (No 1,629 on 1971-07-27 to No 18,503 on 2026-10-12, within 400), so No 1
    # is 1,628 print days before No 1,629: about 1966-05-10, not 1930.
    "ftcryptic": {"weekdays": range(6), "first": "1966-05-10", "gaps": []},
    "telegraph": {"weekdays": range(6), "first": "1925-07-30", "gaps": []},
}

#: Every unfiled-edition class: (key, what it means, the fix, recoverable,
#: the module that owns the fix). tools/coverage.py buckets by these.
#: Recoverable means this pipeline (fetch, OCR, a re-read) can still get it.
CLASSES = [
    ("not-fetched", "archive.org has the scan; tools/fetch_archive_org_editions.py has not fetched it",
     "the standing full pass fetches it beside its reads (tools/ocr_full_pass.sh); a backlog that does not shrink there is a fetcher fault", True, "tools/fetch_archive_org_editions.py"),
    ("fetch-failed", "the scan's fetch failed (failures.tsv) and has not been retried",
     "fetch_archive_org_editions.py --group <paper>", True, "tools/fetch_archive_org_editions.py"),
    ("not-read", "fetched, never read by the filer", "the standing full pass (tools/ocr_full_pass.sh)", True, "tools/ocr_full_pass.sh"),
    ("blank-clues", "read; a clue is blank (readings disagree), held back", "the full pass re-reads it with the desktop VLM (due once the VLM answers; a row read without it is due by itself)", True, "tools/file_archive_org_puzzles.py"),
    ("no-grid", "read; no grid found or rebuilt", "the scan's grid now stands when no grid fits the clues (left: the grid reader's unread crops)", True, "tools/file_archive_org_puzzles.py"),
    ("clues-dont-fit", "read; the rebuilt grid disagrees with the clues", "clue reader fix, then bump REREAD_BEFORE", True, "tools/file_archive_org_puzzles.py"),
    ("no-reading-parses", "read; no reading of the clue columns parses",
     ("clue reader fix, then bump REREAD_BEFORE; the 1983-86 FT's clue column under the title, left of the grid, "
      "is read before the two under it (lead_column)"), True, "tools/file_archive_org_puzzles.py"),
    ("not-a-grid", "read; the ink under the title is not a grid", "grid finder fix, then bump REREAD_BEFORE", True, "tools/file_archive_org_puzzles.py"),
    ("crashed", "read; the reader raised on this title", "the traceback in the ledger's refused", True, "tools/file_archive_org_puzzles.py"),
    ("quick-set", "read; the clue list is the Quickie set of a Two-in-One page, not the cryptic",
     "none: the page's cryptic is not on it", False, "tools/file_archive_org_puzzles.py"),
    ("prize-heading", "read; the title heads the Independent on Sunday's Prize Crossword, not the Beelzebub the Gale pages file",
     "none: the Prize files as indysunday from the blog and the publisher's feed", False, "tools/file_archive_org_puzzles.py"),
    ("refused-no-cause", "read before refusals filed a cause; the next read stamps one",
     "the standing full pass re-reads it (bump REREAD_BEFORE in tools/ocr_full_pass.sh)", True, "tools/ocr_full_pass.sh"),
    ("write-refused", "read; the write path refused the puzzle", "see the ledger's refusedWrite", True, "tools/file_archive_org_puzzles.py"),
    ("clue-checks", "read with every clue laid; the filer's clue checks hold it (a cut or a suspect word)",
     "check the held words against the page, then type or re-read it", True, "tools/file_archive_org_puzzles.py"),
    ("read-not-filed", "read and written by the filer, but its file is not on master",
     "land it through the filing checks (tools/push_checked.sh), or see why they refused it", True, "tools/file_archive_org_puzzles.py"),
    ("no-crossword-found", "scanned; no crossword title found on any page we hold",
     ("mostly a title the scan misread, not a wrong page: the 1980s FT's two-line and beside-the-grid titles "
      "are read (scan_key), and the fetcher takes the FT unit trust page (DETECTOR_VERSION 6); left: scans "
      "that lack the crossword page, grids no title read finds; a crosswordless issue (FT 1984-03-01) is the floor"),
     True, "tools/fetch_archive_org_editions.py"),
    ("filed-other-date", "its puzzle number is filed, under another date", "date the file right", True, "tools/file_archive_org_puzzles.py"),
    ("number-date-mismatch", "the item's date and the puzzle number disagree", "none: archive.org's date is wrong", False, "tools/file_archive_org_puzzles.py"),
    ("no-listing", "the year's archive.org item listing is not cached",
     "fetch_archive_org_editions.py --group <paper> --list (one metadata call an item)", True, "tools/fetch_archive_org_editions.py"),
    ("canberra-reprint", "archive.org holds no scan; a Canberra Times article on Trove reprints it (canberra_london_numbers.reprint_dates)",
     "fetch_trove.py zones $(canberra_london_numbers.py --ids scanless), then file_trove_puzzles.py", True, "tools/fetch_trove.py"),
    ("no-scan", "archive.org holds no scan of this edition", "another source (Trove, a book, a blog)", False, "tools/first_issue.py"),
]
CLASS = {c[0]: c for c in CLASSES}

#: fetch_archive_org_editions.py groups holding a paper's issues one item
#: each (the 1930 Times, file_archive_org_puzzles.TIMES_1930): an issue's
#: edition is "<item>/<item>".
ONE_ISSUE_GROUPS = {"times": ["pub_times"]}


def printed_dates(series, until):
    spec = PRINTED[series]
    gaps = [(datetime.date.fromisoformat(a), datetime.date.fromisoformat(b)) for a, b in spec["gaps"]]
    d = datetime.date.fromisoformat(spec["first"])
    while d <= until:
        if d.weekday() in spec["weekdays"] and (d.month, d.day) != (12, 25) and not any(a <= d <= b for a, b in gaps):
            yield d.isoformat()
        d += datetime.timedelta(days=1)


def _date_and_number(path):
    try:
        p = json.loads(path.read_text())
    except ValueError:
        return None, None
    return p.get("date"), p.get("number")


#: The commit corpus() asks instead of the files (committed_corpus), for a process whose tree holds nothing else.
COMMIT = None


@functools.cache
def corpus(series):
    """{date: puzzle number} and {number: date} of the series' filed puzzles.
    Each file's (date, number) is kept by its git blob (mtime_cache), so a run
    in any checkout re-reads only the files that changed since the last in any.
    Specials (series.is_special) are outside the sequence and left out."""
    if COMMIT:
        return committed_corpus(series, COMMIT)
    return _by_date_and_number(series, mtime_cache.scan(f"corpus-{series}", puzzle_paths.puzzle_files(series),
                                                        _date_and_number))


def committed_corpus(series, commit="HEAD"):
    """corpus() as `commit` has it, off git's own trees: no puzzle file is listed, stat'd or needed. For a job
    in a tree of its own (gale_inbox's tick, gale_fetch's plan: listing and stat'ing the files took minutes)."""
    return _by_date_and_number(series, mtime_cache.scan_commit(
        f"corpus-{series}", f"puzzles/{series}", re.compile(rf"[^/]+/{re.escape(series)}-[0-9][^/]*\.json"), _date_and_number, commit))


def filed_ids(series):
    """The ids filed under `series`, off the file names: COMMIT's where corpus() asks it."""
    if not COMMIT:
        return {p.stem for p in puzzle_paths.puzzle_files(series)}
    names = subprocess.run(["git", "--no-optional-locks", "ls-tree", "-r", "--name-only", COMMIT, "--", f"puzzles/{series}/"],
                           cwd=Path(__file__).resolve().parent.parent, capture_output=True, text=True, check=True).stdout
    return {Path(n).stem for n in names.splitlines() if re.search(rf"/{re.escape(series)}-[0-9][^/]*\.json$", n)}


def _by_date_and_number(series, found):
    by_date, by_number = {}, {}
    for date, number in found.values():
        if date and not series_meta.is_special(series, number):
            by_date.setdefault(date, number)
            by_number[number] = date
    return by_date, by_number


def _item_off_media(item):
    """scans' row for `item` from its metadata file, for a CACHE off the media disk (a test's), or None."""
    path = CACHE / "items" / f"{item}.json"
    if not path.exists():
        return None
    return fetcher.item_row(item, json.loads(path.read_text()))


@functools.cache
def _true_dates():
    """{"<item>/<slug>": ISO date} of the editions archive.org names by a date their own page contradicts
    (tools/data/edition_dates.json)."""
    path = Path(__file__).resolve().parent / "data" / "edition_dates.json"
    return {ed: row["date"] for ed, row in json.loads(path.read_text(encoding="utf-8")).items()}


def true_dated(editions):
    """`editions` ({date: "<item>/<slug>"}) with each misnamed one moved to the date its page prints: the date in
    its name then has no scan, and a date with a scan of its own keeps that."""
    true = _true_dates()
    out = {date: ed for date, ed in editions.items() if true.get(ed, date) == date}
    for ed in editions.values():
        if ed in true:
            out.setdefault(true[ed], ed)
    return out


def scans(paper):
    """({date: "<item>/<slug>"} of every edition archive.org lists for
    `paper`, {year: listing cached}) from the cached item metadata: off the
    SSD manifest the fetcher appends to (fetcher.IA_ITEMS) when CACHE is on
    the media disk, so the every-minute gale_inbox tick stats and reads none
    of its item files there."""
    out, listed = {}, {}
    held = media_manifest.latest(fetcher.IA_ITEMS, "key") if media_manifest.on_media(CACHE) else None
    group = {"times": "times", "ft": "ft", "guardian": "guardian", "telegraph": "telegraph"}[paper.key]
    try:
        items = [i["identifier"] for i in json.loads((CACHE / "items" / f"_group_{group}.json").read_text())]
    except (OSError, ValueError):
        items = []
    for item in items:
        m = paper.item.match(item)
        if not m:
            continue
        row = held.get(item) if held is not None else _item_off_media(item)
        listed[int(m.group(1))] = row is not None
        for date, slug in (row or {}).get("editions", {}).items():
            out.setdefault(date, f"{item}/{slug}")
    for group in ONE_ISSUE_GROUPS.get(paper.key, ()):
        try:
            issues = json.loads((CACHE / "items" / f"_group_{group}.json").read_text())
        except (OSError, ValueError):
            continue
        for i in issues:
            if any(p.item.match(i["identifier"]) for p in paper.also) and i.get("date"):
                out.setdefault(i["date"][:10], f"{i['identifier']}/{i['identifier']}")
    return true_dated(out), listed


def failed_fetches():
    """The "<item>/<slug>" of every edition failures.tsv logs, less those done.tsv has."""
    def rows(name):
        try:
            return [ln.split("\t") for ln in (CACHE / name).read_text(encoding="utf-8").splitlines()]
        except OSError:
            return []
    done = {f"{r[0]}/{fetcher.slug_of(r[0], r[1])}" for r in rows("done.tsv") if len(r) >= 2}
    return {f"{r[1]}/{fetcher.slug_of(r[1], r[2])}" for r in rows("failures.tsv") if len(r) >= 3} - done


def ledger():
    """{edition: row} of both ledgers, the last row of each standing."""
    import scan_queue
    rows = {}
    for path in LEDGERS:
        rows.update(scan_queue.ledger_rows(path, "edition"))
    return rows


def verdict_class(row, by_number):
    """The class of an unfiled edition the filer has read: `row` is its
    ledger row. Read off the verdict's fields, never its prose: a refusal
    files its `cause` (file_archive_org_puzzles.REFUSALS), and one read
    before that field existed is "refused-no-cause" until it is read again.
    A row the filer has scanned but not read (no "inputs", its due_reason's
    "never read") is "not-read" while its scan holds a title; reading reads
    only the scan's titles, so one whose scan holds none is
    "no-crossword-found", read or not. A reading the filer kept off the
    corpus files `unfiled`; with no clue blank, its clue checks hold it."""
    vs = row.get("verdicts") or []
    if not vs:
        return "not-read" if "inputs" not in row and (row.get("scan") or {}).get("puzzles") \
            else "no-crossword-found"
    v = next((v for v in vs if v.get("id")), vs[0])
    if v.get("number") in by_number:
        return "filed-other-date"
    if v.get("refused"):
        return v.get("cause") or "refused-no-cause"
    if v.get("pending"):
        return "clues-dont-fit" if "grid" in v else "no-grid"
    if v.get("refusedWrite") or v.get("writeFailed"):
        return "write-refused"
    if v.get("blank") or v.get("unfiled"):  # `unfiled`: how many clues the reading left blank
        return "blank-clues"
    return "clue-checks" if "unfiled" in v else "read-not-filed"


def unfiled(paper, today, scanned=True, scans_as=None):
    """(date, class, edition) of each printed date of `paper` through
    `today`, in date order: class None for a filed date, else its CLASSES
    key; edition the archive.org "<item>/<slug>" or None. `scanned` False
    leaves out the unfiled dates archive.org holds a scan of: classing
    those reads the ledgers and stats each edition's dir; with `scans_as`,
    they are given that class instead, unread."""
    series = paper.series
    by_date, by_number = corpus(series)
    listing, listed = scans(paper)
    rows, failed = (ledger(), failed_fetches()) if scanned else ({}, set())
    fetched = fetched_editions() if scanned else frozenset()
    reprinted = canberra_london_numbers.reprint_dates(series)
    for date in printed_dates(series, today):
        y = int(date[:4])
        ed = listing.get(date)
        if date in by_date:
            cls = None
        elif not ed:
            cls = ("canberra-reprint" if date in reprinted else "no-scan") if listed.get(y, True) else "no-listing"
        elif not scanned:
            if scans_as is None:
                continue
            cls = scans_as
        elif ed in rows:
            cls = verdict_class(rows[ed], by_number)
        elif ed in failed:
            cls = "fetch-failed"
        elif ed in fetched:
            cls = "not-read"
        else:
            cls = "not-fetched"
        yield date, cls, ed


class _Listed:
    """fetched_editions of a folder off the media disk (a test's): `in`
    stats the edition's pages.json, which is fine there."""
    def __contains__(self, ed):
        return (CACHE / ed / "pages.json").exists()


def fetched_editions():
    """The "<item>/<edition>" dirs under CACHE holding pages.json: off the
    archiveorg-editions and gale-editions manifests (their fetchers append)
    when CACHE is on the media disk, so the daily coverage run stats none."""
    if not media_manifest.on_media(CACHE):
        return _Listed()
    return (set(media_manifest.latest(media_manifest.ARCHIVE_EDITIONS, "edition"))
            | set(media_manifest.latest(media_manifest.GALE_EDITIONS, "edition")))


def cover(paper, today):
    series = paper.series
    years = collections.defaultdict(lambda: collections.Counter())
    classes = collections.defaultdict(lambda: {"editions": 0, "years": collections.Counter(),
                                               "sample": []})
    for date, cls, ed in unfiled(paper, today):
        y = int(date[:4])
        ys = years[y]
        ys["printed"] += 1
        if ed:
            ys["scanned"] += 1
        if cls is None:
            ys["filed"] += 1
            continue
        c = classes[cls]
        c["editions"] += 1
        c["years"][y] += 1
        if ed and len(c["sample"]) < 3:
            c["sample"].append(ed)
    # Only the years a scan or a filed puzzle reaches: the rest is a source we lack.
    shown = {y: dict(c) for y, c in sorted(years.items()) if c["scanned"] or c["filed"]}
    modern = sorted(c["filed"] for y, c in years.items() if y >= today.year - 8 and y < today.year)
    ranked = sorted(classes.items(), key=lambda kv: (not CLASS[kv[0]][3], -kv[1]["editions"]))
    return {
        "series": series, "paper": paper.key,
        "modernYear": modern[len(modern) // 2] if modern else None,
        "years": shown,
        "classes": [{"class": k, "means": CLASS[k][1], "fix": CLASS[k][2], "recoverable": CLASS[k][3],
                     "editions": v["editions"],
                     "years": dict(sorted(v["years"].items())), "sample": v["sample"]}
                    for k, v in ranked],
    }


def report(cov, previous=None, top=8):
    """The ranked text table of one series' coverage; `previous` is the
    same series out of the last --save, for the per-year deltas."""
    out = [(f"== {cov['series']} (archive.org paper {cov['paper']}); a modern year files "
            f"{cov['modernYear']} =="), "Unfiled editions by class, recoverable first:"]
    for c in cov["classes"][:top]:
        span = list(c["years"])
        out.append(f"  {c['editions']:6,} {c['class']:<22}  "
                   f"{'' if c['recoverable'] else '(not recoverable here) '}{span[0]}-{span[-1]}  fix: {c['fix']}")
    prev = (previous or {}).get("years", {})
    out.append("year  printed scanned  filed  gap   (delta filed since last save)")
    for y, c in cov["years"].items():
        p = prev.get(str(y), prev.get(y, {})).get("filed")
        delta = "" if p is None or p == c.get("filed", 0) else f"  {c.get('filed', 0) - p:+d}"
        out.append(f"{y}  {c.get('printed', 0):7} {c.get('scanned', 0):7} {c.get('filed', 0):6} "
                   f"{c.get('printed', 0) - c.get('filed', 0):4}{delta}")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--series", action="append", help="times, cryptic, ftcryptic, telegraph (default: all)")
    ap.add_argument("--json", type=Path, help="write the coverage here as JSON")
    ap.add_argument("--save", action="store_true", help="keep it as latest.json for the next run's deltas")
    ap.add_argument("--top", type=int, default=8, help="classes listed per series")
    args = ap.parse_args(argv)
    import file_archive_org_puzzles as filer  # slow (the OCR stack), so only once asked
    today = datetime.datetime.now().astimezone().date()
    papers = [p for p in filer.PAPERS.values() if p.series in PRINTED and (not args.series or p.series in args.series)]
    try:
        previous = json.loads((STATE / "latest.json").read_text())
    except (OSError, ValueError):
        previous = {}
    result = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
              "series": {p.series: cover(p, today) for p in papers}}
    for s, cov in result["series"].items():
        print(report(cov, previous.get("series", {}).get(s), args.top))
        print()
    if args.json:
        args.json.write_text(json.dumps(result, indent=1))
    if args.save:
        STATE.mkdir(parents=True, exist_ok=True)
        if (STATE / "latest.json").exists():
            os.replace(STATE / "latest.json", STATE / "previous.json")
        (STATE / "latest.json").write_text(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    main()
