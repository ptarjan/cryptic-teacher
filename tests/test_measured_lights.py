#!/usr/bin/env python3
# Lights named by the letter of their first square and their length, "B2" and "B3" (tools/lettered.py `measured`): several of one letter may lie
# along each other with no bar to end them, and each has to be as long, start where and run as its name says.
#
#     python3 tests/test_measured_lights.py
import copy
import sys

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import apply_solution
import puzzle_integrity as pi


def light(number, label, x, y):
    return {"number": number, "direction": "across" if label[0].isupper() else "down", "position": {"x": x, "y": y}, "length": int(label[1:]),
            "label": label, "clue": {"text": "A sum"}, "solution": None}


#: A 3x3 square: A2 and A3 start in one square, and so do a2 and a3.
PUZZLE = {"id": "measured-1", "dimensions": {"cols": 3, "rows": 3}, "numeric": True, "lightPaths": "line",
          "squareLabels": [["A a", "b", ""], ["B", "", ""], ["C", "", ""]], "entries": [light(n, *at) for n, at in enumerate(
              (("A2", 0, 0), ("A3", 0, 0), ("B3", 0, 1), ("C2", 0, 2), ("a2", 0, 0), ("a3", 0, 0), ("b3", 1, 0)), 1)]}
FILL = {"1-across": "12", "2-across": "123", "3-across": "456", "4-across": "78", "5-down": "14", "6-down": "147", "7-down": "258"}


def faults(puzzle):
    flags = []
    pi.check_paths(puzzle, flags)
    pi.check_grid(puzzle, flags)
    return [why for *_, why in flags]


check("a page of such lights passes", faults(PUZZLE) == [], faults(PUZZLE))
check("a fill agrees where they lie along each other", apply_solution.check_fill(PUZZLE, FILL)[2] == [])
check("and one that does not is refused", any("disagree" in why for why in apply_solution.check_fill(PUZZLE, {**FILL, "1-across": "13"})[2]))


def refuses(what, needle, mutate):
    p = copy.deepcopy(PUZZLE)
    mutate(p)
    check(f"refuses {what}", any(needle in why for why in faults(p)), faults(p))


refuses("a light of another length", "B3: it has 2 squares", lambda p: p["entries"][2].update(length=2))
refuses("a letter printed elsewhere", "D is not printed", lambda p: p["entries"][2].update(label="D3"))
refuses("a capital for a light down", "a capital is for a light across", lambda p: p["entries"][6].update(label="A3", direction="down", position={"x": 0, "y": 0}))
refuses("two lights of one name", "two entries have one label", lambda p: p["entries"][1].update(label="A2", length=2))
refuses("lights along each other that no name tells apart", "2 across lights share it", lambda p: [e.update(label=e["label"][0]) for e in p["entries"]])

sys.exit(1 if fails else 0)
