#!/usr/bin/env python3
"""Points of the compass entered as arrows, North at the top across and at the right down (tools/arrow_squares.py, Listener 1114): one
arrow is another letter in each direction, so every crossed one is a full square, and the whole answers prove which they are."""
import copy
import sys

import _path  # puts tools/ on sys.path
import arrow_squares
import full_squares
from _check import got_want_below as same, fails

SAYS = ("Wherever one of the letters N, S, E, W, or one of the pairs NE, SE, SW, NW, should occur in a light, it is to be represented by an arrow "
        "pointing in the appropriate direction, North lying, for the lights across or back, at the top of the puzzle, and for those down or up, at "
        "the right-hand side.")


def light(number, direction, x, y, length):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": length, "clue": {"text": "Some words"}}


PAGE = {"id": "listener-99999", "preamble": SAYS, "preambleGrants": [{"grants": ["fullSquares"], "words": "represented by an arrow"}],
        "fullSquares": [], "dimensions": {"cols": 3, "rows": 3},
        "entries": [light(1, "across", 0, 0, 2), light(3, "across", 0, 2, 3), light(1, "down", 0, 0, 3), light(2, "down", 1, 1, 2)]}
LAID = {"1-across": ["SE", "A"], "3-across": ["T", "W", "O"], "1-down": ["NE", "A", "T"], "2-down": ["I", "S"]}


def found(**changed):
    return full_squares.worked_out(PAGE, {**LAID, **{k.replace("_", "-"): v for k, v in changed.items()}}, set(LAID))


same("the words are read", (arrow_squares.stated(PAGE), arrow_squares.stated({"preamble": "An arrow shows where each light begins."})), (True, False))
same("across letters as a down light reads them", [arrow_squares.seen("1-across", p) for p in ("N", "E", "S", "W", "NE", "SE", "SW", "NW", "A")],
     ["W", "N", "E", "S", "NW", "NE", "SE", "SW", "A"])
same("the squares follow from the answers", found(), ([{"x": 0, "y": 0, "holds": "SENE"}, {"x": 1, "y": 2, "holds": "WS"}], None))
same("another arrow is a wrong answer", found(**{"2_down": ["I", "N"]})[1][:55], "cell (1, 2) takes N from 2-down and W from 3-across, wh")
same("one letter both ways is no arrow", bool(found(**{"3_across": ["T", "S", "O"]})[1]), True)
same("a plain letter still has to agree", bool(found(**{"3_across": ["P", "W", "O"]})[1]), True)
same("a square takes no other two letters", found(**{"1_across": ["S", "EA"]})[1], "1-across is cut S/EA, and a square takes one letter or one of the "
     "pairs NE, SE, SW, NW")
same("a last letter is cut one way", arrow_squares.cuts("ON", 2), [["O", "N"]])
loose = {**PAGE, "entries": [light(1, "across", 0, 0, 3)]}
same("a cut that nothing settles is not proved", arrow_squares.unproved(loose, {"1-across": ["NE", "S", "E"]}),
     "the crossings let the answers be cut in more ways than one, at cells [(0, 0), (1, 0), (2, 0)]")

# The filed puzzle is held to the same.
filed = copy.deepcopy(PAGE)
filed["fullSquares"] = found()[0]
for e in filed["entries"]:
    got = LAID[f"{e['number']}-{e['direction']}"]
    e.update({"solution": "".join(got), **({"split": "/".join(got)} if any(len(p) > 1 for p in got) else {})})
same("a filed page that agrees", full_squares.problems(filed), [])
filed["entries"][3]["solution"] = "IE"
filed["fullSquares"][1]["holds"] = "WE"
same("squares filed by hand that are not one arrow", any("not one arrow" in why for why in full_squares.problems(filed)), True)
same("the packet says how to answer", (len(arrow_squares.told(PAGE)), arrow_squares.told({})), (2, []))
sys.exit(1 if fails else 0)
