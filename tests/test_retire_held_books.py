#!/usr/bin/env python3
# A held unsolved book file beside its newspaper copy of every answer: is it passed by the audit's
# NEARDUP (puzzle_integrity.one_puzzle) and retired by fetch_puzzle.retire_held_yielded_books, while a
# pair that is not clearly the same puzzle is refused and left?
#
#     python3 tests/test_retire_held_books.py
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import fetch_puzzle
import puzzle_integrity
import puzzle_paths

fails = 0


def check(what, have, want):
    global fails
    ok = have == want
    fails += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want!r}, got {have!r}"))


WORDS = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet"]


def puzzle(pid, answers=None, n=10, length=5, annotate=(), tag=""):
    entries = []
    for i in range(1, n + 1):
        e = {"number": i, "direction": "across", "position": {"x": 0, "y": i}, "length": length,
             "clue": {"text": f"clue {tag} about {WORDS[i - 1]} number {i}", "enumeration": str(length)}}
        if answers and i in answers:
            e["solution"] = answers[i]
        if i in annotate:
            e["annotation"] = {"definitions": []}
        entries.append(e)
    return {"id": pid, "number": int(pid.rsplit("-", 1)[1]), "dimensions": {"cols": 5, "rows": n}, "entries": entries}


full = {i: f"WORD{i}" for i in range(1, 11)}
scratch = Path(tempfile.mkdtemp())
real_dir = puzzle_paths.PUZZLE_DIR
puzzle_paths.PUZZLE_DIR = scratch / "puzzles"


def reset(held):
    shutil.rmtree(scratch, ignore_errors=True)
    fetch_puzzle._CLUE_INDEX = None
    for p in held:
        path = puzzle_paths.PUZZLE_DIR / puzzle_paths.series_folder(p["id"]) / "2005" / f"{p['id']}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(p))


def held(pid):
    return puzzle_paths.find(pid) is not None


try:
    # (a) the audit's pair filter
    reset([puzzle("book-1"), puzzle("times-1", full)])
    check("audit: unsolved book beside a fully answered paper", puzzle_integrity.one_puzzle("book-1", "times-1"), True)
    check("audit: either order", puzzle_integrity.one_puzzle("times-1", "book-1"), True)
    for what, book, paper in (
            ("a book with one answer", puzzle("book-1", {1: "WORD1"}), puzzle("times-1", full)),
            ("a book with one annotation", puzzle("book-1", annotate=(2,)), puzzle("times-1", full)),
            ("a paper missing an answer", puzzle("book-1"), puzzle("times-1", {i: full[i] for i in range(1, 10)})),
            ("a grid of other lengths", puzzle("book-1"), puzzle("times-1", full, length=6)),
            ("fewer lights", puzzle("book-1", n=9), puzzle("times-1", full))):
        reset([book, paper])
        check("audit refuses " + what, puzzle_integrity.one_puzzle("book-1", "times-1"), False)
    reset([puzzle("times-1", full), puzzle("telegraph-1", full)])
    check("audit refuses two papers", puzzle_integrity.one_puzzle("times-1", "telegraph-1"), False)
    reset([puzzle("book-1"), puzzle("book-2", full)])
    check("audit refuses two books", puzzle_integrity.one_puzzle("book-1", "book-2"), False)
    check("audit refuses a pair not held", puzzle_integrity.one_puzzle("book-1", "times-99"), False)

    # (b) the retirement, with the rows and renamed_ids that go with it
    reset([puzzle("book-1"), puzzle("times-1", full), puzzle("book-2", {1: "WORD1"}), puzzle("book-3", tag="other")])
    data = scratch / "tools" / "data"
    data.mkdir(parents=True)
    (data / "ninas.json").write_text(json.dumps({"book-1": "a nina"}) + "\n")
    (data / "book_twins.json").write_text(json.dumps({"book-1": "times-1"}) + "\n")
    done = fetch_puzzle.retire_held_yielded_books()
    check("retires the one yielding book", done, [("book-1", "times-1")])
    check("the book file is gone", held("book-1"), False)
    check("the newspaper file stays", held("times-1"), True)
    check("a book with an answer stays", held("book-2"), True)
    check("a book with no copy stays", held("book-3"), True)
    check("renamed_ids sends the book to the paper",
          {k: v for k, v in json.loads((data / "renamed_ids.json").read_text()).items() if k != "README"},
          {"book-1": "times-1"})
    check("its table row moved", json.loads((data / "ninas.json").read_text()), {"times-1": "a nina"})
    check("its twin row dropped", json.loads((data / "book_twins.json").read_text()), {})
    fetch_puzzle._CLUE_INDEX = None
    check("a second run finds nothing", fetch_puzzle.retire_held_yielded_books(), [])

    # a dry run changes nothing; a pair on another grid is left
    reset([puzzle("book-1"), puzzle("times-1", full)])
    check("dry run lists it", fetch_puzzle.retire_held_yielded_books(write=False), [("book-1", "times-1")])
    check("dry run keeps the file", held("book-1"), True)
    reset([puzzle("book-1"), puzzle("times-1", full, length=6)])
    check("another grid is left", fetch_puzzle.retire_held_yielded_books(), [])
    check("another grid keeps the book", held("book-1"), True)
finally:
    puzzle_paths.PUZZLE_DIR = real_dir
    fetch_puzzle._CLUE_INDEX = None
    shutil.rmtree(scratch, ignore_errors=True)

sys.exit(1 if fails else 0)
