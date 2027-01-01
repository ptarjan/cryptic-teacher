#!/usr/bin/env python3
# Grants a preamble states in words: `spareLetters` of every clue (Listeners 4189, 3498) and `definitionAnywhere` of
# definition-and-letter-mixture clues (Listener 3146).
import _path  # puts tools/ on sys.path
import sys

import preamble_grants as pg
from _check import fails, quiet as check

for words in ["Each clue contains either a single letter or a group of consecutive letters that must be removed before solving.",
              "Remaining grid entries are normal, but characters must be exiled from clues (alternately in pairs and singly) "
              "before they can be solved."]:
    check(f"stated: {words}", pg.SPARE_STATED.search(words))
    got = pg.with_squares_read({"preamble": words, "entries": []}, [])
    check(f"granted: {words}", any(pg.SPARE_LETTERS in g.get("grants", ()) for g in got))
for words in ["Characters must be removed from the grid before they can be solved.",
              "Some letters must be removed from clues. The grid is then complete."]:
    check(f"not stated: {words}", not pg.SPARE_STATED.search(words))

# "a definition and a letter mixture" (Listener 3146): those lights' definitions may sit anywhere.
said = ("The clues for the eight six-letter words in the grid each include a definition and a letter mixture which "
        "begins at the beginning of a word.")
lights = [{"number": n, "direction": "across", "length": 6} for n in range(1, 9)] + [{"number": 9, "direction": "across", "length": 4}]
got = pg.mixed_clues({"preamble": said, "entries": lights})
check("the six-letter lights are granted", got and got["clues"] == [f"{n}-across" for n in range(1, 9)])
check("nothing where the count differs", pg.mixed_clues({"preamble": said, "entries": lights[1:]}) is None)

sys.exit(1 if fails else 0)
