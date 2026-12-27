#!/usr/bin/env python3
# A puzzle whose clues are pointers at clues printed elsewhere has no clues.
#
#     python3 tests/test_placeholder_clues.py
#
# The Guardian's 2000-02 alphabetical jigsaws print "See special instructions"
# (or "See clues page") on every light. Read as clues, each would queue its
# puzzle for an annotation run that could only end in "produced no change".
# placeholder_clues() reads them as missing, puzzle-wide; one such pointer among
# real clues (cryptic-26741's 5-down, defined by the preamble) stays a clue.
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path

import enumeration
import puzzle_write
import puzzle_io
from groups import entry_id
from _check import indented as check, fails


def entry(eid, clue, **kw):
    num, _, d = eid.partition("-")
    text = enumeration.split(clue)[0]
    e = {"number": int(num), "direction": d, "position": {"x": 0, "y": 0},
         "length": 5, "solution": "ABCDE",
         "clue": enumeration.clue(clue, missing=not puzzle_io.has_words(text))}
    e.update(kw)
    return e


pointers = {"id": "cryptic-22529", "entries": [
    entry("1-across", "See special instructions (5)"),
    entry("2-down", "See clues page (5)"),
    entry("3-down", "Follow the link below to see today's clues (5)"),
    entry("4-across", " (5)"),
]}
check("every pointer in an all-pointer puzzle is a placeholder",
      puzzle_io.placeholder_clues(pointers["entries"]) == {"1-across", "2-down", "3-down"})
check("an all-pointer puzzle has nothing to annotate, so is never queued",
      puzzle_io.unannotated_clues(pointers) == [] and puzzle_io.puzzle_is_annotated(pointers))
check("its coverage counts no clues", puzzle_io.clue_coverage(pointers) == {"present": 0, "total": 4})

# The mirror: the same pointer beside real clues is a light the preamble
# defines, and still wants annotating.
preamble = {"id": "cryptic-26741", "entries": [
    entry("1-across", "Force a writer to absorb Republican material (5)"),
    entry("5-down", "(See special instructions) (5)"),
]}
check("a pointer beside real clues is not a placeholder",
      puzzle_io.placeholder_clues(preamble["entries"]) == set())
check("and is still queued for annotation",
      [entry_id(e) for e in puzzle_io.unannotated_clues(preamble)] == ["1-across", "5-down"])
check("and counts as a clue", puzzle_io.clue_coverage(preamble) == {"present": 2, "total": 2})
check("a clue that opens like a pointer is wordplay",
      not puzzle_io.ELSEWHERE.match("See instruction confused medical expert"))

# A re-fetch: the fetcher stores placeholders as missing, and a stored
# placeholder is not "recovered" text to carry over a blank.
fetched = {"id": "cryptic-22529", "entries": [entry("1-across", " (5)"), entry("2-down", " (5)")]}
stored = {"id": "cryptic-22529", "entries": [
    entry("1-across", "See special instructions (5)"), entry("2-down", "See clues page (5)")]}
puzzle_write.carry_recovered_clues(fetched, stored)
check("a stored placeholder is not carried over a re-fetch",
      all(e["clue"].get("missing") and "text" not in e["clue"] for e in fetched["entries"]))
stored["entries"][0] = entry("1-across", "Recovered from the clue page (5)")
puzzle_write.carry_recovered_clues(fetched, stored)
check("a recovered clue still is",
      fetched["entries"][0]["clue"].get("text") == "Recovered from the clue page")

# The write guard protects a clue's words, and a placeholder has none to lose.
import puzzle_integrity
blank = {"id": "cryptic-22529", "entries": [entry("1-across", " (5)"), entry("2-down", " (5)")]}
was = {"id": "cryptic-22529", "entries": [
    entry("1-across", "See special instructions (5)"), entry("2-down", "See clues page (5)")]}
flags = []
puzzle_integrity.check_rewrite(was, blank, flags)
check("blanking a placeholder is not losing a clue", flags == [])
flags = []
puzzle_integrity.check_rewrite(preamble, {"id": "cryptic-26741", "entries": [
    entry("1-across", " (5)"), entry("5-down", " (5)")]}, flags)
check("blanking a real clue, preamble pointer included, still is", len(flags) == 2)

print("placeholder_clues: all checks passed" if not fails else "placeholder_clues: FAILED")
sys.exit(1 if fails else 0)
