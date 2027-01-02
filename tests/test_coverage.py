#!/usr/bin/env python3
# Does every coverage-ledger bucket name a module that exists; does every
# refusal the archive.org filer can stamp have a bucket; does a missing
# puzzle land in exactly one bucket, a recoverable claim beating one that is
# not; and does the daily run queue a note only when it carries work (a
# recoverable bucket or a regression), with -q, and never otherwise?
#
#     python3 tests/test_coverage.py
import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path

tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, ignore_errors=True)
os.environ["COVERAGE_STATE"] = str(tmp / "state")
os.environ["WAKE_SH"] = str(tmp / "wake.sh")


def fail(msg):
    print(f"FAIL {msg}")
    sys.exit(1)


def tools_py(code, **env):
    """`code` in a fresh interpreter run from tools/, as the shell's python3 -c did."""
    r = subprocess.run([sys.executable, "-c", code], cwd=REPO / "tools", check=True, text=True,
                       stdout=subprocess.PIPE, env={**os.environ, **env})
    return r.stdout.rstrip("\n")


import archive_coverage as ac
import coverage as cov
ROOT_REAL = cov.ROOT
import file_archive_org_puzzles as filer


# Every bucket names an owner that exists, a fix, and its flags.
for (source, cause), c in cov.CAUSES.items():
    assert Path(c.owner).exists(), (source, cause, c.owner)
    assert c.fix.strip() and isinstance(c.actionable, bool) and isinstance(c.unknown, bool), (source, cause)
# Every scan class is a bucket, and every refusal the filer stamps is a class.
causes = {k for _, k in cov.CAUSES}
assert {k for k, *_ in ac.CLASSES} - {"no-scan"} <= causes
assert set(filer.REFUSALS) <= set(ac.CLASS), set(filer.REFUSALS) - set(ac.CLASS)
v = filer.refuse({"number": 1}, "not-a-grid", "1x2")
assert ac.verdict_class({"verdicts": [v]}, {}) == "not-a-grid"
# A scan named by the wrong date counts under the date its own page prints, unless that date has its own scan.
wrong = "TheGuardian1998UKEnglish/1998-12-26_762"
assert ac.true_dated({"1998-12-26": wrong, "1998-12-24": "x/y"}) == {"1998-11-26": wrong, "1998-12-24": "x/y"}
assert ac.true_dated({"1998-12-26": wrong, "1998-11-26": "x/z"}) == {"1998-11-26": "x/z"}
try:
    filer.refuse({}, "made-up", "x")
    raise AssertionError("refuse took a cause REFUSALS lacks")
except ValueError:
    pass
# Every reason a blog filer or the FT PDF fetch records is a bucket.
import file_blog_puzzles, ft_pdf_puzzles
for blog in ("timesforthetimes", "bigdave44"):
    assert {(blog, k) for k in [*file_blog_puzzles.CAUSES, "filed", "answers-only"]} <= set(cov.CAUSES), blog
assert {("ft-pdf", k) for k in ft_pdf_puzzles.FETCH_CAUSES} <= set(cov.CAUSES)
assert {("ft-pdf", k) for k in ft_pdf_puzzles.REFUSAL_CAUSES} <= set(cov.CAUSES)
assert not cov.CAUSES[("ft-pdf", "undated")].unknown
# Every Trove cause is a bucket; a pending or refused row lands in its
# cause's; one read before causes lands in a no-cause bucket and is made due,
# except a read that reached the vote with no clue columns cached; a row
# without a cause is unwritable.
import file_trove_puzzles as trove
assert {("trove", k) for k, *_ in trove.CAUSES} <= set(cov.CAUSES)
(tmp / "trove" / "1").mkdir(parents=True)
(tmp / "trove" / "1" / "meta.json").write_text("{}")
(tmp / "trove-clues" / "5").mkdir(parents=True)
(tmp / "trove-clues" / "5" / "zone0.png").write_bytes(b"")
(tmp / "trove-clues" / "7").mkdir(parents=True)
(tmp / "trove-clues" / "7" / "zone0.png").write_bytes(b"")
# Article 8 lists two clue zones and one grid; only one zone is cached: partial.
(tmp / "trove" / "8").mkdir(parents=True)
(tmp / "trove" / "8" / "meta.json").write_text(json.dumps({
    "zones": [{"x": 0}, {"x": 1}, {"x": 2}], "grid": {"x": 1}}))
(tmp / "trove-clues" / "8").mkdir(parents=True)
(tmp / "trove-clues" / "8" / "zone0.png").write_bytes(b"")
rows = [trove.ledger_row("1", "h", trove.wait({"grid": "image"}, "clues-unread", "clues unread: 5-across")),
        trove.ledger_row("2", "h", trove.refuse({}, "clues-dont-parse", "across clues do not parse")),
        {"article": "3", "inputs": "h", "grid": "image", "pending": "no reading of the page's clues"},
        {"article": "4", "inputs": "h", "pending": "no grid: x"},
        {"article": "5", "inputs": "h", "grid": "image", "pending": "no reading of the page's clues"},
        {"article": "6", "inputs": "h", "refused": "no print date in the OCR's first line"},
        {"article": "7", "inputs": "h", "grid": "image", "pending": "no reading of the page's clues",
         "cause": "zones-not-fetched"},
        {"article": "8", "inputs": "h", "grid": "image", "pending": "no reading of the page's clues",
         "cause": "zones-not-fetched"}]
