#!/usr/bin/env python3
# A fill's digits and symbols stand without a preamble naming them when crossings give each one twice
# (listener-3893: "SUBTRACT32AN" down a column, "3PIT" across it).
import _path  # puts tools/ on sys.path
import apply_solution
import puzzle_integrity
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
# listener-3507 E1STRB6, from EXIST and RIBS: its 6 is crossed, and its 1, for the I, is not.
beside = lambda whole, **kw: apply_solution.crossed_characters(PUZZLE, {**FILL, "1-across": "3P1T", **kw}, {"1-across": whole})
check("a lone 1 for an I takes nothing from a figure that is crossed", True, beside("THREEPIT") == {"3", "."})
check("none where the answer as clued has no I", True, not beside("THREEPAT"))
check("nor beside no crossed figure", True, not beside("APIT", **{"1-down": "AA.", "1-across": "AP1T"}))
hyphen = apply_solution.crossed_characters(PUZZLE, {"1-down": "ABC", "1-across": "A-BCD", "2-across": "CDEFG"})
check("punctuation in an answer whose letters fill the light is none", True, not hyphen)
check("a digit without a preamble, none", True, not apply_solution.crossed_characters({**PUZZLE, "preamble": ""}, FILL))
symbols = apply_solution.crossed_characters(
    {**PUZZLE, "preamble": ""}, {"1-down": "&AB", "1-across": "&PIT", "2-across": "BAUTO"})
check("a symbol both answers give needs no preamble", True, symbols == {"&"})

# listener-4248: an unclued 4468 whose figures are the number words of the answers that cross it.
ROW = {"preamble": "Two unclued grid entries identify the achiever.",
       "unclued": [{"cells": [{"x": x, "y": 0} for x in range(3)]}],
       "entries": [light(1, "down", 0, 0, 3), light(2, "down", 1, 0, 3), light(3, "down", 2, 0, 4)]}
ANSWERS = {"1-unclued": "446", "1-down": "4AM", "2-down": "4BY", "3-down": "6AIN"}
FROMS = {"1-down": "FOURAM", "2-down": "FOURBY", "3-down": "SIXAIN"}
check("figures an unclued light shares with answers that spell them", True,
      apply_solution.crossed_characters(ROW, ANSWERS, FROMS) == {"4", "6"})
for why, answers, froms in [
        ("no whole answer given", ANSWERS, {}),
        ("one answer with none", ANSWERS, {k: v for k, v in FROMS.items() if k != "2-down"}),
        ("a figure that is another number", {**ANSWERS, "1-unclued": "456", "2-down": "5BY"}, FROMS),
        ("a figure the crossing answer has not", {**ANSWERS, "1-unclued": "447"}, FROMS),
        ("a figure no answer crosses", {**ANSWERS, "3-down": "SIX"}, FROMS),
        ("a figure for the letter it looks like", {**ANSWERS, "1-unclued": "146", "1-down": "1AM"}, {**FROMS, "1-down": "IAM"}),
        ("the unclued light left out", {k: v for k, v in ANSWERS.items() if k != "1-unclued"}, FROMS)]:
    check(f"none with {why}", True, not apply_solution.crossed_characters(ROW, answers, froms))
for before, after, named in [("FOURFLUSH", "4FLUSH", True), ("UNDERWEIGHT", "UNDERW8", True), ("SEVENTEENHUNDER", "17HUNDER", True),
                             ("ONESEVEN", "17", True), ("OX", "0X", False), ("FOURFLUSH", "4FLASH", False), ("FLUSH", "FLUSH", False)]:
    check(f"{after} spells {before}: {named}", True, puzzle_integrity.figures_named(before, after) is named)

if fails:
    raise SystemExit(1)
