#!/usr/bin/env python3
"""A page each of whose clue lines leads to two whole lights that cross (open_grid.crossed_pairs, Listener 2778)."""
import copy
import sys

import _path  # puts tools/ on sys.path
import open_grid
from _check import got_want_below as same, fails

SAYS = "Every clue is in fact two clues side by side to two intersecting lights. Which of the answers are Across and which Down is revealed."
ROWS = ("CATS", "XOXE", "XEXA", "OWLX")
PAGE = {"id": "listener-99999", "preamble": SAYS, "openGrid": {"way": "either"}, "looseClues": True, "lightPaths": "line", "squareLabels": [[""] * 4] * 4, "dimensions": {"cols": 4, "rows": 4},
        "entries": [{"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 4, "solution": row}
                    for n, row in enumerate(ROWS, 1)]}
LETTERS = {(x, y): ch for y, row in enumerate(ROWS) for x, ch in enumerate(row)}


def fault(answer, count):
    return open_grid.pair_fault(PAGE, LETTERS, {"solution": answer, "clue": {"text": "Some words", "enumeration": count}})


same("the words are read", [open_grid.crossed_pairs(p) for p in (PAGE, {**PAGE, "preamble": "Two clues side by side."},
                                                                 {**PAGE, "openGrid": {"way": "plain"}})], [True, False, False])
same("one across and one down through a square, in either order", [fault("CATSSEA", "4,3"), fault("SEACATS", "3,4")], [None, None])
same("two lights that read and do not cross", fault("OWLSEA", "3,3"),
     "OWL and SEA do not read one across and one down through a square they share")
same("two that lie one way", bool(fault("CATTS", "3,2")), True)
same("a word not in the grid", bool(fault("CATSSET", "4,3")), True)
same("counts that are not its parts'", [fault("CATSSEA", c) for c in ("4,4", "7")], ["CATSSEA is not two answers of the counts its clue prints"] * 2)

# The page's own check asks it of each line, and a page that says nothing of pairs has each line read whole.
page = {**copy.deepcopy(PAGE), "offGrid": [{"label": "a", "solution": "CATSSEA", "clue": {"text": "Some words", "enumeration": "4,3"}}]}
read = [[why for why in open_grid.faults(p) if "line 1" in why] for p in (page, {**page, "preamble": ""})]
same("the page's check", read, [[], ["openGrid: line 1: CATSSEA does not read across or down in the grid"]])
sys.exit(1 if fails else 0)
