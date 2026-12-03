#!/usr/bin/env python3
# A Nation page whose printed counts are the themed answers', not the grid's
# (fetch_nation.COUNTS_ARE_ANSWERS), is held to its picture's numbering alone.
#
#     python3 tests/test_nation_counts_are_answers.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import fetch_nation as fn
import nation_images as ni

fails = []
# 3x3 with a block centre: 1 across 3, 1 down 3, 2 down 3 (x=2), 3 across 3 (y=2) ... numbered by reading order.
grid = ("...", ".#.", "...")
across = [[1, 3, "plain", {"enumeration": "3"}], [3, 3, "plain", {"enumeration": "3"}]]
down = [[1, 3, "plain", {"enumeration": "3"}], [2, 3, "plain", {"enumeration": "3"}]]
if not ni.fits(grid, across, down, None):
    fails.append("the control grid should fit strictly")
longer = [[1, 5, "plain", {"enumeration": "2,3"}], [3, 3, "plain", {"enumeration": "3"}]]
if ni.fits(grid, longer, down, None):
    fails.append("a count longer than its light must fail the strict fit")
if not ni.numbers_as(grid, longer, down):
    fails.append("numbers_as must accept a grid that numbers as the list, whatever the counts")
if ni.numbers_as(grid, across[:1], down):
    fails.append("numbers_as must refuse a light missing from the list")
if "nation-3406" not in fn.COUNTS_ARE_ANSWERS:
    fails.append("nation-3406 is a page whose counts are the answers'")
if fails:
    print("FAIL test_nation_counts_are_answers:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("ok test_nation_counts_are_answers")
