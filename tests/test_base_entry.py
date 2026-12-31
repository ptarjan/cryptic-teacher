#!/usr/bin/env python3
"""Answers entered as numbers in the base of their row or column (tools/base_entry.py, the Listener book's "Alphanumerics II")."""
import sys

import _path  # puts tools/ on sys.path
import base_entry
import genius_puzzles
import puzzle_integrity
import source_rows
from _check import got_want_below as same, fails

SAYS = ("The numerical values of the answers are entered in the grid in the appropriate number base. Palindromic answers, and only "
        "palindromic answers, lead to palindromic grid entries. No grid entry has zero as its first digit.")
VALUES = dict(C=0, S=1, I=2, E=3, L=4, R=5, M=6, N=7, H=8, U=9, A=10, P=11)
STEP = [{"op": "inBase"}]


def entry(number, y, text, answer, entered):
    return {"number": number, "direction": "across", "position": {"x": 0, "y": y}, "length": len(entered), "clue": {"text": text},
            "solution": entered, **({"alteration": {"from": answer, "steps": STEP}} if answer else {})}


def page(rows=(9, 5, 12), says=SAYS, values=VALUES, digits=True, first=("Trap", "ENSNARE", "33220"), second=("Go under", "SEN", "41"),
         third=("Shovel", "PEEL", "290")):
    lights = [entry(n, n - 1, *light) for n, light in enumerate((first, second, third), 1)]
    return {"id": "x-1", "preamble": says, **({"digits": True} if digits else {}), "dimensions": {"rows": 3, "cols": 5},
            "numberBases": {"values": values, "across": list(rows), "down": [5, 8, 3, 6, 2], "words": "in the appropriate number base"},
            "entries": lights}


def altered(puzzle):
    flags = []
    puzzle_integrity.check_alterations(puzzle, flags)
    return [why for _, _, why in flags]


for number, base, want in ((1690, 12, "Y8X"), (1690, 11, "12X7"), (1690, 10, "1690"), (0, 7, "0"), (-3, 5, None)):
    same(f"{number} in base {base}", base_entry.written(number, base), want)
same("one word is the product of its letters", base_entry.worth("SEN", VALUES), {21})
same("two words are added wherever they may break", base_entry.worth("SEN", VALUES, 2), {1 + 21, 3 + 7})
same("a hyphen takes the second part off", base_entry.worth("PINUP", VALUES, "-") >= {11 * 2 * 7 - 9 * 11}, True)
same("a letter with no number", base_entry.worth("DOG", VALUES), set())
same("the page as solved", altered(page()), [])
same("a wrong figure is refused", altered(page(second=("Go under", "SEN", "43")))[-1], "2-across: step 1 'inBase' does not turn SEN into 43")
same("and the right number in another row's base", altered(page(second=("Go under", "SEN", "30"))), ["2-across: 30 is not SEN in base 5"])
same("two words need a clue that says two", altered(page(second=("Go under", "SEN", "42")))[0], "2-across: 42 is not SEN in base 5")
same("which this one does", altered(page(second=("Go under (3, two words)", "SEN", "42"))), [])
same("a palindrome from a word that is none", altered(page(second=("Go under", "SEN", "111"), rows=(9, 4, 12))),
     ["2-across: only one of SEN and 111 reads the same backwards"])
same("a light with no answer behind it", altered(page(second=("Go under", None, "41"))),
     ["2-across: 41 is no word, and no `alteration` says which answer it is the number of"])
same("two rows of one base", altered(page(rows=(9, 9, 12))), ["numberBases: `across` is not a base of its own for each of the 3 lines"])
same("a row with no base", altered(page(rows=(9, 5))), ["numberBases: `across` is not a base of its own for each of the 3 lines"])
same("two letters of one number", altered(page(values={**VALUES, "C": 1}))[0],
     "numberBases: `values` does not give each letter a number of its own, from 0 up")
same("a page that does not say its squares hold figures", "numberBases: the squares hold figures, so the puzzle files `digits: true`" in altered(page(digits=False)),
     True)
same("a preamble that says nothing of bases", altered(page(says="Enter the answers in the appropriate number base."))[0],
     "numberBases: the preamble does not have the answers entered in a number base")
LISTENER = ("The numerical values of the solutions are to be entered in the diagram in the appropriate number base. Palindromic solutions, and only "
            "palindromic solutions, lead to palindromic diagram entries, and no diagram entry has zero as its first digit.")
same("the Listener's own words for the rule", altered(page(says=LISTENER)), [])
same("and its rule of palindromes", altered(page(says=LISTENER, second=("Go under", "SEN", "111"), rows=(9, 4, 12))),
     ["2-across: only one of SEN and 111 reads the same backwards"])
same("and of a zero first", [bool(p.search(LISTENER)) for p in (base_entry.PALINDROMES, base_entry.NO_ZERO_FIRST)], [True, True])
same("a fill's step is found", genius_puzzles.steps_for("ENSNARE", "33220", puzzle_integrity.fill_ops(page(), "1-across"),
                                                         ops=puzzle_integrity.alteration_ops(page())), STEP)
same("the preamble says squares hold figures, so a fill may set `digits`", source_rows.digits_stated(page(digits=False)), True)
plain = {k: v for k, v in page().items() if k != "numberBases"}
same("a page that files no bases has no such step", "inBase" in puzzle_integrity.fill_ops(plain, "1-across"), False)

sys.exit(1 if fails else 0)
