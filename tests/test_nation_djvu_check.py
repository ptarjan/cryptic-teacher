#!/usr/bin/env python3
# Does archive.org's own page text show a Nation clue cut or spliced?
#
#     python3 tests/test_nation_djvu_check.py
#
# nation-1253 was filed (15 Dec 2026) with 4-down "The" (the page prints "The ones below are of older design."), 7-down
# "... a sort of 23, especially one." (the page: "especially when one drinks like one.") and 24-down "See where you
# might get beat up" (the page: "See 22 across"; the rest is 3-down's clue). nation_key.check_puzzle reads the clue
# lists of the item's _djvu.txt (nation206jannewy, the words below as it prints them, columns and all) and names
# those three, and nothing in the corrected file. Pure functions on text, no network.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import nation_key as nk
import ocr_clues

fails = []


def check(name, got, want):
    if got == want:
        print(f"  ok: {name}")
    else:
        fails.append(name)
        print(f"FAIL: {name}: got {got!r}, want {want!r}")


PAGE = """THE NATION/June 10, 1968

ACROSS:

22 and 24 down. Does it imply trouble
for the scrub team? (10, 4)

23 Evidence of cold coming back, as the
title shows. (4)

25 Once unrecognizeable, born about the
Tertiary period, in part. (7)

DOWN:

1 What one has to go through to call
Paris! (7, 8)
2 A number found in red and indigo? (7)
3 Game where you might get beat up (4)
4 The ones below are of older design.
5 Cuts out certain duties, perhaps. (7)
7 A child's protection lies in a sort of

23, especially when one drinks like
one. (7)

8 The Third Amendment says they can't
make your this! (9,6)
24 See 22 across

SOLUTION TO PUZZLE NO. 1252

ACROSS: 1 Cocoanut custard; 9 Ugric.
"""
TEXT = "earlier page text\n" * 3 + PAGE


def entry(n, d, text):
    return {"number": n, "direction": d, "clue": {"text": text}}


def puzzle(clues):
    return {"number": 1253, "entries": [entry(n, d, t) for (n, d), t in clues.items()]}


good = {(22, "across"): "Does it imply trouble for the scrub team?", (23, "across"): "Evidence of cold coming back, as the title shows.",
        (25, "across"): "Once unrecognizeable, born about the Tertiary period, in part.",
        (1, "down"): "What one has to go through to call Paris!", (2, "down"): "A number found in red and indigo?",
        (3, "down"): "Game where you might get beat up", (4, "down"): "The ones below are of older design.",
        (5, "down"): "Cuts out certain duties, perhaps.",
        (7, "down"): "A child's protection lies in a sort of 23, especially when one drinks like one.",
        (8, "down"): "The Third Amendment says they can't make your this!", (24, "down"): "See 22"}
bad = {**good, (4, "down"): "The", (7, "down"): "A child's protection lies in a sort of 23, especially one.",
       (24, "down"): "See where you might get beat up"}
check("the corrected file: nothing cut or spliced", nk.check_puzzle(puzzle(good), TEXT), {})
check("the filed file: 4-down cut, 7-down dropped, 24-down spliced",
      {k: v[0] for k, v in nk.check_puzzle(puzzle(bad), TEXT).items()},
      {"4-down": "cut", "7-down": "dropped", "24-down": "spliced"})
check("a clue the archive prints with OCR noise only is no verdict",
      nk.check_puzzle(puzzle({**good, (2, "down"): "A numbr found in red and indigo?"}), TEXT), {})
check("one missing word is no evidence (a stray token is the archive's noise)",
      nk.compare_clue(["an", "animal", "is", "thrown", "by"], ["an", "animal", "is", "thrown", "by", "it"], [], []), None)
check("words of another of our clues are the archive's columns running on, not our cut",
      nk.compare_clue(["a", "b", "c"], ["a", "b", "c", "d", "e"], [["x", "d", "e"]], []), None)
check("a missing digit or stray letter is noise", nk.compare_clue(["a", "b"], ["a", "b", "5", "r"], [], []), None)

# nation-131 (20 Oct 1945): a letter in the next column, one line of it run on to each down clue.
BESIDE = """ACROSS
1 The only legal game of dice

DOWN

1 A damp, moist, unpleasant day
2 Time of year when the fairies dance
3 Queerly
4 Put to profitable use

SOLUTION TO PUZZLE No. 130

successful in Eire the Hare system
of proportional representation used here
"""
printed = {(1, "across"): "The only legal game of dice", (1, "down"): "A damp, moist, unpleasant day",
           (2, "down"): "Time of year when the fairies dance", (3, "down"): "Queerly", (4, "down"): "Put to profitable use"}
letter = {**printed, (2, "down"): printed[(2, "down")] + " successful in Eire the Hare system",
          (3, "down"): "Queerly of proportional representation"}
check("lines of the column beside, one run on to each of two clues",
      sorted(nk.check_puzzle({**puzzle(letter), "number": 131}, BESIDE)), ["2-down", "3-down"])
check("one clue's extra words alone are no evidence (the archive loses words too)",
      nk.check_puzzle({**puzzle({**printed, (3, "down"): letter[(3, "down")]}), "number": 131}, BESIDE), {})
check("a half word closing a clue is never the print's",
      ocr_clues.printed_alike("Free from the oligar-", ["Free from the oligar-", "Free from the oligar-"]), [])

print(f"{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
