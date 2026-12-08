#!/usr/bin/env python3
# Does tools/clue_refs.py tell the fill whose numbers the clues mean from one
# they do not?
#
#     python3 tests/test_clue_refs.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import clue_refs

FILLER = [(f"W{i}", f"filler number {i}") for i in range(300)]
SAID = clue_refs.Said([*FILLER, ("KINSHASA", "Congo's capital"), ("KINSHASA", "Where to find Congo's leaders"),
                       ("NORTHSEA", "It laps Norfolk")])


def lead(words, clues, *fills):
    top = max(n for n, _ in fills[0])
    best, by = clue_refs.margin(clue_refs.Puzzle(words, clues, top, SAID), fills)
    return by if best == 0 else -by


def test_refs():
    got = clue_refs.refs(["Author of 12", "See 5", "4 down's partner, 1 across", "20th of 3.5, £12 or 99",
                          "see 7 down"], 20)
    assert got == [(0, 12, None, False), (1, 5, None, True), (2, 4, "down", False), (4, 7, "down", True)], got


def test_what_the_answers_have_to_do_with_each_other():
    words = ["KINSHASA", "CONGO", "TABLET"]
    clues = ["Capital of 2", "African land", "Stone for writing on"]
    right = {(1, "across"): 0, (2, "down"): 1, (3, "down"): 2}
    wrong = {(1, "across"): 0, (2, "down"): 2, (3, "down"): 1}
    assert lead(words, clues, right, wrong) > 3
    assert lead(words, clues, wrong, right) < -3
    # With no reference, nothing to choose by.
    assert lead(words, ["African capital", *clues[1:]], right, wrong) == 0


def test_letters():
    words = ["SILENTLY", "LISTEN", "CANCEL"]
    clues = ["Without a sound, 2 and 3 letters more", "x", "y"]
    right = {(1, "across"): 0, (2, "down"): 1, (4, "down"): 2}
    wrong = {(1, "across"): 0, (2, "down"): 2, (4, "down"): 1}
    assert lead(words, clues, right, wrong) > 1


def test_see():
    words = ["SEA", "NORTH", "CANAL"]
    clues = ["See 2", "It laps Norfolk", "See 5"]
    right = {(1, "across"): 0, (2, "down"): 1, (3, "down"): 2, }
    wrong = {(1, "across"): 0, (2, "down"): 2, (3, "down"): 1}
    # NORTH SEA is a phrase; a "See 2" does not lead to another "See".
    assert lead(words, clues, right, wrong) > 4


def test_the_light_is_there():
    words = ["ONE", "TWO", "SIX"]
    clues = ["Like 2 down", "x", "y"]
    right = {(1, "across"): 0, (2, "across"): 1, (2, "down"): 2}
    wrong = {(1, "across"): 0, (2, "across"): 1, (3, "down"): 2}
    assert lead(words, clues, right, wrong) > 2
    # "1 across" may be wordplay.
    assert lead(words, ["1 down", "x", "y"], right, wrong) == 0


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
