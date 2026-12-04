#!/usr/bin/env python3
# Does tools/indicator_doubt.py name the clues where a repeated indicator's first
# copy is suspect, and leave alone one placed beside its fodder?
# Real clues: cryptic-23822 ("in" twice; the stored place is the second, which sits
# between the container's two parts) and cryptic-24885 (both "in" beside a part).
#
#     python3 tests/test_indicator_doubt.py
import _path  # puts tools/ on sys.path
import copy
import sys

import indicator_doubt as D
import wordplay

CHURCH = "Organisation of people in church in American state"
CHURCH_TREE = {"op": "container", "indicators": [{"text": "in"}],
               "parts": [{"words": "American state", "gives": "MAINE"}, {"words": "church", "gives": "CH"}]}


def located(tree, clue, at=None):
    t = wordplay.locate(copy.deepcopy(tree), clue)
    if at is not None:
        t["indicators"][0]["at"] = at
    return t


failures = []


def check(name, got, want):
    if got != want:
        failures.append(f"{name}: got {got!r}, wanted {want!r}")


# The first free "in" (23) is not beside both parts; the second (33) is.
check("church first copy doubtful", D.doubtful(located(CHURCH_TREE, CHURCH), CHURCH), True)
check("church stored copy kept", D.doubtful(located(CHURCH_TREE, CHURCH, 33), CHURCH), False)
# doubtful() leaves the tree as it found it
t = located(CHURCH_TREE, CHURCH)
before = copy.deepcopy(t)
D.doubtful(t, CHURCH)
check("tree untouched", t, before)
# A clue that prints the indicator once has nothing to doubt.
once = "Boat in a river"
tree = {"op": "container", "indicators": [{"text": "in"}],
        "parts": [{"words": "Boat", "gives": "B"}, {"words": "river", "gives": "R"}]}
check("single copy", D.doubtful(located(tree, once), once), False)

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("ok")
