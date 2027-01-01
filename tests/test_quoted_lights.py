#!/usr/bin/env python3
"""Quotations whose poets are the down lights and whose missing words are the across ones (`quotedLights`, Listener 705).
Run: python3 tests/test_quoted_lights.py"""
import copy
import sys

import _path  # puts tools/ on sys.path
import lettered
import quoted_lights
from _check import fails
from _check import want_got_args as check

SAYS = ("The down clues, indicated by letters of the alphabet, require as answer the name of the poet from whom the quotation is taken ; "
        "the numbered clues require the missing words.")
LABELS = [["A 1", "", "B"], ["2", "", ""], ["3", "", ""]]
LIGHTS = {(1, "across"): [(0, 0), (0, 1), (0, 2)], (2, "across"): [(1, 0), (1, 1), (1, 2)], (3, "across"): [(2, 0), (2, 1), (2, 2)],
          (1, "down"): [(0, 0), (1, 0), (2, 0)], (4, "down"): [(0, 2), (1, 2), (2, 2)], (5, "down"): [(0, 1), (1, 1)]}


def built(*lines):
    lines = [{"label": name, "clue": {"text": text}} for name, text in lines]
    return quoted_lights.puzzle_of({}, LIGHTS, LABELS, lettered.numbers(LABELS), lines, SAYS)


PAGE, why = built(("A.-B.", "The 1 that 3s"), ("b", "No 2, no 1"))
check("the page is built", None, why)
check("a light's clue is the quotations that name it", {"1": [1, 2], "2": [2], "3": [1], "A": [1], "B": [1, 2]},
      {quoted_lights.name_of(e): e["clue"]["lines"] for e in PAGE["entries"]})
check("a run of two with no name is no light", [{"x": 1, "y": 0, "direction": "down"}], PAGE["unnumberedRuns"])
check("a light that no quotation names is refused", "no quotation names the light 2", built(("A.-B.", "The 1 that 3s"))[1])
check("a name that no light has is refused", True, "no light has that name" in built(("A.-B.", "The 1 that 3s"), ("b", "No 2, no 9"))[1])
odd = copy.deepcopy(PAGE)
odd["entries"][0]["clue"]["lines"] = [1]
check("a line left out of a light's clue is refused", 1, len(quoted_lights.faults(odd)))
check("without the words there is no such page", 1, len(quoted_lights.faults({**PAGE, "preamble": "Quotations."})))
check("the letter is the down light's and the number the across one's", ("A", None),
      (lettered.name_of(LABELS, 0, 0, "down"), lettered.name_of(LABELS, 0, 0, "across")))
check("a page that prints no letter with a number reads as before", "B", lettered.name_of([["A", "B"], ["1", ""]], 0, 1, "across"))

sys.exit(1 if fails else 0)