(tmp / "trove" / "filed.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
cov.TROVE = tmp / "trove"
got = {b["cause"]: b["sample"] for b in cov.trove().result()["buckets"]}
assert got == {"clues-unread": ["article-1"], "clues-dont-parse": ["article-2"], "zones-not-fetched": ["article-3"],
               "pending-no-cause": ["article-4", "article-5"], "refused-no-cause": ["article-6"],
               "zones-arrived": ["article-7"], "zones-partial": ["article-8"]}, got
assert trove.zones_complete("7", tmp / "trove-clues", tmp / "trove")
assert not trove.zones_complete("8", tmp / "trove-clues", tmp / "trove")
(tmp / "trove-clues" / "8" / "zone2.png").write_bytes(b"")
assert trove.zones_complete("8", tmp / "trove-clues", tmp / "trove")
due = [r["article"] for r in rows if trove.stamp_cause(r, tmp / "trove-clues")]
assert due == ["4", "5", "6"] and all(r["inputs"] == "" for r in rows[3:6]), rows
for bad in ({"pending": "no grid: x"}, {"refused": "crashed"}, {"pending": "x", "cause": "crashed"},
            {"pending": "x", "cause": "made-up"}):
    try:
        trove.ledger_row("7", "h", bad)
        raise AssertionError(f"ledger_row wrote {bad}")
    except ValueError:
        pass
for stamp, cause in ((trove.wait, "crashed"), (trove.refuse, "no-grid"), (trove.wait, "made-up")):
    try:
        stamp({}, cause, "x")
        raise AssertionError(f"{stamp.__name__} took {cause}")
    except ValueError:
        pass

# Every book status the ledger names is a book bucket.
for s, _, _ in cov.BOOK_PUZZLE_STATUSES:
    assert ("book", s) in cov.CAUSES, s
assert cov.book_status({"status": "shortlist-of-3"}) == "shortlist"
assert cov.book_status({"status": "exact-unique", "filing": "filed unsolved"}) == "unique-not-filed"
assert cov.book_status({"status": "exact-unique", "filing": "refused"}) == "unique-refused"
assert cov.book_status({"status": "no-solution", "filing": "refused clues-only"}) == "clues-only-refused"
assert cov.book_status({"status": "something new"}) == "unknown-status"

# Every unfiled book position gets a named cause from the book's state:
# a due book's old report is ignored (an older reader numbered its leaves),
# and a book read by the reader in force is read off its report.
import acquire_book, book_queue
broot = tmp / "books"
(broot / "tools" / "data").mkdir(parents=True)
(broot / "puzzles" / "book" / "2000").mkdir(parents=True)
(broot / "clues_only" / "book").mkdir(parents=True)
# book-2002, whose clue list is still held, is another book's puzzle, which that book counts; book-1006 -> book-1001 only corrected a position.
(broot / "tools" / "data" / "renamed_ids.json").write_text(json.dumps({"book-2002": "book-3001", "book-1006": "book-1001"}))
(broot / "tools" / "data" / "books.json").write_text(json.dumps({"books": [
    {"book_index": 1, "identifier": "fresh"}, {"book_index": 2, "identifier": "old-text"},
    {"book_index": 3, "identifier": "lost"}, {"book_index": 4, "identifier": "never"},
    {"book_index": 5, "identifier": "unlendable"}]}))
(broot / "tools" / "data" / "book_candidates.json").write_text(json.dumps({"ranking": [
    {"identifier": i, "estimated_puzzle_count": 6} for i in ("fresh", "old-text", "lost", "unlendable")]}))
(broot / "puzzles" / "book" / "2000" / "book-1001.json").write_text("{}")
(broot / "clues_only" / "book" / "book-1002.json").write_text("{}")
(broot / "clues_only" / "book" / "book-2002.json").write_text("{}")
(broot / "puzzles" / "book" / "2000" / "book-3001.json").write_text("{}")
reads = broot / "reads.json"
reads.write_text(json.dumps({"fresh": {"on": "9999-01-01", "found": 5},
                             "unlendable": {"on": "2000-01-01", "not_lendable": "is_lendable=false"}}))
out = tmp / "reports"
for ident, rows in (("fresh", [{"book_number": 3, "status": "no-solution", "filing": "refused clues-only"},
                               {"book_number": 4, "status": "budget-exhausted"}]),
                    ("old-text", [{"book_number": 1, "status": "exact-unique", "filing": "filed unsolved"}])):
    (out / ident).mkdir(parents=True)
    (out / ident / "report.json").write_text(json.dumps({"puzzles": rows}))
texts = tmp / "texts"
texts.mkdir()
(texts / "old-text.txt").write_text("text")
import media_manifest  # the queue reads which texts are held off the SSD manifest
media_manifest.DIR = tmp / "manifest"
media_manifest.write(media_manifest.BOOK_TEXTS, [{"identifier": "old-text", "chars": 4, "at": 0}])
cov.ROOT, acquire_book.DEFAULT_OUT, book_queue.READS, book_queue.TEXT_DIR = broot, out, reads, texts
got = {(b["cause"], b["puzzles"]) for b in cov.books().result()["buckets"]}
assert got == {("clues-only-refused", 1), ("budget-exhausted", 1), ("not-split", 2),
               ("reread-due", 5), ("loan-only", 5), ("not-lendable", 6)}, got
# A leaf numbered past the printed count is one of the positions with no row, a missing puzzle before a copy.
report = out / "fresh" / "report.json"
kept_report = report.read_text()
listed = json.loads((broot / "tools" / "data" / "books.json").read_text())
listed["books"][0]["printed_count"] = 6
(broot / "tools" / "data" / "books.json").write_text(json.dumps(listed))
reads.write_text(reads.read_text().replace('"found": 5', '"found": 6'))
report.write_text(json.dumps({"puzzles": [*json.loads(kept_report)["puzzles"],
                                          {"book_number": 7, "status": "reprint"}, {"book_number": 8, "status": "cut-short"}]}))
got = {b["cause"]: b["puzzles"] for b in cov.books().result()["buckets"]}
assert got.get("cut-short") == 1 and "read-no-report" not in got and "not-split" not in got, got
# So is a clue list held past it: with the copy's row gone, the held one is the last position's.
(broot / "clues_only" / "book" / "book-1009.json").write_text("{}")
report.write_text(json.dumps({"puzzles": [*json.loads(kept_report)["puzzles"], {"book_number": 8, "status": "cut-short"}]}))
got = {b["cause"]: b["puzzles"] for b in cov.books().result()["buckets"]}
assert got.get("cut-short") == 1 and "read-no-report" not in got, got
(broot / "clues_only" / "book" / "book-1009.json").unlink()
report.write_text(kept_report)
# A book that reprints one series (books.json `reprints`) leaves its unfiled positions to that series.
listed["books"][0]["reprints"] = "listener"
(broot / "tools" / "data" / "books.json").write_text(json.dumps(listed))
assert not any(b["cause"] in ("clues-only-refused", "budget-exhausted", "not-split") for b in cov.books().result()["buckets"])
del listed["books"][0]["reprints"]
del listed["books"][0]["printed_count"]
(broot / "tools" / "data" / "books.json").write_text(json.dumps(listed))
reads.write_text(reads.read_text().replace('"found": 6', '"found": 5'))
# A clue list held for a newspaper's puzzle (clues_only.fold_copies) is that puzzle's: held, and not one without a grid.
(broot / "puzzles" / "times" / "2000").mkdir(parents=True)
(broot / "puzzles" / "times" / "2000" / "times-9.json").write_text("{}")
rows = json.loads((broot / "tools" / "data" / "renamed_ids.json").read_text())
(broot / "tools" / "data" / "renamed_ids.json").write_text(json.dumps({**rows, "book-1002": "times-9"}))
was = cov.books().result()
cov._reprinted_ids.cache_clear()
now = cov.books().result()
assert (was["reprinted"], now["reprinted"]) == (0, 1) and was["filed"] == now["filed"], (was, now)
(broot / "tools" / "data" / "renamed_ids.json").write_text(json.dumps(rows))
cov._reprinted_ids.cache_clear()
# A report that lives on an unmounted media disk is deferred, not a missing row: every unfiled position of the
# reported books (3: the two with report rows and the one with none) is media-down.
import downloads
real_dl = (downloads.ROOT, acquire_book.DEFAULT_OUT, os.environ.pop("CT_DOWNLOADS", None))
downloads.ROOT = tmp / "no-media"
acquire_book.DEFAULT_OUT = downloads.ROOT / "ia-acquire"
got = {(b["cause"], b["puzzles"]) for b in cov.books().result()["buckets"]}
assert ("media-down", 3) in got and not any(c == "read-no-report" for c, _ in got), got
downloads.ROOT, acquire_book.DEFAULT_OUT = real_dl[0], real_dl[1]
if real_dl[2] is not None:
    os.environ["CT_DOWNLOADS"] = real_dl[2]
cov.ROOT = ROOT_REAL

# A book books.json marks out_of_scope (an American NYT anthology, not a cryptic
# book we collect) is never queued, re-read or counted as missing, however many
# puzzles the candidates ranking estimates for it; and an acquire run that finds
# no puzzle region leaves no empty folder behind (bwb_W9-CSK-409).
oroot = tmp / "oos"
(oroot / "tools" / "data").mkdir(parents=True)
(oroot / "puzzles" / "book" / "2000").mkdir(parents=True)
(oroot / "clues_only" / "book").mkdir(parents=True)
(oroot / "tools" / "data" / "renamed_ids.json").write_text("{}")
(oroot / "tools" / "data" / "books.json").write_text(json.dumps({"books": [
    {"book_index": 1, "identifier": "nyt-anthology", "out_of_scope": "NYT, not cryptic"}]}))
(oroot / "tools" / "data" / "book_candidates.json").write_text(json.dumps({"ranking": [
    {"identifier": "nyt-anthology", "estimated_puzzle_count": 50}]}))
oreads = oroot / "reads.json"
oreads.write_text("{}")
saved = (cov.ROOT, book_queue.ROOT, book_queue.READS)
cov.ROOT, book_queue.ROOT, book_queue.READS = oroot, oroot, oreads
assert book_queue.out_of_scope("nyt-anthology") and not book_queue.due("nyt-anthology")
assert book_queue.queue() == [] and book_queue.rereads() == []
assert cov.books().result()["missing"] == 0
cov.ROOT, book_queue.ROOT, book_queue.READS = saved
nopuzzles = tmp / "nopuzzles.txt"
nopuzzles.write_text("nothing that looks like a crossword here\n")
acq_out = tmp / "acq-out"
real_rec = book_queue.record_no_puzzles
book_queue.record_no_puzzles = lambda *a: None
try:
    acquire_book.main(["nyt-anthology", "--text", str(nopuzzles), "--out", str(acq_out)])
finally:
    book_queue.record_no_puzzles = real_rec
assert not (acq_out / "nyt-anthology").exists(), "a run with no puzzle region left an empty folder"

# One bucket per missing puzzle: recoverable beats not, unclaimed is no-source.
led = cov.Ledger("x", "numbers")
led.exists = {1, 2, 3, 4}
led.filed = {1}
led.claim(2, "none", "no-source")
led.claim(2, "timesforthetimes", "no-grid")        # recoverable: replaces
led.claim(2, "none", "no-source")                  # not: does not
led.claim(3, "archive.org", "blank-clues")
led.claim(3, "timesforthetimes", "no-grid")        # both recoverable: first stands
try:
    led.claim(4, "blog", "made-up")
    raise AssertionError("claim took a bucket CAUSES lacks")
except KeyError:
    pass
r = led.result()
got = {(b["source"], b["cause"]): b["puzzles"] for b in r["buckets"]}
assert got == {("timesforthetimes", "no-grid"): 1, ("archive.org", "blank-clues"): 1, ("none", "no-source"): 1}, got
assert (r["exist"], r["filed"], r["missing"]) == (4, 1, 3)
assert r["buckets"][-1]["cause"] == "no-source"     # not recoverable sorts last

# Known (/progress/'s whole bar) counts every puzzle printed by today, as if
# the series is still going, or up to its last issue if it ended. A running
# series carries its newest held number on at its held run's pace; a series
# with one dated number stops at its highest held.
import datetime
import series as sm
D = datetime.date
weekly = lambda s, n: {1: D(2000, 1, 2), 53: D(2000, 12, 31)}.get(n)          # 52 weeks, 52 numbers
assert cov.due_number("azed", {1, 53}, D(2001, 1, 28), weekly) == 57
assert cov.due_number("azed", {1, 53}, D(2000, 12, 31), weekly) == 53
assert cov.due_number("azed", {1, 53}, D(2000, 6, 1), weekly) == 53   # never below held
assert cov.due_number("azed", {53}, D(2030, 1, 1), weekly) == 53      # no pace to carry
assert cov.due_number("listener", {4016}, D(2026, 10, 15), lambda s, n: None) == 4938, "weekly from the blog's No 4,930"
assert cov.due_number("listener", {5000}, D(2026, 10, 15), lambda s, n: D(2026, 8, 14) if n == 5000 else None) == 5008, "a later held number is the anchor"
assert cov.number_runs("nation", {258, 3503}, D(2026, 10, 12), weekly) == [(1, 3529)], "ended at lastIssue"
monthly = lambda s, n: {20000: D(2000, 1, 1), 270: D(2024, 2, 1), 290: D(2025, 10, 1)}.get(n)
assert cov.number_runs("timesclub", {20000, 20279, 270, 290}, D(2026, 10, 1), monthly) == \
    [(20000, 20279), (270, 302)], "a renumbered series: the old run ends, the new one runs"
assert cov.number_runs("metro", {9516, 9520, 9521}, D(2026, 10, 11), weekly) == [(9516, 9516), (9520, 9520), (9521, 9521)], \
    "no archive: the puzzles held are the ones known to exist, not every day since the first"
led = cov.Ledger("metro", "numbers")
led.exists = {n for a, b in cov.number_runs("metro", {9516, 9520}, D(2026, 10, 11), weekly) for n in range(a, b + 1)}
led.filed = {9516, 9520}
assert led.result()["missing"] == 0
# A held special (series.is_special) moves neither the newest number nor what is missing.
sroot = tmp / "specials"
(sroot / "puzzles" / "toughie" / "2021").mkdir(parents=True)
for n in (2000, 2001, 100012):
    (sroot / "puzzles" / "toughie" / "2021" / f"toughie-{n}.json").write_text("{}")
saved_root, cov.ROOT = cov.ROOT, sroot
assert cov.held_numbers("toughie") == {2000, 2001}
# A newspaper puzzle whose book copy we hold (book_twins) is held: by number, and in a
# date-keyed ledger on the print date its number falls on. A pair whose book file is gone is not.
(sroot / "puzzles" / "book" / "1").mkdir(parents=True)
for n in (1001, 1002):
    (sroot / "puzzles" / "book" / "1" / f"book-{n}.json").write_text("{}")
(sroot / "tools" / "data").mkdir(parents=True)
(sroot / "tools" / "data" / "book_twins.json").write_text(
    json.dumps({"book-1001": "toughie-2003", "book-1002": "times-12", "book-1003": "toughie-2004"}))
cov._twin_ids.cache_clear()
assert cov.held_numbers("toughie") == {2000, 2001, 2003}
led = cov.Ledger("times", "print dates")
led.filed = {"2000-01-03", "2000-01-08"}
led.exists = led.filed | {f"2000-01-0{d}" for d in (4, 5, 6, 7)}
cov.claim_twins(led, "times", {10: "2000-01-03", 15: "2000-01-08"}, D(2000, 1, 8))
assert led.filed == {"2000-01-03", "2000-01-05", "2000-01-08"}, led.filed
assert led.reprinted == {"2000-01-05"}, "filed under the book: progress.own() counts it there alone"
assert cov.own_numbers("toughie") == {2000, 2001, 100012}
import book_twins
book_twins.add("book-1001", "toughie-2009", root=sroot)
assert book_twins.read(sroot)["book-1001"] == "toughie-2003", "a written row stands"
cov.ROOT = saved_root
# The daily job's tree has no puzzle files (--commit): read off git, every puzzle it asks about says what the files did.
croot = tmp / "committed"
for rel, body in {
    "puzzles/canberra/1970/canberra-1.json": {"date": "1970-01-02"},
    "puzzles/times/2000/times-9.json": {
        "date": "2000-01-05", "source": {"reprintedIn": [{"series": "toughie", "number": 7, "date": "2000-01-06"}]}},
    "puzzles/book/1/book-1001.json": {},
    "puzzles/toughie/2021/toughie-2000.json": {"date": "2021-01-05"},
    "puzzles/toughie/2021/toughie-100012.json": {},
    "clues_only/toughie/toughie-2002.json": {"date": "2021-01-07"},
    "tools/data/book_twins.json": {"book-1001": "toughie-2003"},
}.items():
    (croot / rel).parent.mkdir(parents=True, exist_ok=True)
    (croot / rel).write_text(json.dumps(body))
for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "fixture"]):
    subprocess.run(["git", "-C", str(croot), *args], check=True)


