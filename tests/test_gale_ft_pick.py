#!/usr/bin/env python3
# Does tools/gale_docs.crossword pick the FT's puzzle when Gale's OCR misspells its title?
#
#     python3 tests/test_gale_ft_pick.py
import _path  # puts tools/ on sys.path
import gale_docs


def pick(titles):
    k = gale_docs.crossword("FTHA", titles)
    return None if k is None else titles[k]


# Titles seen in the cached contents of days that read as "no crossword" (1966-2002).
for t in ("F. T. Crossworld Puzzle No. 9,999", "F. T. Crosswrod Puzzle No. 9,999", "F. T. Crossord Puzzle No. 999",
          "F. T. Crosswork Puzzle No. 999", "F. T. Frossword Puzzle No. 999", "F.T. Corossword Puzzle No. 9,999",
          "F. T Crosswoed Puzzle No. 9,999", "F. T. Crosssword Puzzle No. 9,999", "F. T. Crossowrd Puzzle No. 9,999",
          "Crossworld", "Crossoword", "Crosssword", "Crossworr", "Crosswood", "Crossworkd", "Crossweord"):
    assert gale_docs.ft_ocr_title(t), t
    assert pick(["Pipe Pulled across Estuary", "Red Cross Welcomes Lagos' Day Flight Plan", t]) == t, t
# Not the puzzle.
for t in ("Across", "Crossing", "Red Cross Welcomes Lagos' Day Flight Plan", "Across-the-board Changes",
          "Pipe Pulled across Estuary", "Crossroads", "F. T. Weather Puzzle No. 12"):
    assert not gale_docs.ft_ocr_title(t), t
    assert pick([t]) is None, t
# The exact titles still win over a misspelt one.
assert pick(["Crossworld", "Crossword / 9,876"]) == "Crossword / 9,876"
assert pick(["F. T. Crossworld Puzzle No. 999", "Crossword"]) == "Crossword"
assert gale_docs.MATCHER["FTHA"] >= 4
print("ok")
