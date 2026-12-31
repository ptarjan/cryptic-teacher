#!/usr/bin/env python3
"""A page with the symbol of a chemical element in every square, and all 92 in the grid (tools/element_symbols.py), and one whose squares
hold the six faces of a die (full_squares.DIE)."""
import sys

import _path  # puts tools/ on sys.path
import element_symbols
import full_squares
from _check import got_want_below as same, fails

SAYS = ("The lights consist of sequences of symbols for the elements, one symbol appearing in each square. "
        "The symbol of each element from At. Nos. 1 to 92 occurs at least once.")
ROW = ["A" if s == "AR" else s for s in element_symbols.SYMBOLS]
PAGE = {"id": "x-1", "preamble": SAYS, "dimensions": {"cols": 92, "rows": 1}, "fullSquares": [],
        "preambleGrants": [{"grants": ["fullSquares"], "words": "one symbol appearing in each square"}],
        "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 92, "clue": {"text": "All of them"}}]}

same("the wording is read", element_symbols.stated(PAGE), True)
same("without the count of 92 it is not", element_symbols.stated({"preamble": SAYS.split(". ")[0]}), False)
same("there are 92, each once", len(set(element_symbols.SYMBOLS)), 92)
found, why = full_squares.worked_out(PAGE, {"1-across": ROW})
same("the squares of two letters are filed", (why, [s["holds"] for s in found]), (None, [s for s in ROW if len(s) == 2]))
same("a missing element is refused", full_squares.worked_out(PAGE, {"1-across": [*ROW[:-1], "HE"]})[1],
     "the preamble has every element from 1 to 92 in the grid, and U is not")
same("letters that are no symbol are refused", element_symbols.unproved({(0, 0): {"1-across": "XY"}}), "XY is the symbol of no element from 1 to 92")
same("two symbols at one square are refused", element_symbols.unproved({(0, 0): {"1-across": "H", "1-down": "HE"}}),
     "the answers put different symbols in [(0, 0)]")

SAYS_DIE = ("Having located the material required to make the thematic object in three-D, solvers should construct it. "
            "The sum of the clue numbers that have both a normal clue and a conventional grid entry confirms the number of squares.")
FACES = ["ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX"]
DIE = {**PAGE, "preamble": SAYS_DIE, "dimensions": {"cols": 7, "rows": 1},
       "preambleGrants": [{"grants": ["fullSquares"], "words": "both a normal clue and a conventional grid entry"}],
       "entries": [{**PAGE["entries"][0], "length": 7}]}
found, why = full_squares.worked_out(DIE, {"1-across": [*FACES, "S"]})
same("a die's six faces are filed", (why, [s["holds"] for s in found]), (None, FACES))
same("a face twice is refused", full_squares.worked_out(DIE, {"1-across": [*FACES[:5], "ONE", "S"]})[1],
     "the squares of several letters hold FIVE, FOUR, ONE, ONE, THREE, TWO, not ONE to SIX, each once")
sys.exit(1 if fails else 0)