def puzzles_say():
    cov._print_dates.cache_clear(), cov._reprinted_ids.cache_clear(), cov._twin_ids.cache_clear()
    return (cov.held_numbers("toughie"), cov.own_numbers("times"), cov.number_date("toughie", 2000),
            cov.number_date("toughie", 2002), cov.number_date("toughie", 2001), cov._print_dates(cov.ROOT),
            cov._reprinted_ids(cov.ROOT), {p.stem for p in cov.puzzle_files(cov.ROOT, "canberra", "canberra-*")},
            sorted(p.stem for p in cov.puzzle_files(cov.ROOT)))


cov.ROOT = croot
was_cache = os.environ.get("CT_MTIME_CACHE_DIR")
os.environ["CT_MTIME_CACHE_DIR"] = str(tmp / "committed-cache")
from_files = puzzles_say()
assert from_files[0] == {7, 2000, 2002, 2003} and from_files[2] == D(2021, 1, 5), from_files
times_9 = (croot / "puzzles" / "times" / "2000" / "times-9.json").read_text()
assert cov.committed_text("times", 9) is None, "a tree with its files opens them"
cov.ask_commit("HEAD")
shutil.rmtree(croot / "puzzles")
shutil.rmtree(tmp / "committed-cache")
for read in ("off the blobs", "off the cache"):
    got = puzzles_say()
    assert got == from_files, (read, got, from_files)
