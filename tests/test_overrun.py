#!/usr/bin/env python3
"""An answer that overruns its light and bends on at 45 degrees (Listener 3860) may be entered from the light's far end: the
fill's own grid has to show it going on from there. The grid is made up."""
import _path  # puts tools/ on sys.path
import apply_solution
from _check import want_got_args as check, fails

SAID = "These answers fit in unclued spaces but overrun — the remainder bending at 45 degrees, until a black hole swallows the last few letters."


def light(number, direction, x, y, length):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": length, "clue": {"text": "A clue"}}


# . . T R A P     PARTICLE goes in from the right as TRAP and on, down to the left, through I and C
# S I L V E R
# C A S T L E
P = {"id": "made-1", "preamble": SAID, "dimensions": {"cols": 6, "rows": 3},
     "entries": [light(1, "across", 2, 0, 4), light(2, "across", 0, 1, 6), light(3, "across", 0, 2, 6)]}
FILL = {"1-across": "TRAP", "2-across": "SILVER", "3-across": "CASTLE"}


def made(frm="PARTICLE", via=None, puzzle=P, second="SILVER"):
    raw = {"1-across": {"via": via}} if via else {}
    out, why = apply_solution.fill_alterations(puzzle, raw, {**FILL, "2-across": second}, {"1-across": frm})
    return why or [(s["op"], s.get("gives")) for s in out["1-across"]["steps"]]


def refused(name, got, says="no alteration turns"):
    check(f"refused: {name}", True, any(says in str(w) for w in got) or got)


TWO = [("deletion", "PART"), ("reversal", None)]
check("entered from the far end: cut, then reversed", TWO, made())
check("the same with the word between given", TWO, made(via=["PART"]))
check("from its own first square it is only cut", [("deletion", None)], made("TRAPEZE"))
refused("its next letter does not stand aslant of the first square", made(second="SALVER"))
refused("another answer that begins alike", made("PARTNER"))
refused("a word whose first letters are not the light's backwards", made("PARSON"))
refused("a preamble that has no answer overrun", made(puzzle={**P, "preamble": "A black hole swallows the last few letters."}))
refused("one that has them overrun and says no slant", made(puzzle={**P, "preamble": "These answers overrun their spaces."}))
refused("the word between given, and nothing beyond the light", made(via=["PART"], second="SALVER"), "not state for an answer")

if fails:
    raise SystemExit(len(fails))
print("all overrun checks passed")
