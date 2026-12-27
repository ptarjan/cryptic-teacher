#!/usr/bin/env python3
# Does the untracked walk over puzzles/ skip the ~57k generated page folders
# (and the ~80k .js shims) while still finding a stray or a filed puzzle, and
# do the fetchers bring the index up to date incrementally rather than in full?
#
#     python3 tests/test_corpus_pathspecs.py
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path

import puzzle_integrity
import puzzle_paths
from _check import want_got_expected as check, fails


for name, shim in [("cryptic-30085", True), ("12345", True), ("cryptic", False), ("times", False),
                   ("idx", False), ("a-b-7", True), ("independent-8608.js", False)]:
    check(f"is_shim_folder({name!r})", shim, puzzle_paths.is_shim_folder(name))

tmp = Path(tempfile.mkdtemp())
try:
    git = lambda *a: subprocess.run(["git", "-C", str(tmp), *a], check=True, capture_output=True)
    git("init", "-q")
    pz = tmp / "puzzles"
    for d in ("times/2020", "indysunday/2021", "cryptic-30085", "123", "idx"):
        (pz / d).mkdir(parents=True)
    (pz / "cryptic-30085" / "index.html").write_text("x")
    (pz / "123" / "index.html").write_text("x")
    (pz / "times-1.js").write_text("shim")
    (pz / "times" / "2020" / "times-1.json").write_text("{}")
    (pz / "indysunday" / "2021" / "indysunday-2.json").write_text("{}")
    (pz / "cryptic-5.json").write_text("{}")        # a stray flat file
    (pz / "index.json").write_text("{}")
    puzzle_paths.PUZZLE_DIR = pz
    specs = puzzle_paths.corpus_pathspecs()
    check("shim folders and .js shims are not asked about",
          [":(literal)puzzles/" + n for n in ("cryptic-5.json", "idx", "index.json", "indysunday", "times")], specs)
    # git agrees, and so does listing(): the filed puzzles and the stray are all found
    found = git("ls-files", "-o", "-z", "--", *specs).stdout.decode().split("\0")
    check("git finds the filed puzzles and the stray", sorted([
        "puzzles/cryptic-5.json", "puzzles/index.json", "puzzles/indysunday/2021/indysunday-2.json",
        "puzzles/times/2020/times-1.json"]), sorted(f for f in found if f))
    check("listing() names the same json files", sorted([
        "puzzles/cryptic-5.json", "puzzles/index.json", "puzzles/indysunday/2021/indysunday-2.json",
        "puzzles/times/2020/times-1.json"]), sorted(puzzle_integrity.listing()))
    # a new series folder is picked up without being registered anywhere
    (pz / "newpaper" / "2022").mkdir(parents=True)
    (pz / "newpaper" / "2022" / "newpaper-9.json").write_text("{}")
    check("a new series folder is walked", True, "puzzles/newpaper/2022/newpaper-9.json" in puzzle_integrity.listing())
    puzzle_paths.PUZZLE_DIR = tmp / "absent"
    check("no puzzles folder: no pathspecs (never the whole repo)", [], puzzle_paths.corpus_pathspecs())
finally:
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)

# Every fetcher that reindexes after filing does it incrementally: each way it files a puzzle is run with the
# fetch itself stubbed to say one arrived, and which of the two reindexers it called is noted.
import importlib
from unittest import mock
import fetch_puzzle
import index_build

PUZZLES = Path(tempfile.mkdtemp())

def stubbed(m, **names):
    mock.patch.multiple(m, **names).start()   # reindexed() stops it


def independent_walk(m):
    stubbed(m, http_get=lambda *a: "", parse=lambda *a: {"series": "independent", "number": 1, "id": "x-1"},
            puzzle_path=lambda *a: PUZZLES / "none.json", file_puzzle=lambda *a: None, RERUNS_FROM="999999")
    m.backfill(["260101"])


def globeandmail_walk(m):
    stubbed(m, fetch_date=lambda *a: True)
    m.run_dates(["260101"], PUZZLES, False)


def observer_walk(m):
    stubbed(m, puzzle_path=lambda *a: PUZZLES / "none.json", fetch_number=lambda *a: True)
    m.walk([1])


def independent_day(m):
    stubbed(m, fetch_day=lambda *a, **k: True)
    m.one_date(["260101"])


def telegraph_holes(m):
    stubbed(m, calendar=lambda years: [], holes=lambda rows: [("telegraph", 1, "2026-01-01", "v", "s")],
            blog_setters=dict, fetch=lambda *a, **k: (True, None))
    m.main(["--holes", "1", "--reindex"])


def observer_number(m):
    stubbed(m, fetch_number=lambda *a, **k: True)
    m.number_command(["1"])


def wayback_range(m):
    stubbed(m, puzzle_path=lambda *a: PUZZLES / "none.json", fetch_one=lambda *a: ({"id": "x-1"}, "url"),
            write_puzzle_file=lambda path, *a, **k: path)
    m.main(["--series", sorted(m.SERIES_CHOICES)[0], "--range", "1-1"])


FILES_ONE = {
    "independent": [independent_walk, independent_day],
    "telegraph": [telegraph_holes],
    "globeandmail": [globeandmail_walk],
    "observer": [observer_walk, observer_number],
    "wayback": [wayback_range],
}


def reindexed(fetcher, run):
    """Which reindexers `run` of tools/fetch_<fetcher>.py called, in order."""
    called, m = [], importlib.import_module(f"fetch_{fetcher}")
    note = {"reindex": lambda *a, **k: called.append("full"), "reindex_changed": lambda *a, **k: called.append("changed")}
    with mock.patch.multiple(index_build, **note), mock.patch.multiple(fetch_puzzle, **note), mock.patch.object(puzzle_paths, "PUZZLE_DIR", PUZZLES):
        with mock.patch.multiple(m, create=True, **note):
            try:
                run(m)
            finally:
                mock.patch.stopall()
    return called


for f in ("independent", "telegraph", "globeandmail", "observer", "wayback"):
    check(f"fetch_{f} brings the index up to date with reindex_changed(), never the full reindex()",
          ["changed"] * len(FILES_ONE[f]), [step for run in FILES_ONE[f] for step in reindexed(f, run)])

sys.exit(1 if fails else 0)
