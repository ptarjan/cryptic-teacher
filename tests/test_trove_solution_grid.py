#!/usr/bin/env python3
# Does trove_solution_grid read a puzzle's grid off its printed solution, and give none for a list it cannot prove?
#
#     python3 tests/test_trove_solution_grid.py
#
# The fixture is the Canberra Times cryptic of 16 December 1983: its clue lists as the filer parses them (the page's footer
# run on under DOWN), the "Yesterday's solution" cut from the next day's article, and the grid checked by eye.
import copy
import json
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_trove_puzzles as ftp
import trove_solution_grid as tsg
import trove_solution_ocr as tso
from _check import fails, indented as check

tso._CORPUS[str(tso.CORPUS_ROOT)] = frozenset()  # the word lists alone: the corpus is no part of this
HERE = Path(__file__).resolve().parent / "fixtures" / "trove_solution_grid"
held = json.loads((HERE / "puzzle.json").read_text())
PICTURE = HERE / "solution.png"
parsed = {d: [{"tokens": [set(t) for t in c["number"]], "text": c["text"], "enums": set(c["enums"]), "see": c["see"]}
              for c in clues] for d, clues in held["clues"].items()}


def read(change=lambda p: None):
    p = copy.deepcopy(parsed)
    change(p)
    return tsg.grid_off(p, PICTURE, answers=False)


def swap(p):
    """Every clue's words another clue's: the numbers and counts still fit the grid, the letters answer nothing."""
    every = p["across"] + p["down"][:-1]
    texts = [c["text"] for c in every]
    for c, text in zip(every, texts[5:] + texts[:5]):
        c["text"] = text


def recount(p):
    """One count no digit slip explains."""
    p["across"][1]["enums"] = {"4"}


def other(p):
    """The lists turned about: another grid's."""
    p["across"], p["down"] = p["down"][:-1], p["across"]


got, why = read()
check(f"the grid is the solution's ({why})", got and got["grid"] == held["grid"])
bare = ftp.without_footer(parsed)
check("the footer is dropped, no clue is",
      len(bare["down"]) == len(parsed["down"]) - 1 and bare["across"] == parsed["across"])
got, why = read(swap)
check(f"another puzzle's clues on the same grid give none ({why})", got is None and "letters" in why)
got, why = read(recount)
check(f"a count the grid does not hold gives none ({why})", got is None)
got, why = read(other)
check(f"another grid's clue list gives none ({why})", got is None)
sys.exit(1 if fails else 0)