assert cov.committed_text("times", 9) == times_9 and cov.committed_text("times", 8) is None
cov.ask_commit(None)
cov.ROOT = saved_root
cov._print_dates.cache_clear(), cov._reprinted_ids.cache_clear(), cov._twin_ids.cache_clear()
if was_cache is None:
    del os.environ["CT_MTIME_CACHE_DIR"]
else:
    os.environ["CT_MTIME_CACHE_DIR"] = was_cache
dated = lambda s, n: {2000: D(2020, 1, 7), 2001: D(2020, 1, 8), 100012: D(2020, 12, 25)}.get(n)
for fn in (cov.due_number, cov.number_runs):
    assert fn("toughie", {2000, 2001, 100012}, D(2021, 1, 1), dated) == fn("toughie", {2000, 2001}, D(2021, 1, 1), dated), fn.__name__
# A paper that stopped mid-year is downloadable to its last issue, not to the year's end.
assert cov.gale_spans()["beelzebub"][1] == cov.gale_spans()["indysunday"][1] == "2016-03-20"
# Beelzebub ended with the Independent on Sunday (20 March 2016): the numbers its pace puts after that never appeared,
# but for one filed or read off a page. The paper's cryptic went on on the web, so its numbers do count.
for name, gone in (("beelzebub", {1361, 1363}), ("indysunday", set())):
    led = cov.Ledger(name, "numbers")
    led.exists, led.filed = set(range(1355, 1365)), {1364}
    led.estimate = cov.estimated_dates({1311: "2015-04-19", 1312: "2015-04-26"})
    assert cov.never_printed(led, name, {1360, 1362}) == gone, name
# The website went from the paper's last cryptic (1361) to 1363: 1362 never appeared, and is not counted.
assert cov.never_printed(led, "indysunday", {1360}) == {1362}
# A Listener number whose own page was seen to print a competition is gone, though that page was read; a filed one is not.
comp = cov.Ledger("listener", "numbers")
comp.exists, comp.filed, comp.estimate = {397, 398, 402, 406}, {402}, lambda n: None
assert cov.never_printed(comp, "listener", {397, 398}) == {398, 406}
# The Times Jumbo's first printed number is 126: an unfiled one below it has no date to look for; a filed or read one counts.
jumbo = cov.Ledger("timesjumbo", "numbers")
jumbo.exists, jumbo.filed, jumbo.estimate = set(range(97, 128)), {99, 105}, lambda n: None
assert cov.never_printed(jumbo, "timesjumbo", {100}) == set(range(97, 126)) - {99, 100, 105}
# The Nation is one series, Nos 1-3529 (1943-2020), ended: not a running series carried on to today.
runs = cov.number_runs("nation", {268, 336}, D(2026, 12, 8), weekly)
assert runs == [(1, 3529)], runs
# A puzzle filed under another series (Canberra's reprint of a Times) is counted by that series.
led = cov.Ledger("canberra", "x")
led.filed = {"canberra-1", "canberra-2"}
led.exists = {"canberra-3"}
led.reprinted = {"canberra-2", "canberra-9"}
assert led.result()["reprinted"] == 1
import progress as _P
assert _P.own({"exist": 10, "filed": 4, "reprinted": 3}) == [7, 1] and _P.own({"exist": 10, "filed": 4}) == [10, 4]
# A printed daily's own numbering caps its print dates: Nos 10 and 13 on the
# 1st and the 6th leave two puzzles for four missing days, so the two with
# the least evidence (no source, then no crossword found) are not counted.
led = cov.Ledger("times", "print dates")
led.filed = {"2000-01-01", "2000-01-06"}
led.exists = led.filed | {"2000-01-02", "2000-01-03", "2000-01-04", "2000-01-05"}
led.claim("2000-01-02", "archive.org", "not-read")
led.claim("2000-01-03", "archive.org", "no-crossword-found")
led.claim("2000-01-05", "archive.org", "not-read")
assert sorted(cov.surplus_dates(led, {10: "2000-01-01", 13: "2000-01-06"}, "1999-12-23")) == \
    ["2000-01-03", "2000-01-04"], "the surplus goes, weakest evidence first"
# Before the first filed number: No 10 is the tenth, so nine dates before it.
assert cov.surplus_dates(led, {10: "2000-01-01"}, "1999-12-20") == []
led.exists |= {"1999-12-%d" % d for d in range(20, 32)}
assert len(cov.surplus_dates(led, {10: "2000-01-01", 13: "2000-01-06"}, "1999-12-20")) == 3 + 2
# The reverse: Nos 1 and 5 on two dates with one missing date between leave
# three numbers for one slot, so two printed puzzles have no date of ours.
led = cov.Ledger("times", "print dates")
led.filed = {"2000-01-01", "2000-01-03"}
led.exists = led.filed | {"2000-01-02"}
assert cov.undated_numbers(led, {1: "2000-01-01", 5: "2000-01-03"}, "2000-01-01") == {"No 2": 2, "No 3": 3}, \
    "the paper's own count stands; the numbers with no date slot get their own keys"
assert cov.undated_numbers(led, {1: "2000-01-01", 3: "2000-01-03"}, "2000-01-01") == {}
# Every series has a Known rule: printed days, numbers, Trove dates, the book
# estimates, or none because it is a reprint of another or our own.
for s in sm.SERIES:
    m = sm.meta(s)
    rule = (s in ac.PRINTED or sm.first_number(s) is not None or "numberIsDayCount" in m
            or s in ("canberra", sm.BOOK_SERIES) or m.get("reprints") or m.get("unlisted"))
    assert rule, f"{s}: no Known rule in tools/coverage.py, so /progress/ falls back to downloaded"
# The Canberra Times holds one puzzle a print date, so an unfiled article keys
# by its date and a date's other articles add nothing.
day = {"1": D(1989, 1, 3), "2": D(1989, 1, 3)}
assert cov.trove_key("1", day) == cov.trove_key("2", day) == "canberra-890103"

# Scan classes off the cached listings: a PDF archive.org never OCR'd is an
# edition like any other ("not-fetched" until fetched), a year whose listing is not cached "no-listing", a date no item
# holds "no-scan".
import datetime
cache = tmp / "cache"
(cache / "items").mkdir(parents=True)
(cache / "items" / "_group_ft.json").write_text(json.dumps(
    [{"identifier": f"FinancialTimes{y}UKEnglish"} for y in (1980, 1981)]))
(cache / "items" / "FinancialTimes1981UKEnglish.json").write_text(json.dumps(
    {"files": [{"name": "Apr 01 1981, Financial Times, #28435, UK (en).pdf", "format": "Image Container PDF"}]}))
saved = ac.CACHE, ac.LEDGERS, ac.corpus
ac.CACHE, ac.LEDGERS, ac.corpus = cache, [cache / "filed.jsonl"], lambda s: ({}, {})
got = {d: c for d, c, _ in ac.unfiled(filer.PAPERS["ft"], datetime.date(1981, 4, 2))}
assert (got["1981-04-01"], got["1981-04-02"], got["1980-04-01"], got["1972-04-04"]) == \
    ("not-fetched", "no-scan", "no-listing", "no-scan"), got
