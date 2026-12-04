#!/usr/bin/env python3
# Can a linked answer read one light twice, and is the repeat held to the words?
#
#     python3 tests/test_repeat_light.py
#
# cryptic-22490's SEVEN BRIDES FOR SEVEN BROTHERS (5,6,3,5,8) is entered with
# SEVEN once, at 20-down, and read twice: its group names 20-down twice
# (["20-down", "4-down", "20-down", "4-across"]) and its wordplay is a plain
# anagram of all 27 letters. The group's letters must still equal the answer's,
# so a light named twice is accepted only where the answer repeats its word,
# and an anagram stays refused when it leaves a letter out with no indicator.
import _path  # puts tools/ on sys.path
import copy
import json
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import annotation
import validate_annotations as va

fails = 0


def check(name, got, want):
    global fails
    if got != want:
        fails += 1
        print(f"FAIL {name}: got {got!r}, wanted {want!r}")


def lead(puzzle):
    return next(e for e in puzzle["entries"] if e["number"] == 20 and e["direction"] == "down")


# A frozen copy of cryptic-22490, so a re-annotation of the filed puzzle cannot change what this checks.
puzzle = json.load(open("tests/fixtures/live-cryptic-22490.json"))
check("group reads SEVEN twice", lead(puzzle)["group"], ["20-down", "4-down", "20-down", "4-across"])
check("display answer", annotation.display_answer(lead(puzzle), puzzle),
      "SEVEN BRIDES FOR SEVEN BROTHERS")
_, errors, _ = va.validate_puzzle(copy.deepcopy(puzzle))
check("the stored puzzle has no errors", [x for x in errors if "20D" in x or "20-down" in x], [])

# A repeat of the wrong light: the group's letters no longer spell the answer.
bad = copy.deepcopy(puzzle)
lead(bad)["group"] = ["20-down", "4-down", "4-down", "4-across"]
_, errors, _ = va.validate_puzzle(bad)
check("a repeat the answer does not make is refused", any("20D" in x or "20-down" in x for x in errors), True)

# The old parse (22 letters, a deletion with no indicator) stays refused.
old = copy.deepcopy(puzzle)
lead(old)["group"] = ["20-down", "4-down", "4-across"]
_, errors, _ = va.validate_puzzle(old)
check("the 27-letter anagram on three lights is refused", any("20D" in x or "20-down" in x for x in errors), True)

print("FAIL" if fails else "ok")
sys.exit(1 if fails else 0)
