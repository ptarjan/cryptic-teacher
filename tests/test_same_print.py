#!/usr/bin/env python3
# Is a book puzzle and a newspaper puzzle answering alike throughout accepted by the
# duplicate check (reprints.same_print, puzzle_write.check_not_copy, the audit's
# NEARDUP) without a clue_index.REPRINTS row, while two papers, two books, differing
# answers and too few answers are still refused? Are the hand rows honoured?
#
#     python3 tests/test_same_print.py
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import clue_index
import puzzle_write
import puzzle_integrity
import puzzle_paths
import reprints
from _check import got_want_expected as check, fails


WORDS = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel", "india", "juliet"]


def puzzle(pid, answers=None, n=10):
    """A puzzle of `n` lights whose clue words are the same in every puzzle; `answers` ({light: word}) fills some."""
    entries = []
    for i in range(1, n + 1):
        e = {"number": i, "direction": "across", "position": {"x": 0, "y": i}, "length": 5,
             "clue": {"text": f"clue about {WORDS[i - 1]} number {i}", "enumeration": "5"}}
        if answers and i in answers:
            e["solution"] = answers[i]
        entries.append(e)
    return {"id": pid, "number": int(pid.rsplit("-", 1)[1]), "dimensions": {"cols": 5, "rows": n}, "entries": entries}


full = {i: f"WORD{i}" for i in range(1, 11)}
book, paper = puzzle("book-1", full), puzzle("times-1", full)
same = reprints.same_print
check("book and paper, every answer alike: one print", same(book, paper), True)
check("either order", same(paper, book), True)
check("answers compared as letters", same(puzzle("book-1", {i: f"word {i}" for i in range(1, 11)}), paper), True)
check("one light in ten unanswered still agrees", same(book, puzzle("times-1", {i: full[i] for i in range(1, 10)})), True)
check("two papers are refused", same(puzzle("times-1", full), puzzle("telegraph-1", full)), False)
check("two books are refused", same(puzzle("book-1", full), puzzle("book-2", full)), False)
check("one answer differing is refused", same(book, puzzle("times-1", {**full, 4: "OTHER"})), False)
check("too few answered is refused", same(book, puzzle("times-1", {i: full[i] for i in range(1, 6)})), False)
check("an unanswered paper is refused", same(book, puzzle("times-1")), False)
check("an unanswered book is refused", same(puzzle("book-1"), paper), False)
check("few lights, all answered, are too few to judge",
      same(puzzle("book-1", {i: full[i] for i in range(1, 4)}, n=3), puzzle("times-1", {i: full[i] for i in range(1, 4)}, n=3)), False)

# The write path (check_not_copy) and the audit, over a scratch corpus.
scratch = Path(tempfile.mkdtemp())
real_dir = puzzle_paths.PUZZLE_DIR
puzzle_paths.PUZZLE_DIR = scratch / "puzzles"
puzzle_write._CLUE_INDEX = None


def hold(p):
    path = puzzle_paths.PUZZLE_DIR / puzzle_paths.series_folder(p["id"]) / "2005" / f"{p['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(p))


def refused(new, held):
    """Whether filing `new` over a corpus holding `held` is refused as a copy."""
    shutil.rmtree(puzzle_paths.PUZZLE_DIR, ignore_errors=True)
    puzzle_write._CLUE_INDEX = None
    for p in held:
        hold(p)
    try:
        puzzle_write.check_not_copy(new, record=False)
    except puzzle_integrity.RefusedWrite:
        return True
    return False


