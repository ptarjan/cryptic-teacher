#!/usr/bin/env python3
# A book's printed special instructions (the prose between a puzzle's number
# and its ACROSS heading) reach the record the parser reads, and acquire_book
# files them: the leaf is book-9048's (chambersbookofar0000arau, puzzle 48).
#
#     python3 tests/test_book_instructions.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import clues_only
import parse_penguin_book as P

LEAF = """13266

*

13367

The  beginning  (only)  of  each  across  solution  is  deemed  to  be  uttered  by  one
who  cannot  say  his  Rs,  and  who  lisps;  so  that  RICH  and  WITCH  would  be
indistinguishable,  as  would  SOUGHT  and  THOUGHT  Across  lights  have
clues  to  each  of  the  two  variants,  usually  but  not  always  both  of  the
definition  type.

ACROSS

1  Draw  a  batter  cake  (6)
"""
WANT = ("The beginning (only) of each across solution is deemed to be uttered by one "
        "who cannot say his Rs, and who lisps; so that RICH and WITCH would be "
        "indistinguishable, as would SOUGHT and THOUGHT Across lights have clues to each "
        "of the two variants, usually but not always both of the definition type.")

lines = P.tidy_leaf(LEAF).split("\n")
start, mode = P.find_content_start(lines)
got = P.instructions(lines[:start - 1])
if mode != "across_down" or got != WANT:
    raise SystemExit(f"FAIL instructions read {got!r}")
# Page furniture is not instructions: a title, a dedication, grid digits, a date note.
for noise in (["13", "", "PIECES OF EIGHT III BY SMOKEY", ""],
              ["10", "11", "12", "", "A BEGINNER'S GUIDE TO THE TIMES CROSSWORD", ""],
              ["Note: This crossword first appeared on January 1, 2000", ""]):
    if P.instructions(noise) is not None:
        raise SystemExit(f"FAIL read instructions in {noise!r}")
# A title between the halves of a sentence, and a capitalised end, run on.
split = ["Sixteen unclued entries are all personalities who may be divided into pairs,",
         "unchecked letters could form the phrase: YES, MY", "", "PAIRED NAMES ARE SPIED.", ""]
if P.instructions(split) != " ".join(("Sixteen unclued entries are all personalities who may be divided "
                                      "into pairs, unchecked letters could form the phrase: YES, MY "
                                      "PAIRED NAMES ARE SPIED.").split()):
    raise SystemExit(f"FAIL split instructions read {P.instructions(split)!r}")
record, problems = clues_only.from_book(
    {"id": "book-9048", "number": 9048, "series": "book", "source": {"url": "u"}},
    [[1, 6, "x", {"clue": "Draw a batter cake", "enumeration": "6"}]],
    [[2, 4, "x", {"clue": "Hurry", "enumeration": "4"}]],
    "tools/acquire_book.py", preamble=WANT)
if record.get("preamble") != WANT:
    raise SystemExit("FAIL a clues-only book record dropped its instructions")
print("ok   a book's printed instructions are read and held")
