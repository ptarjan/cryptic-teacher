#!/usr/bin/env python3
"""A miscounted number of unclued lights is taken only where the printed solution proves the real one."""
import sys

import _path  # puts tools/ on sys.path
from _check import indented as check, fails
import paper_notes
import unclued_miscount

GRID = ["...", ".#.", "..."]
BLANK = ["1-across", "1-down"]
ROW = {"says": "1 unclued words", "true": "2 unclued words", "solution": "listener-2", "quote": "Solution of 1",
       "lights": {"0.0.across": "CAT", "0.0.down": "COW"}}

check("the solution's answers prove the count", unclued_miscount.unproven(ROW, GRID, BLANK) is None)
check("a light with no clue and no answer is refused", unclued_miscount.unproven(ROW, GRID, [*BLANK, "3-across"]))
check("fewer lights than the answers is refused", unclued_miscount.unproven(ROW, GRID, BLANK[:1]))
for what, change in [("no quote", {"quote": ""}), ("a count not of the lights", {"true": "3 unclued words"}),
                     ("a short answer", {"lights": {"0.0.across": "CA", "0.0.down": "COW"}}),
                     ("a crossing that disagrees", {"lights": {"0.0.across": "CAT", "0.0.down": "DOG"}})]:
    check(f"{what} is refused", unclued_miscount.unproven({**ROW, **change}, GRID, BLANK))
check("the checks read the true words", paper_notes.mended(ROW, "The 1 unclued words.") == "The 2 unclued words.")
check("they add the count a preamble does not give", paper_notes.mended({"true": "2 unclued words"}, "Fit them in.")
      == "Fit them in. The printed solution has 2 unclued words.")
sys.exit(1 if fails else 0)
