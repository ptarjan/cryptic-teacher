#!/usr/bin/env python3
# label_anagram_hints: a withheld clue that is only fodder and its "(anag.)" label gets its hint from code, where its
# paper and year allow wordplayOnly; every other withheld clue is left.
#
#     python3 tests/test_label_anagram_hints.py
import sys

import _path  # puts tools/ on sys.path
import label_anagram_hints as L
import puzzle_io
import validate_annotations as V
from _check import indented as check, fails


def entry(number, text, answer):
    """A light on a row of its own: 1 across on the top row, 5 across on the third, and so on."""
    return {"number": number, "direction": "across", "position": {"x": 0, "y": number - 1}, "length": len(answer),
            "clue": {"text": text, "enumeration": str(len(answer))}, "solution": answer}


def withheld(number, text, answer, **note):
    e = entry(number, text, answer)
    e[puzzle_io.WITHHELD] = {**puzzle_io.withheld_note("no word defines the answer", e), **note}
    return e


def puzzle(date, *entries, hinted=True):
    first = entry(1, "Toad in tripe (anag.)", "TREPIDATION")
    if hinted:
        first["annotation"] = L.hint(first)
    return {"id": "telegraph-9", "number": 9, "date": date, "dimensions": {"cols": 15, "rows": 15},
            "source": {}, "solutions": {}, "entries": [first, *entries]}


def bare():
    return withheld(5, '"Up tree" (anag.)', "REPUTE")


p = puzzle("1950-01-01", bare(), withheld(7, "Charles X", "CHASTEN"), withheld(9, "Up tree", "REPUTE"))
had = set(V.validate_puzzle(p, corpus=True)[1])
check("only the proven clue is written", L.fill(p) == (["5-across"], None))
e = p["entries"][1]
check("its record goes and the hint quotes the print", puzzle_io.WITHHELD not in e and e["annotation"]["wordplayOnly"] is True
      and e["annotation"]["wordplay"]["parts"] == [{"words": "Up tree", "at": 1}]
      and e["annotation"]["wordplay"]["indicators"][0]["text"] == "anag." and e["annotation"]["wordplay"]["indicators"][0]["at"] == 11)
check("the validator finds nothing new", set(V.validate_puzzle(p, corpus=True)[1]) <= had)
check("a clue already marked for another look is written too",
      L.fill(puzzle("1950-01-01", withheld(5, "Attunes (anag.)", "TETANUS", recheck="look again")))[0] == ["5-across"])
check("a named clue is skipped", L.fill(puzzle("1950-01-01", bare()), {"telegraph-9#5-across"}) == ([], None))
check("a year outside the bands is left", L.fill(puzzle("1975-01-01", bare())) == ([], None))
check("a puzzle with no hints is left to its first run", L.fill(puzzle("1950-01-01", bare(), hinted=False)) == ([], None))
# The per-field ratchet errors on a missing `spelling`, which code cannot write: that clue waits, its neighbour does not.
apos = withheld(7, "Do send me ashes (anag.)", "DEADMENSSHOES")
apos["clue"]["enumeration"] = "4,4,5"
p = puzzle("1950-01-01", bare(), apos)
check("a clue short of a field only the hint writer can give stays withheld",
      L.fill(p) == (["5-across"], None) and puzzle_io.WITHHELD in p["entries"][2] and "annotation" not in p["entries"][2])
stale = bare()
stale["clue"]["text"] = "Tree up (anag.)"
check("a clue changed since it was withheld is the hint writer's", L.fill(puzzle("1950-01-01", stale)) == ([], None))

sys.exit(1 if fails else 0)
