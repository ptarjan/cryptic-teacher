#!/usr/bin/env python3
# The middle square of each light holds the letter that labels its clue (Listener 3642), and the numbered squares spell a
# quotation (Listener 2376): one unclued light over them in number order.
import _path  # puts tools/ on sys.path
import copy
import sys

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

numbered = {"preamble": "When completed, the numbered squares spell out an appropriate quotation.", "squareLabels": [["3", "", "1"], ["", "2", ""]]}
light = ring_lights.quotation(numbered)
check("the numbered squares in number order", light and [(c["x"], c["y"]) for c in light["cells"]] == [(2, 0), (1, 1), (0, 0)])
check("not on a page that does not say so", ring_lights.quotation({**numbered, "preamble": "The numbered squares are left empty."}) is None)
check("not with a number left out", ring_lights.quotation({**numbered, "squareLabels": [["4", "", "1"], ["", "2", ""]]}) is None)

sys.exit(1 if fails else 0)
