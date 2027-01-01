#!/usr/bin/env python3
"""A match point by point (`openGrid` way `games`), in the words of Listener 2906: each answer's letters are cut between the rows and the
columns, and a wrong letter, count, order or preamble is refused. Run: python3 tests/test_tennis_points.py"""
import copy
import sys

import _path  # puts tools/ on sys.path
import tennis_points
from _check import fails
from _check import want_got_args as check

SAYS = ("The 4 across squares working left to right, row by row, from top to bottom show the 4 points won by A in correct order, and similarly the 4 "
        "down squares working top to bottom, column by column, from left to right show the points won by B in correct order. Each clue "
        "represents one game and each letter of the answer represents in correct order one point.")


def page(rows, *words):
    return {"dimensions": {"cols": 2, "rows": 2}, "preamble": SAYS, "openGrid": {"way": "games"},
            "entries": [{"position": {"x": 0, "y": y}, "length": 2, "solution": row} for y, row in enumerate(rows)],
            "offGrid": [{"label": str(k), "clue": {"text": "A clue", "enumeration": str(len(w))}, "solution": w} for k, w in enumerate(words, 1)]}


# the rows read T O N E and the columns T N O E: TOT is A, A, B and NNOEE is A, B, B, A, B
GOOD = page(("TO", "NE"), "TOT", "NNOEE")
check("the answers fill the rows and the columns", [], tennis_points.faults(GOOD))
check("a wrong letter is no point of either", "clue 2", tennis_points.faults(page(("TO", "NE"), "TOT", "NNAEE"))[0][16:22])
check("a game out of turn is refused", "clue 1", tennis_points.faults(page(("TO", "NE"), "NNOEE", "TOT"))[0][16:22])
check("the counts fill the squares twice", True, "come to 7" in tennis_points.faults(page(("TO", "NE"), "TOT", "NNOE"))[0])
odd = copy.deepcopy(GOOD)
odd["offGrid"][1]["label"] = "3"
check("the clues are numbered in the order of play", True, "not numbered" in tennis_points.faults(odd)[0])
check("the preamble has to say so", True, "preamble" in tennis_points.faults({**GOOD, "preamble": "A match."})[0])
unsolved = copy.deepcopy(GOOD)
for line in (*unsolved["entries"], *unsolved["offGrid"]):
    line["solution"] = None
check("an unsolved page passes", [], tennis_points.faults(unsolved))

sys.exit(1 if fails else 0)
