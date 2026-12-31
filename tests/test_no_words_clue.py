#!/usr/bin/env python3
"""A light whose clue gives no words to work (preamble_grants.pointed_at): a pointer, or a length alone, in a themed
puzzle (listener-3609's "(four words)" and eight "See 2 down"). Its hint is definedByPreamble and a definitionFit,
with no wordplay; a clue with words of its own is held to every check.

    python3 tests/test_no_words_clue.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import apply_annotations
import preamble_grants as pg
import validate_annotations as va
from _check import indented as check, fails


def entry(number, text, solution="ROSE", direction="across", **clue):
    return {"number": number, "direction": direction, "position": {"x": 0, "y": number - 1}, "length": len(solution),
            "clue": {"text": text, **clue}, "solution": solution}


entries = [entry(1, "(four words)", "THEME", "down"), entry(2, "See 1 down"), entry(3, "Flower got up"),
           entry(4, "See 3"), entry(5, "(4)"), entry(6, "", enumeration="4"), entry(7, "", missing=True, enumeration="4"),
           entry(8, ""), entry(9, "See preamble")]
themed = {"id": "listener-1", "themeClue": "1-down", "entries": entries}
plain = {"id": "listener-1", "entries": entries}


def pointed(puzzle):
    return [e["number"] for e in entries if pg.pointed_at(puzzle, e)]


check('a length alone, and "See N" at the theme light, give no words', pointed(themed) == [1, 2, 5, 6])
check("none of them in a puzzle with no theme and no preamble", pointed(plain) == [])
check('a preamble adds its own pointer, and "See N" at a light that prints its length alone',
      pointed(dict(plain, preamble="The theme is a plant.")) == [1, 2, 5, 6, 9])
check("the clue's text alone says as much", all(pg.no_words(t) for t in ("(four words)", "See 1 down", "See preamble"))
      and not any(pg.no_words(t) for t in ("Flower got up (4)", "See red", "", None)))


def errors(puzzle, number, ann):
    one = dict(puzzle, entries=[dict(e, annotation=ann) if e["number"] == number else e for e in puzzle["entries"]])
    found = [m for m in va.validate_puzzle(one)[1] if m.startswith(f"{number}A:")]   # the fake grid's own faults are not asked
    print(f"    {number}A: {found}")
    return found


def missing(found):
    return [m for m in found if "missing annotation field" in m]


hint = {"definedByPreamble": True, "explanation": {"definitionFit": "Rose is a garden flower, one of the plants the theme light names."}}
check('the bare hint passes on a "See N" at the theme light', errors(themed, 2, hint) == [])
check("and on the light that prints its length alone", errors(themed, 5, hint) == [])
check("a clue with words of its own still owes its wordplay", any("'type'" in m for m in missing(errors(themed, 3, hint))))
check('as does a "See N" at a clue with words', any("'type'" in m for m in missing(errors(themed, 4, hint))))
refusal = missing(errors(themed, 2, {"explanation": hint["explanation"]}))
check("a hint of such a clue in another form is told the form", refusal and all(pg.POINTER_HOW in m for m in refusal))

row = {"def": None, "wp": None, "notes": {}, "definitionFit": "x"}
mend = apply_annotations.add_pointer_flag
check("a row with no def and no wp is given the flag it left off",
      mend(row, themed, entries[1]) == dict(row, definedByPreamble=True))
check("a clue with words is not", mend(row, themed, entries[2]) is row)
check("nor a row that gives wordplay", "definedByPreamble" not in mend(dict(row, wp="ROSE"), themed, entries[1]))
check("nor a stored stub with nothing of the model's shape", mend({"features": {}}, themed, entries[1]) == {"features": {}})

sys.exit(1 if fails else 0)
