#!/usr/bin/env python3
# Does tools/blog_lights.py read where a fifteensquared post puts each answer?
#
#     python3 tests/test_blog_lights.py
#
# Fixtures are made-up posts in the shapes the blog's authors use.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import blog_lights

WORDS = ["PENANCE", "LAMPREY", "EACHOTHER", "EMPEROR", "ABYSS", "PLAIN", "ENGLISH", "SPRY"]

ONE_LINE_EACH = """
Thanks to the setter for 12 clues.
Across
1
PENANCE
PENCE around AN, as in 5 down's ABYSS
5.
LAMPREY
2 definitions? No: LAM+PREY
9    Reciprocating, mum goes topless (4,5)
EACH OTHER : "mother" minus its first letter
Down
2d EMPEROR E[nglish] + MP + ER[r]OR
3
See 9
4 Deep hole (5)
ABYSS
hidden in barnABY'S Strength
"""

LINKED = """
ACROSS
9,19,20 Clear speech (5,7,8)
PLAIN ENGLISH CAMPAIGN
anagram
10 Nimble
SPRY
DOWN CLUES
19 See 9
ENGLISH
"""


def test_rows():
    got = blog_lights.rows(ONE_LINE_EACH, WORDS)
    assert got == [("PENANCE", 1, "across"), ("LAMPREY", 5, "across"), ("EACHOTHER", 9, "across"),
                   ("EMPEROR", 2, "down"), ("ABYSS", 4, "down")], got


def test_linked():
    # A clue that numbers several lights says which is which of none of them.
    got = blog_lights.rows(LINKED, WORDS)
    assert got == [("SPRY", 10, "across"), ("ENGLISH", 19, "down")], got


def test_no_headings():
    assert blog_lights.rows("1 PENANCE\n5 LAMPREY\n", WORDS) == []
    assert blog_lights.rows("", WORDS) == []


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