# On the media disk a fetched edition is one the archiveorg-editions (or
# gale-editions) manifest holds: its pages.json is never stat-ed.
ed = {d: e for d, _, e in ac.unfiled(filer.PAPERS["ft"], datetime.date(1981, 4, 2))}["1981-04-01"]
(cache / ed).mkdir(parents=True)
(cache / ed / "pages.json").write_text("{}")
assert {d: c for d, c, _ in ac.unfiled(filer.PAPERS["ft"], datetime.date(1981, 4, 2))}["1981-04-01"] == "not-read"
import media_manifest as mm
mm_saved = mm.DIR, mm.on_media
item_row = {"key": "FinancialTimes1981UKEnglish", **ac._item_off_media("FinancialTimes1981UKEnglish")}
mm.DIR, mm.on_media = tmp / "mf", lambda f: True
mm.DIR.mkdir()
(mm.DIR / "gale-editions.jsonl").write_text("")
(mm.DIR / f"{ac.fetcher.IA_ITEMS}.jsonl").write_text(json.dumps(item_row) + "\n")
for rows_, want in (([], "not-fetched"), ([{"edition": ed}], "not-read")):
    (mm.DIR / "archiveorg-editions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_))
    got = {d: c for d, c, _ in ac.unfiled(filer.PAPERS["ft"], datetime.date(1981, 4, 2))}
    assert got["1981-04-01"] == want, (rows_, got)
mm.DIR, mm.on_media = mm_saved
ac.CACHE, ac.LEDGERS, ac.corpus = saved

# A date no archive.org item holds is Gale's by hand inside its archive's
# span, no source's outside it, and a series with no Gale archive has none.
assert cov.scanless("ftcryptic", "1971-01-01") == ("gale", "by-hand-only")
assert cov.scanless("ftcryptic", "1887-06-01") == ("none", "no-source")
# The spans are gale_inbox's: the Telegraph's TGRH (1925-2000) is Gale's too.
assert cov.scanless("telegraph", "1971-01-01") == ("gale", "by-hand-only")
assert cov.scanless("telegraph", "2001-06-01") == ("none", "no-source")
assert cov.scanless("cryptic", "1971-01-01") == ("none", "no-source")
assert cov.scanless("times", "2014-12-31") == ("gale", "by-hand-only")
assert cov.scanless("times", "2015-06-01") == ("none", "no-source")
assert cov.CAUSES[("gale", "by-hand-only")].actionable
# A Guardian not held that the Canberra Times reprinted is in the target, unless Trove lacks that day's page.
kept_ = ac.unfiled, ac.corpus, cov.canberra_london_numbers.reprint_dates
ac.unfiled = lambda paper, today: [("1971-07-13", "canberra-reprint", None), ("1971-07-14", "no-scan", None)]
ac.corpus = lambda series: ({}, {})
cov.canberra_london_numbers.reprint_dates = lambda series, page=True: set() if page else {"1971-07-14"}
got = cov.printed("cryptic", None, datetime.date(1971, 7, 14)).claims
assert got == {"1971-07-13": ("trove", "canberra-reprint"), "1971-07-14": ("none", "reprint-page-missing")}, got
ac.unfiled, ac.corpus, cov.canberra_london_numbers.reprint_dates = kept_
# A Times date whose Canberra reprint we hold is held, whether the map matched its number or bracketed it.
london = {a: {"londonDate": d, "how": how, "number": 1} for a, d, how in
          (("11", "1974-01-17", "bracketed"), ("12", "1976-09-04", "bracketed"), ("13", "1977-07-28", "matched"), ("14", None, "matched"))}
files = [f'{{"url": "https://trove.nla.gov.au/newspaper/article/{a}"}}' for a in ("11", "13", "14")]
assert cov.canberra_london_numbers.held_dates("times", files, london) == {"1974-01-17", "1977-07-28"}
assert cov.canberra_london_numbers.held_dates("ft", iter(lambda: 1 / 0, None), london) == set()
# A Guardian date counts as held only once a Canberra file says it is that number's reprint.
guardians = {"1989-01-18": {"number": 17055, "guardianDates": ["1984-10-11"]}}
copy = ['{"reprintOf": "cryptic-17055"}']
assert cov.canberra_london_numbers.held_dates("cryptic", copy, guardians) == {"1984-10-11"}
assert cov.canberra_london_numbers.held_dates("cryptic", ['{"id": "canberra-890118"}'], guardians) == set()
# Inside the span the lookups say more: a downloaded page is held, an issue whose contents name no
# crossword is not listed, a found document not downloaded is still to download.
_docs = cov._gale_docs
cov._gale_docs = lambda: ({"TGRH/1971-01-01": {"doc": "a1"}, "TGRH/1971-01-02": {"why": "no crossword"},
                           "TGRH/1971-01-04": {"doc": "b2"}, "LSNR/1950-12-20": {"doc": "a1"}}, {"A1"})
assert [cov.scanless("telegraph", f"1971-01-0{d}")[1] for d in (1, 2, 4, 5)] == \
    ["page-held", "not-listed", "by-hand-only", "by-hand-only"]
# A day Gale's own issue list has no paper for leaves the target with its reason; one whose issue names no crossword stays.
cov._gale_docs = lambda: ({"TGRH/1971-04-09": {"why": cov.NO_ISSUE}, "TGRH/1955-04-05": {"why": cov.NO_ISSUE},
                           "TGRH/1926-05-06": {"doc": "a1"}, "TGRH/1971-01-02": {"why": "no crossword"}, "LSNR/1950-12-20": {"doc": "a1"}}, {"A1"})
assert [cov.scanless("telegraph", d) for d in ("1971-04-09", "1955-04-05", "1926-05-06", "1971-01-02")] == \
    [("none", "no-issue-holiday"), ("none", "no-issue"), ("gale", "page-held"), ("gale", "not-listed")]
# An issue that says it printed no crossword leaves the target too, though its page is held.
assert cov.no_issue("telegraph", "1977-01-03") == "no-issue"
assert cov.gale_cause("listener", "1950-12-23") == "by-hand-only"
assert cov.gale_cause("listener", "1950-12-23", 4) == "page-held"
cov._gale_docs = _docs
# A document held is whatever gale_fetch counts as got (an edition's own too), not only its fetched records.
# The manifest and records are this test's own, so no machine's copies decide what is held.
import gale_docs, gale_fetch, gale_inbox, media_manifest
kept_ = gale_docs.load, gale_fetch.have_docs, media_manifest.DIR, gale_fetch.FETCHED
with tempfile.TemporaryDirectory() as own:
    media_manifest.DIR, gale_fetch.FETCHED = Path(own), Path(own) / "fetched.json"
    media_manifest.path(gale_inbox.EDITIONS).write_text("")
    gale_docs.load, gale_fetch.have_docs = lambda: {"TTDA/1971-01-02": {"doc": "e5"}}, lambda: {"E5"}
    _docs.cache_clear()
    assert cov.gale_cause("times", "1971-01-02") == "page-held"
    gale_docs.load, gale_fetch.have_docs = kept_[:2]
    # With no editions manifest: a machine that fetched nothing still counts; one with fetched records stops.
    media_manifest.path(gale_inbox.EDITIONS).unlink()
    _docs.cache_clear()
    assert _docs()[1] == set()
    _docs.cache_clear()
    gale_fetch.FETCHED.write_text('{"e5": {}}')
    try:
        _docs()
    except SystemExit:
        pass
    else:
        raise AssertionError("a missing manifest was passed over")
media_manifest.DIR, gale_fetch.FETCHED = kept_[2:]
_docs.cache_clear()
# A page's number is its verdict's, whatever series its old id names.
assert cov.page_number({"verdicts": [{"id": "indysunday-954", "number": 954}], "scan": {"puzzles": [{"number": 12}]}}) == 954
assert cov.page_number({"scan": {"puzzles": [{"number": 12}]}}) == 12 and cov.page_number({}) is None
# A number refused as not its date's says nothing, the scan's own copy of it included.
assert cov.page_number({"verdicts": [{"number": 12, "refused": "x", "cause": "number-date-mismatch"}],
                        "scan": {"puzzles": [{"number": 12}]}}) is None

# An Independent on Sunday page counts as the Beelzebub's, but not where the puzzle on it is published as the Prize Crossword.
from types import SimpleNamespace
GALE_URL = "https://link.gale.com/apps/doc/{}/INDA?u=x"
sunday = SimpleNamespace(key="galeindysunday", series="indysunday", item=re.compile("GaleIndependentSunday"))
at_page = {"2009-10-25": "FQ1", "2009-11-01": "FQ2", "2009-12-27": "FQ3"}


def facts(d):
    if d.name not in at_page:
        raise FileNotFoundError(d)
    return GALE_URL.format(at_page[d.name]), None


stub = SimpleNamespace(FILERS={"galeindysunday": sunday}, ALSO={}, filing_series=lambda paper: "beelzebub", pages_facts=facts,
                       gale_doc=lambda url: url.split("/")[5] if url else None)
rows_ = [{"edition": f"GaleIndependentSunday2009UKEnglish/{day}", "verdicts": [{"id": f"{name}-{n}", "number": n, "wrote": True}]}
         for day, name, n in (("2009-10-25", "indysunday", 1028),    # published from this very page
                              ("2009-11-01", "indysunday", 1029),    # published from another page: this one holds a Beelzebub
                              ("2009-12-27", "beelzebub", 1036),     # published nowhere
                              ("2010-01-17", "indysunday", 1040))]   # its page is not here to ask
kept_ = ac.ledger, ac.corpus, cov.published_url, cov.prize_docs, gale_fetch.FETCHED
ac.ledger = lambda: {r["edition"]: r for r in rows_}
ac.corpus = lambda series: ({}, {"indysunday": {1028: "2009-10-25", 1029: "2009-11-01", 1040: "2010-01-17"}, "beelzebub": {}}[series])
cov.published_url = lambda series, n: GALE_URL.format({1028: "FQ1", 1029: "FQ9", 1040: "FQ4"}[n])
cov.prize_docs, gale_fetch.FETCHED = set, tmp / "none-fetched.json"
assert list(cov.gale_pages(stub)) == [
    ("indysunday", "2009-10-25", "filed-other-date", 1028), ("beelzebub", "2009-11-01", "read-not-filed", 1029),
    ("beelzebub", "2009-12-27", "read-not-filed", 1036), ("beelzebub", "2010-01-17", "read-not-filed", 1040)], list(cov.gale_pages(stub))
ac.ledger, ac.corpus, cov.published_url, cov.prize_docs, gale_fetch.FETCHED = kept_

# A numbered series' missing number whose estimated date is inside a Gale
# archive's years is Gale's by hand, not "no source"; one near an archive.org
# periodical issue is archive.org's to fetch; one outside both has no source.
by_number = {1000: "1950-01-07", 1100: "1951-12-08", 2000: "1970-01-03", 4000: "2008-06-14"}
at = cov.estimated_dates(by_number)
assert datetime.date.fromordinal(at(1050)).isoformat() == "1950-12-23", at(1050)
assert datetime.date.fromordinal(at(4100)) > datetime.date(2008, 6, 14)
assert cov.estimated_dates({})(5) is None
saved_p = cov.periodical_dates
cov.periodical_dates = lambda series: []
saved_d, cov.listener_dates = cov.listener_dates, lambda: {}
# The Listener's index dates a number where it has it, and a week with no crossword is no puzzle.
cov.listener_dates = lambda: {1050: D(2008, 6, 14), 1051: None}
led = cov.Ledger("listener", "numbers")
led.exists, led.filed = {1050, 1051}, set()
cov.claim_numbered_sources(led, "listener", by_number)
assert led.exists == {1050} and led.claims == {1050: ("gale", "by-hand-only")}, (led.exists, led.claims)
cov.listener_dates = lambda: {}
led = cov.Ledger("listener", "numbers")
led.exists, led.filed = {1050, 3000, 4100, 4500}, {1000}
cov.claim_numbered_sources(led, "listener", by_number)
assert led.claims[1050] == ("gale", "by-hand-only"), led.claims
assert led.claims[3000] == ("gale", "by-hand-only"), led.claims
assert 4500 not in led.claims, led.claims
cov.periodical_dates = lambda series: ["1950-12-23"]
led = cov.Ledger("listener", "numbers")
led.exists, led.filed = {1050, 3000}, set()
cov.claim_numbered_sources(led, "listener", by_number)
assert led.claims[1050] == ("archive.org", "not-fetched"), led.claims
assert led.claims[3000] == ("gale", "by-hand-only"), led.claims
# An issue whose page is laid out is held, not to fetch.
saved_l, cov.laid_out_dates = cov.laid_out_dates, lambda series: {"1950-12-23": True, "1951-01-06": False}
led = cov.Ledger("nation", "numbers")
led.exists, led.filed = {1050, 1052, 3000}, set()
cov.claim_numbered_sources(led, "nation", by_number)
assert led.claims[1052] == ("archive.org", "not-read"), led.claims
assert led.claims[1050] == ("archive.org", "page-held") and 3000 not in led.claims, led.claims
cov.periodical_dates, cov.laid_out_dates = saved_p, saved_l
# A Sunday whose issue Gale lists no Prize Crossword in leaves the target; one looked up by an older finder waits; one
# found is to download, or held once downloaded, and its document is not counted as the Beelzebub's.
import gale_docs
_docs, kind = cov._gale_docs, gale_docs.INDA_PRIZE_KIND
miss = {"why": "no crossword", "kind": kind, "matcher": gale_docs.MATCHER[kind]}
cov._gale_docs = lambda: ({f"INDA/{kind}/2001-01-07": miss, f"INDA/{kind}/2001-02-04": {**miss, "matcher": 0},
                           f"INDA/{kind}/2001-03-04": {"doc": "a1", "kind": kind}, f"INDA/{kind}/2001-04-01": {"doc": "b2", "kind": kind},
                           "INDA/2001-04-01": {"doc": "b2"}}, {"A1"})
cov._prize_absent.cache_clear()
led = cov.Ledger("indysunday", "numbers")
led.exists, led.filed = {1, 5, 9, 13}, set()
cov.claim_numbered_sources(led, "indysunday", {1: "2001-01-07", 101: "2002-12-08"})
assert led.claims == {1: ("none", "not-in-gale"), 5: ("gale", "not-listed"), 9: ("gale", "page-held"),
                      13: ("gale", "by-hand-only")}, led.claims
assert cov.prize_docs() == {"A1"}, cov.prize_docs()
cov._gale_docs = _docs
cov._prize_absent.cache_clear()
cov.listener_dates = saved_d
assert cov.CAUSES[("archive.org", "not-fetched")].actionable
# no_source.json lists the runs of the keys with no source, in key order.
assert cov.runs_of([1, 2, 3, 4, 5, 6], {1, 2, 4, 6}) == [[1, 2], [4, 4], [6, 6]]
assert cov.runs_of(["1950-01-02", "1950-01-03", "1950-01-05"], {"1950-01-03", "1950-01-05"}) == [["1950-01-03", "1950-01-05"]]
led = cov.Ledger("listener", "numbers")
led.exists, led.filed = {1, 2, 3, 4}, {2}
led.claims[4] = ("gale", "by-hand-only")
led2 = cov.Ledger("canberra", "x")
led2.exists = {"a"}
assert cov.no_source({"listener": led, "canberra": led2}) == {"listener": {"unit": "numbers", "count": 2, "runs": [[1, 1], [3, 3]]}}

# A missing puzzle printed before cryptics were is in no count: by its date key, its pages' dates, else its
# estimated date; a filed one stays, and so does one numbered above a filed one of a cryptic year.
led = cov.Ledger("telegraph", "print dates")
led.exists, led.filed = {"1928-05-01", "1929-12-31", "1930-01-01", "No 7"}, {"1929-12-31"}
led.claims["1928-05-01"] = ("gale", "downloaded")
num = cov.Ledger("sundaytimes", "numbers")
num.exists, num.filed = {1, 100, 250, 251, 300, 400}, {300}
num.day = cov.estimated_dates({262: "1930-01-05", 300: "1930-09-28"})
num.since = 262
num.dates.update({250: {"1929-10-13"}, 251: {"1929-10-20", "1930-02-02"}, 400: {"1929-01-06"}})
num.claims[250] = ("gale", "downloaded")
cov.drop_before_cryptics({"telegraph": led, "sundaytimes": num})
assert led.exists == {"1929-12-31", "1930-01-01", "No 7"} and not led.claims, (led.exists, led.claims)
assert num.exists == {251, 300, 400} and not num.claims, (num.exists, num.claims)
assert num.result()["missing"] == 2

# The Trove ledger read is the newest of this host's copy and the desktop's
# published live one; none at all reads as no age.


with tempfile.TemporaryDirectory() as _d:
    _d = Path(_d)
    _local, _live = _d / "trove-filed.jsonl", _d / "live.jsonl"
    _local.write_text("{}\n")
    os.utime(_local, (1_700_000_000, 1_700_000_000))
    _saved = cov.media_manifest.trove_ledger, cov.TROVE_LIVE, cov.TROVE_LIVE_HERE
    cov.media_manifest.trove_ledger, cov.TROVE_LIVE, cov.TROVE_LIVE_HERE = lambda cache: _local, _live, _d / "here"
    assert cov.trove_ledger_path()[0] == _local and cov.trove_ledger_path()[1] > 3
    _live.write_text("{}\n")
    assert cov.trove_ledger_path()[0] == _live and cov.trove_ledger_path()[1] < 1
    # The copy of the mirror's, once there is one, is read in the share's place.
    cov.TROVE_LIVE_HERE.write_text("{}\n")
    os.utime(cov.TROVE_LIVE_HERE, (1_700_000_100, 1_700_000_100))
    assert cov.trove_ledger_path()[0] == cov.TROVE_LIVE_HERE
    cov.TROVE_LIVE_HERE.unlink(), _local.unlink(), _live.unlink()
    assert cov.trove_ledger_path() == (_local, None)
    cov.media_manifest.trove_ledger, cov.TROVE_LIVE, cov.TROVE_LIVE_HERE = _saved

# Gale pages already downloaded are never "no source": each is downloaded and
# awaiting reading, read and incomplete, or filed, whichever paper it is of.
assert cov.CAUSES[("gale", "downloaded")].actionable
assert cov.gale_state("downloaded", False) == "downloaded, awaiting reading"
assert cov.gale_state("not-read", False) == "downloaded, awaiting reading"
assert cov.gale_state("no-grid", False) == "read, incomplete"
assert cov.gale_state("no-grid", True) == "filed"
# TGRH and INDA hold a daily and its Sunday paper: the weekday tells them apart.
assert cov.gale_series("TGRH", "1995-03-07") == "telegraph"
assert cov.gale_series("TGRH", "1995-03-05") == "sundaytel"
assert cov.gale_series("INDA", "1995-02-18") == "independent"
assert cov.gale_series("INDA", "1995-02-19") == "beelzebub"
assert cov.gale_series("STHA", "1990-01-07") == "sundaytimes"
assert cov.gale_series("FTHA", "1990-01-08") == "ftcryptic"
assert cov.gale_series("TLSH", "1995-01-06") == "tls"
assert cov.gale_series("TTDA", "1950-01-02") == "times"
assert cov.gale_series("LSNR", "1950-01-02") is None
# A numbered paper's page with no number read is numbered off the nearest filed puzzle by print days.
sunday_anchors = cov.gale_anchors({100: "2000-01-02", 110: "2000-03-12"})
assert cov.gale_number("sundaytel", "2000-01-23", sunday_anchors) == 103
assert cov.gale_number("sundaytel", "2000-03-05", sunday_anchors) == 109
assert cov.gale_number("sundaytel", "1999-12-26", sunday_anchors) == 99
assert cov.gale_number("sundaytel", "2000-01-23", []) is None
daily_anchors = cov.gale_anchors({500: "1990-01-08"})  # a Monday; the Independent prints Monday to Saturday
assert cov.gale_number("independent", "1990-01-15", daily_anchors) == 506
# A downloaded page claims its issue instead of "no source".
led = cov.Ledger("telegraph", "print dates")
led.exists = {"1995-03-07", "1995-03-08"}
cov.claim_dated(led, "gale", ["1995-03-07"], "downloaded")
res = led.result()
assert {(b["source"], b["cause"]): b["puzzles"] for b in res["buckets"]} == {
    ("gale", "downloaded"): 1, ("none", "no-source"): 1}, res
# A post whose number is held claims no gap: the filed Tuesday's undated post is not Wednesday's.
led = cov.Ledger("times", "print dates")
led.exists, led.filed = {"2016-06-21", "2016-06-22", "2016-06-23"}, {"2016-06-21"}
cov.claim_posts({"times": led}, {}, [("timesforthetimes", "times", 26444, ["2016-06-21", "2016-06-22"], "filed"),
                                     ("timesforthetimes", "times", 26446, ["2016-06-23"], "no-grid")],
                lambda s: {26444})
res = led.result()
assert {(b["source"], b["cause"]): b["puzzles"] for b in res["buckets"]} == {
    ("timesforthetimes", "no-grid"): 1, ("none", "no-source"): 1}, res


def ledger(filed, buckets):
    rows = [{"source": s, "cause": c, "puzzles": n, **cov.CAUSES[(s, c)]._asdict(), "sample": ["k"]}
            for s, c, n in buckets]
    return {"at": "2026-10-06T05:50:00-06:00",
            "series": {"times": {"unit": "print dates", "exist": 100, "filed": filed,
                                 "missing": 100 - filed, "buckets": rows, "notes": []}}}


# No recoverable bucket and no regression: no note at all.
quiet = ledger(50, [("none", "no-source", 50)])
assert cov.note(quiet, None) is None
assert cov.note(quiet, quiet) is None
# The note carries the top three recoverable buckets, owner and count.
busy = ledger(50, [("archive.org", "blank-clues", 20), ("archive.org", "no-grid", 9),
                   ("timesforthetimes", "no-grid", 7), ("archive.org", "not-a-grid", 2),
                   ("none", "no-source", 12)])
text = cov.note(busy, None)
assert "20 times puzzles, archive.org blank-clues" in text and "tools/file_archive_org_puzzles.py" in text
assert "not-a-grid" not in text and "no-source" not in text, text
# A drop in filed, or a no-cause bucket that was empty before, is a regression.
assert cov.regressions(ledger(49, []), quiet) == ["times filed 50 -> 49 (-1)"]
unknown = ledger(50, [("trove", "pending-no-cause", 3)])
assert cov.regressions(unknown, quiet)[0].startswith("new no-cause bucket: times trove pending-no-cause 3")
assert cov.regressions(unknown, unknown) == []
assert "Regressions" in cov.note(ledger(49, [("none", "no-source", 51)]), quiet)

# daily(): saves the ledger, and queues with -q only when the note has work.
calls = tmp / "calls"
Path(os.environ["WAKE_SH"]).write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" >> {calls}\n')
os.chmod(os.environ["WAKE_SH"], 0o755)
for built, wakes in ((quiet, False), (busy, True)):
    calls.unlink(missing_ok=True)
    cov.collect, cov.render = (lambda: {}), (lambda ledgers, b=built: b)
    cov.daily(dry=False)
    assert (cov.STATE / "latest.json").exists()
    assert calls.exists() == wakes, built
    if wakes:
        args = calls.read_text().split("\n")
        assert args[:3] == ["-q", "-c", "cryptic-crosswords"], args
# A blog post the grid search found more lights missing from than the
# tolerant search puts back is a partial post, not a search to retry; one gap
# (sundaytough 2's 23d) or no grid at all is still no-grid.
blogs = tmp / "blogs"
for blog in ("timesforthetimes", "bigdave44"):
    (blogs / blog).mkdir(parents=True)
    (blogs / blog / "parsed.jsonl").write_text("")
clue = lambda n: {"number": n, "direction": "across", "answer": "", "clue": "Clue words (5)", "enumeration": "5"}
recs = [{"post_id": i, "series": "toughie", "number": n, "date": "2010-01-01", "entries": [clue(k) for k in range(1, 25)]}
        for i, n in ((1, 92), (2, 101), (3, 2))]
(blogs / "bigdave44" / "parsed.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
(blogs / "bigdave44" / "attempts.jsonl").write_text(
    json.dumps({"post_id": 1, "how": "no grid: no light numbered 3, 11, 20"}) + "\n"
    + json.dumps({"post_id": 2, "how": "no grid"}) + "\n"
    + json.dumps({"post_id": 3, "how": "no grid: no light numbered 23"}) + "\n")
cov.BLOGS = blogs
got = {n: cause for _b, _s, n, _d, cause in cov.blog_rows()}
assert got == {92: "partial-post", 101: "no-grid", 2: "no-grid"}, got
assert not cov.CAUSES[("bigdave44", "partial-post")].actionable
print("coverage: ok")

# ft_pdf_rows asks the ft-pdf manifest which PDFs are fetched, never the disk:
# 2.pdf on disk but not in the manifest counts as not fetched.
(tmp / "dl" / "ft-pdf" / "pdf").mkdir(parents=True)
(tmp / "dl" / ".manifest").mkdir(parents=True)
(tmp / "dl" / "ft-pdf" / "index.json").write_text(
    '{"puzzles": {"1": {"date": "2020-01-01"}, "2": {"date": "2020-01-02"}}}\n')
(tmp / "dl" / "ft-pdf" / "pdf" / "2.pdf").write_text("")
(tmp / "dl" / ".manifest" / "ft-pdf.jsonl").write_text('{"key": "1.pdf", "at": 1}\n')
got = tools_py("import coverage as cov\nprint(sorted(cov.ft_pdf_rows()))", CT_DOWNLOADS=str(tmp / "dl"))
if got != "[(1, '2020-01-01', 'not-read'), (2, '2020-01-02', 'not-fetched')]":
    fail(f"ft_pdf_rows off the manifest: {got}")
# A refused attempt is bucketed by its `cause`; a row from before causes
# (prose only) stays refused-no-cause; a filed one is no gap.
(tmp / "dl" / "ft-pdf" / "index.json").write_text(
    '{"puzzles": {"3": {"date": "2020-01-03"}, "4": {"date": "2020-01-04"}, "5": {"date": "2020-01-05"}}}\n')
(tmp / "dl" / "ft-pdf" / "attempts.jsonl").write_text(
    json.dumps({"number": 3, "filed": False, "why": "no print date", "cause": "undated"}) + "\n"
    + json.dumps({"number": 4, "filed": False, "why": "PDF says No None"}) + "\n"
    + json.dumps({"number": 5, "filed": True, "why": None}) + "\n")
got = tools_py("import coverage as cov\nprint(sorted(cov.ft_pdf_rows()))", CT_DOWNLOADS=str(tmp / "dl"))
if got != "[(3, '2020-01-03', 'undated'), (4, '2020-01-04', 'refused-no-cause')]":
    fail(f"ft_pdf_rows refused causes: {got}")
print("ft_pdf_rows: ok")

# coverage.trove_articles lists the disk until trove-titles is complete, then
# asks only the manifest.
(tmp / "tv" / ".manifest").mkdir(parents=True)
(tmp / "tv" / "trove" / "5").mkdir(parents=True)
(tmp / "tv" / "trove" / "5" / "meta.json").write_text("{}\n")
(tmp / "tv" / ".manifest" / "trove-titles.jsonl").write_text('{"article": "9", "title": "x", "at": 1}\n')
tv = {"CT_DOWNLOADS": str(tmp / "tv")}
code = "import coverage as c; print(c.trove_articles())"
before = tools_py(code, **tv)
(tmp / "tv" / ".manifest" / "trove-titles.complete").write_text("{}\n")
after = tools_py(code, **tv)
if f"{before} {after}" != "['5'] ['9']":
    fail(f"trove_articles: {before} {after}")
print("trove_articles: ok")

# coverage.trove_dates reads the index listings until trove-dates is complete,
# then only the manifest; stamp_cause's zone check likewise off trove-zones.
(tmp / "tv" / "trove" / "index").mkdir(parents=True)
(tmp / "tv" / "trove-clues" / "7").mkdir(parents=True)
(tmp / "tv" / "trove" / "index" / "1980.jsonl").write_text('{"id": 5, "date": "Thursday 11 December 1980"}\n')
(tmp / "tv" / "trove-clues" / "7" / "zone0.png").write_text("")
(tmp / "tv" / ".manifest" / "trove-dates.jsonl").write_text(
    '{"article": "8", "date": "Friday 12 December 1980", "at": 1}\n')
(tmp / "tv" / ".manifest" / "trove-zones.jsonl").write_text(
    '{"article": "8", "readings": true, "at": 1}\n{"article": "7", "readings": false, "at": 1}\n')
q = '''import coverage as c, downloads, file_trove_puzzles as t
row = lambda a: {"article": a, "inputs": "h", "grid": "image", "pending": "x"}
print(c.trove_dates(), [a for a in "78" if not t.stamp_cause(row(a), downloads.TROVE_CLUES)])'''
before = tools_py(q, **tv)
(tmp / "tv" / ".manifest" / "trove-dates.complete").write_text("{}\n")
(tmp / "tv" / ".manifest" / "trove-zones.complete").write_text("{}\n")
after = tools_py(q, **tv)
if before != "{'5': datetime.date(1980, 12, 11)} ['8']":
    fail(f"trove_dates/zones listed: {before}")
if after != "{'8': datetime.date(1980, 12, 12)} ['7']":
    fail(f"trove_dates/zones manifest: {after}")
print("trove_dates, stamp_cause zones: ok")

# privateeye_wayback.lost reads the SSD summary fetch/fetch-ia/file write, not
# the captures: with it saved, the scans can go and the causes stand; a
# changed privateeye_wayback.py (version) indexes the disk again once.
(tmp / "pe" / "privateeye-wayback" / "ia").mkdir(parents=True)
(tmp / "pe" / "privateeye-wayback" / "ia" / "848_djvu.txt").write_text("no clues here\n")
(tmp / "pe" / "privateeye-wayback" / "refused.json").write_text('{"5": "grid does not rebuild"}\n')
got = tools_py('''
import json, shutil, privateeye_wayback as pw
causes = lambda: {n: c for n, c in pw.lost().items() if n in (2, 3, 69)}
first = causes()
s = json.loads(pw.summary_path().read_text())
assert s['ia'] == [3] and s['refused'] == ['5'], s
shutil.rmtree(pw.DIR)
second = causes()
s['version'] = 'old'
pw.summary_path().write_text(json.dumps(s))
print(first == second, first, causes())''', CT_DOWNLOADS=str(tmp / "pe"))
if got != ("True {2: 'scan-not-read', 3: 'scan-unparsed', 69: 'no-capture'} "
           "{2: 'scan-not-read', 3: 'scan-not-read', 69: 'no-capture'}"):
    fail(f"privateeye_wayback.lost off the summary: {got}")
print("privateeye_wayback.lost: ok")
