#!/usr/bin/env python3
# Lights that go round their numbers from a square nobody printed (`startHidden`): the path check takes them, refuses a
# wrong copy, and ring_lights.turn() finds each start from the whole fill.
#
#     python3 tests/test_ring_lights.py
import copy
import os
import sys

from _check import detailed_below as check, fails

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import puzzle_integrity as pi
import ring_lights


def light(number, x, y):
    cells = [{"x": u, "y": v} for u, v in ring_lights.ring(x, y)]
    return {"number": number, "direction": "across", "position": dict(cells[0]), "length": 8, "cells": cells,
            "clue": {"text": "A clue"}, "solution": None}


# 2 is to the right of 1 and 3 below it; each shares three squares with it.
RINGS = {"id": "azed-1", "dimensions": {"cols": 5, "rows": 5}, "lightPaths": "line", "startHidden": True,
         "squareLabels": [[""] * 5, ["", "1", "", "2", ""], [""] * 5, ["", "3", "", "", ""], [""] * 5],
         "entries": [light(1, 1, 1), light(2, 3, 1), light(3, 1, 3)]}
FILL = {"1-across": "FGHABCDE", "2-across": "EDCPQRST", "3-across": "GFEUVWXY"}


def faults(puzzle):
    flags = []
    pi.check_paths(puzzle, flags)
    return [str(f) for f in flags]


def refuses(name, says, change):
    puzzle = copy.deepcopy(RINGS)
    change(puzzle)
    found = faults(puzzle)
    check(f"refused: {name}", any(says in f for f in found), found)


def later_start(puzzle):
    e = puzzle["entries"][0]
    e["cells"] = e["cells"][3:] + e["cells"][:3]
    e["position"] = dict(e["cells"][0])


def out_of_turn(puzzle):
    e = puzzle["entries"][1]
    e["cells"][1], e["cells"][2] = e["cells"][2], e["cells"][1]
    e["solution"] = "ABCDEFGH"


check("unsolved rings pass", faults(RINGS) == [], faults(RINGS))
refuses("solved rings from another square, with no flag", "is not printed at its first square",
        lambda p: p.pop("startHidden"))
refuses("the flag with no line paths", "startHidden goes with", lambda p: p.pop("lightPaths"))
refuses("an unsolved light that says where it starts", "clockwise from the top left", later_start)
refuses("a ring round another number", "do not go once round", lambda p: p["entries"][0].update(number=2))
refuses("squares out of turn", "do not go once round", out_of_turn)

puzzle = copy.deepcopy(RINGS)
check("the fill turns each light one way", ring_lights.turn(puzzle, FILL) == [])
for e in puzzle["entries"]:
    e["solution"] = FILL[f"{e['number']}-across"]
first = [(e["position"]["x"], e["position"]["y"]) for e in puzzle["entries"]]
check("each starts where its answer does", first == [(1, 2), (2, 2), (0, 2)], first)
check("solved rings pass", faults(puzzle) == [], faults(puzzle))

puzzle = copy.deepcopy(RINGS)
for name, change, says in (("a fill that crosses nowhere", {"2-across": "UVWXYZUV"}, "no way of turning"),
                           ("a fill that fits many ways", dict.fromkeys(FILL, "AAAAAAAA"), "more ways than one"),
                           ("part of a fill", {"2-across": ""}, "2-across: no answer")):
    why = ring_lights.turn(puzzle, {**FILL, **change})
    check(f"refused: {name}", any(says in w for w in why) and puzzle == RINGS, why)

sys.exit(1 if fails else 0)
