#!/usr/bin/env python3
# Does a puzzle whose grid holds digits keep them everywhere a fill is judged, and
# does a puzzle without `digits: true` stay letters-only?
#
#     python3 tests/test_digit_fills.py
#
# Two shapes: a puzzle with no preamble whose answers are spelt with figures
# (127HOURS), and a 6x6 Playfair whose preamble implies them (COBALT60 entered
# as FK4PP9HY).
import sys

import _path  # puts tools/ on sys.path
import source_rows
import apply_solution
import puzzle_integrity
import annotation
from _check import got_want_below as same, fails


def entry(sol, direction="across", x=0, y=0, **kw):
    return {"number": 1, "direction": direction, "position": {"x": x, "y": y}, "length": len(sol),
            "clue": {"text": "Clue words here", "enumeration": str(len(sol))}, "solution": sol, **kw}


def puzzle(*entries, **kw):
    return {"id": "themed-1", "number": 1, "dimensions": {"cols": 9, "rows": 9}, "entries": list(entries), **kw}


# No preamble: the flag alone waives.
bare = puzzle(entry("127HOURS"), digits=True)
same("flag without preamble waives", source_rows.digits_waived(bare), True)
flags = []
puzzle_integrity.check_digits(bare, flags)
same("flag without preamble passes the check", flags, [])
same("as_held keeps figures", apply_solution.as_held(bare, "127 Hours"), "127HOURS")
same("held_letters keeps figures", source_rows.held_letters(bare, "127 Hours"), "127HOURS")
plain = puzzle(entry("HOURS"))
same("no flag: figures stripped", apply_solution.as_held(plain, "127 Hours"), "HOURS")
same("no flag: held_letters is letters", source_rows.held_letters(plain, "127 Hours"), "HOURS")
same("no flag: a digit solution is refused", source_rows.is_grid_answer("127HOURS", plain), False)
same("spacing counts a figure as a square", annotation.spaced("127HOURS", {
    "solution": "127HOURS", "clue": {"text": "c", "enumeration": "3,5"}}), "127 HOURS")

# A 6x6 Playfair implies figures; a 5x5 one does not.
six = {"preamble": "Encoded by a Playfair square. It will be seen that, in this case, the square must be 6×6."}
same("6x6 Playfair states digits", source_rows.digits_stated(six), True)
same("5x5 Playfair does not", source_rows.digits_stated({"preamble": "Encoded by a 5x5 Playfair square."}), False)
same("a preamble alone waives nothing", source_rows.digits_waived(six), False)

# The alteration check keeps the figures of both the answer and the entry.
for frm, entered in (("COBALT60", "FK4PP9HY"), ("REVOLTER", "LCXMP9CL")):
    e = entry(entered, alteration={"from": frm, "steps": [{"op": "substitution"}]})
    flags = []
    puzzle_integrity.check_alterations(puzzle(e, digits=True, **six), flags)
    same(f"{frm} to {entered} with the flag", flags, [])
    flags = []
    puzzle_integrity.check_alterations(puzzle(e, **six), flags)
    same(f"{frm} to {entered} without it", len(flags) == 1, True)


# Crossing figures agree, and a figure does not agree with a letter.
def crossed(down):
    p = puzzle(entry("4A"), entry(down, "down"), digits=True)
    return apply_solution.check_fill(p, {"1-across": "4A", "1-down": down})[2]


same("figures cross", crossed("4B"), [])
same("1 does not cross I", len(crossed("IB")), 1)

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
