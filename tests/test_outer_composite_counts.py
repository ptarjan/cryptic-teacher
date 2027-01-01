#!/usr/bin/env python3
"""A clue that counts an outer word and then the composite word entered, "(7,9)", is as long as the second, where the
preamble says so (Listener 1832)."""
import _path  # puts tools/ on sys.path
import sys

from _check import fails, quiet as check
import groups
import source_rows

SAID = ("The numerals in parenthesis after each clue respectively relate to the number of letters in the relevant "
        "\u2018 outer \u2019 and \u2018 composite \u2019 words.")
line = {"label": "A", "clue": {"text": "One who's first a proper mischievous goddess is next", "enumeration": "7,9"}}
puzzle = {"id": "x", "preamble": SAID, "offGrid": [line]}

check("the second number is the entry's length", source_rows.meant_count(puzzle, "1-offgrid", "7,9") == "9")
check("the line counts the composite word alone", groups.off_grid_count(puzzle, "1-offgrid") == 9)
check("with no such sentence the two numbers are two words of one answer",
      groups.off_grid_count({**puzzle, "preamble": "Clues are normal."}, "1-offgrid") == 16)
check("a composite word is the longer of the two", source_rows.meant_count(puzzle, "1-offgrid", "9,7") is None)
check("three numbers are not this form", source_rows.meant_count(puzzle, "1-offgrid", "2,3,4") is None)
sys.exit(1 if fails else 0)
