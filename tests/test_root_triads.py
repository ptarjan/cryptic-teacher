#!/usr/bin/env python3
"""Clue lines that are triads of the lights' numbers, the roots of two adding to the root of the third (tools/root_triads.py)."""
import sys

import _path  # puts tools/ on sys.path
from _check import plain as check, fails

import root_triads as R
import puzzle_integrity
import source_rows

SAID = ("The clues are all triads α, β, γ such that ✓ α + ✓ β = ✓ γ. α* denotes the reverse of α. None of the numbers A, B, C . . "
        "a, b, c . . . starts with a zero nor does its reverse if it appears in the clues. Where a number and its reverse are both in the "
        "clues, the number is not a palindrome. Capital letters refer to across lights and small ones to down lights. It might prove "
        "helpful to know that C* is a perfect square. The number X in the last clue is not in the grid. Solvers should complete the grid "
        "and find X.")


def light(number, label, y, solution):
    return {"number": number, "label": label, "direction": "across", "position": {"x": 0, "y": y}, "length": len(solution),
            "clue": {"lines": []}, "solution": solution}


def puzzle(a="18", b="32", c="61", clue="A, B, 2A + B - 31 + C", last="A, B, X", x="98"):
    """√18 + √32 = √98, and C* = 16. 2 x 18 + 32 - 31 + 61 = 98."""
    return {"id": "listener-1", "numeric": True, "preamble": SAID, "looseClues": True, "dimensions": {"cols": 2, "rows": 3},
            "entries": [light(1, "A", 0, a), light(2, "B", 1, b), light(3, "C", 2, c)],
            "offGrid": [{"noAnswer": True, "clue": {"text": clue}},
                        {"notEntered": True, "clue": {"text": last}, **({"solution": x} if x else {})}]}


GOOD = "A, B, 2A + B - 31 + C"
held = {(x, y): ch for y, row in enumerate(("18", "32", "61")) for x, ch in enumerate(row)}

check("the last line's number is worked out", R.answers(puzzle(clue=GOOD), held) == ({"2-offgrid": "98"}, None))
check("a page whose triads are true has no fault", R.faults(puzzle(clue=GOOD)) == [])
check("a page with no answer to the last line yet has none", R.faults(puzzle(clue=GOOD, x=None)) == [])
check("a wrong number in no light is told", any("comes to 98" in f for f in R.faults(puzzle(clue=GOOD, x="89"))))
check("a line that is no triad is told", any("which is no triad" in f for f in R.faults(puzzle(clue="A, B, C"))))
check("a line of two terms is told", any("is no triad" in f for f in R.faults(puzzle(clue="A, B"))))
check("two numbers with no third are told", any("no whole number" in f for f in R.faults(puzzle(clue=GOOD, last="A, C, X"))))
check("a letter in no light is no number of a whole triad", any("is in no light" in f for f in R.faults(puzzle(clue="A, B, Z"))))
check("the number to find is a letter in no light", any("no letter that is in no light" in f for f in R.faults(puzzle(clue=GOOD, last="A, B, C"))))
check("an unsolved page is not tried", R.faults({**puzzle(), "entries": [{**e, "solution": None} for e in puzzle()["entries"]]}) == [])
check("a page that does not say its clues are triads is not tried", R.faults({**puzzle(clue="A, B, C"), "preamble": "All are numbers."}) == [])
check("a root sign is a root sign too", R.lines({**puzzle(), "preamble": SAID.replace("✓ ", "√")}) == R.lines(puzzle()) != {})

SLIP = puzzle(clue="A, B, 2A + B - 37 + C")
NOTE = "The paper printed a wrong number in clue 1: \u201c2A + B - 37 + C\u201d should read \u201c2A + B - 31 + C\u201d."
check("a term the paper misprinted is held as printed with no note of it", any("which is no triad" in f for f in R.faults(SLIP)))
check("and is read as the page's own note quotes it", R.faults({**SLIP, "paperErrorNote": NOTE}) == [])
check("a note of another term mends nothing", any("which is no triad" in f for f in R.faults({**SLIP, "paperErrorNote": NOTE.replace("37", "38")})))

check("letters side by side multiply, and a star turns the one before it", R.value("AB*", {"A": "18", "B": "32"}) == 18 * 23)
check("a figure multiplies", R.value("A - 2b + C", {"A": "50", "b": "12", "C": "7"}) == 33)
check("roots add in whole numbers", R.joins(18, 32, 98) and not R.joins(98, 32, 18) and not R.joins(0, 4, 4))
check("a third is whole or none", R.third(18, 32) == 98 and R.third(2, 3) is None)

NUMBERS = {"A": "18", "B": "320", "C": "61", "D": "161"}
check("a reverse in the clues starts with no zero", any("B* is the reverse" in f for f in R.broken(SAID, ["B*"], NUMBERS)))
check("a last zero stands where the clues have no reverse", R.broken(SAID, ["B"], NUMBERS) == [])
check("a number with its reverse is no palindrome", any("palindrome" in f for f in R.broken(SAID, ["D", "D*"], NUMBERS)))
check("a palindrome stands where only its reverse is there", R.broken(SAID, ["D*"], NUMBERS) == [])
check("the square is held", any("no perfect square" in f for f in R.broken(SAID, [], {"C": "16"})) and R.broken(SAID, [], {"C": "61"}) == [])
check("a first zero is told", any("starts with a zero" in f for f in R.broken(SAID, [], {"A": "08"})))

check("such a preamble says every entry is a number", source_rows.numbers_stated({"preamble": SAID}))
check("numbers of other things do not", not source_rows.numbers_stated({"preamble": "None of the numbers in the clues starts with a zero."}))
check("the last clue's number goes in no light", bool(puzzle_integrity.NOT_ENTERED.search(SAID)))
check("a number that is in the grid does", not puzzle_integrity.NOT_ENTERED.search("The number X in the last clue is in the grid."))

sys.exit(1 if fails else 0)
