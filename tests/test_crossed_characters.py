#!/usr/bin/env python3
# A fill's digits and symbols stand without a preamble naming them when crossings give each one twice
# (listener-3893: "SUBTRACT32AN" down a column, "3PIT" across it).
import _path  # puts tools/ on sys.path
import apply_solution
from _check import want_any_got as check, fails


def light(number, direction, x, y, length):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": length}


PUZZLE = {"preamble": "Carry out the instructions appearing in the unclued columns.",
          "entries": [light(1, "down", 0, 0, 3), light(1, "across", 0, 0, 4), light(2, "across", 0, 2, 5)]}
FILL = {"1-down": "3A.", "1-across": "3PIT", "2-across": ".AUTO"}
found = apply_solution.crossed_characters(PUZZLE, FILL)
check("a digit and a symbol given by both crossing answers", True, found == {"3", "."})
lone = apply_solution.crossed_characters(PUZZLE, {**FILL, "2-across": ".AUT1"})
check("one given by a single answer is a slip", True, not lone)
hyphen = apply_solution.crossed_characters(PUZZLE, {"1-down": "ABC", "1-across": "A-BCD", "2-across": "CDEFG"})
check("punctuation in an answer whose letters fill the light is none", True, not hyphen)
check("a digit without a preamble, none", True, not apply_solution.crossed_characters({**PUZZLE, "preamble": ""}, FILL))
symbols = apply_solution.crossed_characters(
    {**PUZZLE, "preamble": ""}, {"1-down": "&AB", "1-across": "&PIT", "2-across": "BAUTO"})
check("a symbol both answers give needs no preamble", True, symbols == {"&"})

if fails:
    raise SystemExit(1)
