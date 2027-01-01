#!/usr/bin/env python3
# The middle square of each light holds the letter that labels its clue (Listener 3642), and the numbered squares spell a
# quotation (Listener 2376): one unclued light over them in number order.
import _path  # puts tools/ on sys.path
import copy
import sys

import puzzle_integrity
import ring_lights
from _check import fails, quiet as check

SAYS = ("The letter used to label each clue appears somewhere in its nine-letter answer. This letter should be placed in the "
        "isolated box at the centre of a 3 by 3 square.")
RING = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1), (1, 1)]


def page(says=SAYS, **rule):
    return {"preamble": says, "startHidden": {"squares": "light", "centre": "any", "centreIs": "label", **rule},
            "dimensions": {"cols": 3, "rows": 3}, "offGrid": [{"label": "B", "clue": {"text": "b"}}, {"label": "E", "clue": {"text": "e"}}],
            "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 9,
                         "cells": [{"x": x, "y": y} for x, y in RING], "clue": {"lines": []}}]}


laid = page()
held, why = ring_lights.labelled(laid, {"1-across": RING}, {"1-across": 2})
check("the clue's label is in the middle", (held, why) == ({(1, 1): "E"}, []))
check("no clue line, no letter", ring_lights.labelled(laid, {"1-across": RING}, {})[1] != [])
check("a line the page lacks", ring_lights.labelled(laid, {"1-across": RING}, {"1-across": 3})[1] != [])
check("no grid puts a letter the word lacks there", ring_lights.turn(page(), {"1-across": "ACDFGHIJK"}, {"1-across": 2}) != [])
check("an unsolved page is right", ring_lights.spell_faults(page()) == [])
check("only where the preamble says so", ring_lights.spell_faults(page("Each answer goes round a square.")) != [])
check("only beside a centre of any letter", ring_lights.spell_faults(page(centre="first")) != [])

solved = copy.deepcopy(laid)
solved["entries"][0]["solution"] = "ABCDFGHIE"
solved["entries"][0]["clue"]["lines"] = [2]
check("a solved light with its clue's label", ring_lights.spell_faults(solved) == [])
solved["entries"][0]["clue"]["lines"] = [1]
check("a solved light with another clue's label", ring_lights.spell_faults(solved) != [])

# A page that prints no numbers counts its rings by where they stand unsolved: solved, two may start in one square (Listener 3642)
def pair(**change):
    """Two rings side by side, squares 0-2 and 1-3 of four columns, solved: both answers start at (2, 0)."""
    halves = []
    for number, left, at, line in ((1, 0, 2, 2), (2, 1, 1, 1)):
        ring = [(x + left, y) for x, y in [*RING[at:8], *RING[:at], RING[8]]]
        halves.append({"number": number, "direction": "across", "position": {"x": ring[0][0], "y": ring[0][1]}, "length": 9,
                       "cells": [{"x": x, "y": y} for x, y in ring], "clue": {"lines": [line]}})
    grid = {(x, y): ch for y, row in enumerate(("ACDF", "GEBH", "IJKL")) for x, ch in enumerate(row)}
    for e in halves:
        e["solution"] = "".join(grid[c["x"], c["y"]] for c in e["cells"])
    return {**page(), "id": "listener-1", "noNumbers": True, "lightPaths": "line", "dimensions": {"cols": 4, "rows": 3}, "entries": halves, **change}


def said(puzzle):
    flags = []
    puzzle_integrity.check_paths(puzzle, flags)
    return [why for *_, why in flags]


both = pair()
check("two solved rings start in one square", both["entries"][0]["position"] == both["entries"][1]["position"] == {"x": 2, "y": 0})
check("and keep the numbers of where they stood", said(both) == [] and [ring_lights.stands(both, e) for e in both["entries"]] == [(0, 0), (1, 0)])
turned = copy.deepcopy(both)
turned["entries"][0]["number"], turned["entries"][1]["number"] = 2, 1
check("their numbers the other way round are refused", any("reading order" in why for why in said(turned)))
turned["entries"][0]["number"] = turned["entries"][1]["number"] = 1
check("so is one number for both, though they start together", any("reading order" in why for why in said(turned)))
torn = copy.deepcopy(both)
cells = torn["entries"][0]["cells"]
cells[2], cells[5] = cells[5], cells[2]
check("a ring whose squares do not go round is refused on a page with no numbers", any("do not go once round" in why for why in said(torn)))
swapped = copy.deepcopy(both)
swapped["entries"][0]["clue"], swapped["entries"][1]["clue"] = swapped["entries"][1]["clue"], swapped["entries"][0]["clue"]
check("and so is a centre that is not its clue's label", any("its clue's label is" in why for why in said(swapped)))
plain = copy.deepcopy(both)
del plain["startHidden"]
check("lights that hide no start are still counted by their first squares", any("reading order" in why for why in said(plain)))

numbered = {"preamble": "When completed, the numbered squares spell out an appropriate quotation.", "squareLabels": [["3", "", "1"], ["", "2", ""]]}
light = ring_lights.quotation(numbered)
check("the numbered squares in number order", light and [(c["x"], c["y"]) for c in light["cells"]] == [(2, 0), (1, 1), (0, 0)])
check("not on a page that does not say so", ring_lights.quotation({**numbered, "preamble": "The numbered squares are left empty."}) is None)
check("not with a number left out", ring_lights.quotation({**numbered, "squareLabels": [["4", "", "1"], ["", "2", ""]]}) is None)

sys.exit(1 if fails else 0)