try:
    t2, b2, b3, t3 = puzzle("times-2", full), puzzle("book-2", full), puzzle("book-3", full), puzzle("times-3", full)
    check("rewrite: held paper beside a book answering alike", refused(t2, [t2, b2]), False)
    check("rewrite: held book beside a paper answering alike", refused(b3, [b3, t3]), False)
    check("first write: new paper over a book answering alike", refused(t2, [b2]), True)
    check("first write: new book over a paper answering alike", refused(b3, [t3]), True)
    for what, new, other in (
            ("paper beside a book, one answer differing", puzzle("times-2", {**full, 4: "OTHER"}), b2),
            ("paper beside a book, too few answers", puzzle("times-2", {i: full[i] for i in range(1, 6)}), b2),
            ("paper beside a paper", t2, puzzle("telegraph-2", full)),
            ("book beside a book", b3, b2),
            ("paper with no answers beside an answered book", puzzle("times-2"), b2)):
        check("rewrite: held " + what, refused(new, [new, other]), True)
    # The audit's pair filter reads the held files.
    for p in (puzzle("book-4", full), puzzle("times-4", full), puzzle("times-5", full), puzzle("telegraph-5", full)):
        hold(p)
    check("audit: book and paper alike", puzzle_integrity.reprints_agree("book-4", "times-4"), True)
    check("audit: two papers", puzzle_integrity.reprints_agree("times-5", "telegraph-5"), False)
    check("audit: a pair not held", puzzle_integrity.reprints_agree("book-4", "times-99"), False)
    # A sparse checkout (check.yml) lacks the other copy's file: not judged there.
    check("sparse: a book beside a paper not on disk", puzzle_integrity.unread_reprint("book-4", "times-99"), True)
    check("sparse: either order", puzzle_integrity.unread_reprint("times-99", "book-4"), True)
    check("sparse: both on disk are judged", puzzle_integrity.unread_reprint("book-4", "times-4"), False)
    check("sparse: two papers are judged on their clues", puzzle_integrity.unread_reprint("times-5", "telegraph-99"), False)
    # Clues alike to the letter (DUPLICATE) are judged by the same rule as clues nearly alike (NEARDUP).
    groups = puzzle_integrity.duplicate_groups
    check("same clues: a book beside its paper", groups([["times-4", "book-4"], ["times-4"]]), [])
    check("same clues: two papers", groups([["times-5", "telegraph-5"]]), [["telegraph-5", "times-5"]])
    check("same clues: a third copy still counts", groups([["times-4", "book-4", "times-5"]]),
          [["book-4", "times-4", "times-5"]])
    hold(puzzle("times-6", {**full, 4: "OTHER"}))
    check("same clues: a book answering differently", groups([["book-4", "times-6"]]), [["book-4", "times-6"]])
    check("same clues, sparse: a paper not on disk", groups([["book-4", "times-99"]], True), [])
    check("same clues, whole corpus: a paper not held", groups([["book-4", "times-99"]]), [["book-4", "times-99"]])
    # A book already pointed at the newspaper id in renamed_ids.json lets that puzzle be filed, answered or not.
    table = scratch / "tools" / "data" / "renamed_ids.json"
    table.parent.mkdir(parents=True, exist_ok=True)
    held_book = puzzle("book-7", full)
    check("no row: an unanswered paper beside its book is refused", refused(puzzle("times-7"), [held_book]), True)
    table.write_text(json.dumps({"book-7": "times-7"}))
    check("pointed: the unanswered paper files", refused(puzzle("times-7"), [held_book]), False)
    check("pointed: another paper is refused", refused(puzzle("times-8"), [held_book]), True)
    check("pointed: a differing answer is refused", refused(puzzle("times-7", {**full, 4: "OTHER"}), [held_book]), True)
    check("pointed: another grid is refused", refused(puzzle("times-7", full, n=9), [held_book]), True)
    # The audit accepts what the write gate filed.
    hold(puzzle("times-7"))
    hold(puzzle("times-8"))
    check("audit: the pointed pair is one puzzle", groups([["book-7", "times-7"]]), [])
    check("audit: an unpointed paper still counts", groups([["book-7", "times-8"]]), [["book-7", "times-8"]])
finally:
    puzzle_paths.PUZZLE_DIR = real_dir
    puzzle_write._CLUE_INDEX = None
    shutil.rmtree(scratch, ignore_errors=True)

# The hand rows are honoured on the path an annotation takes: the index's matches() leaves a
# known copy out, which is what check_not_copy and check_not_become_copy read.
keys = clue_index.clue_keys(puzzle("x-1", full))
for pair in (("book-11076", "times-23114"), ("book-23031", "telegraph-19743"),
             ("book-23112", "telegraph-19899"), ("book-42053", "sundaytimes-2262")):
    index = clue_index.ClueIndex()
    index.add(pair[0], puzzle(pair[0], full))
    check(f"{pair[0]} is a known copy of {pair[1]}", clue_index.known_copy(*pair), True)
    check(f"{pair[1]} filed over {pair[0]}: index finds no copy", index.matches(pair[1], keys), [])
    check(f"an unlisted id over {pair[0]} is a copy", [m[0] for m in index.matches("times-777", keys)], [pair[0]])

sys.exit(1 if fails else 0)
