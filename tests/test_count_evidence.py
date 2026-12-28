#!/usr/bin/env python3
"""tools/count_evidence.py: a printed count that disagrees with its light looks for the grid every count fits."""
import _path  # puts tools/ on sys.path
import count_evidence as ce

RIGHT = [".....", ".#.#.", ".....", ".#.#.", "....."]
# one square and its half-turn partner read black: 1-across and 5-across are cut to 3
WRONG = ["...#.", ".#.#.", ".....", ".#.#.", ".#..."]

# better: the one grid both readers' counts fit
assert ce.better_grid(WRONG, [("1-across", ["5"]), ("5-across", ["5"]), ("4-across", ["5"])]) == (
    {"1-across": ["5"], "5-across": ["5"]}, RIGHT)
# none: no grid holds a 9, so the grid read stands and the disagreement is only recorded
assert ce.better_grid(WRONG, [("1-across", ["9"])]) == ({"1-across": ["9"]}, None)
# one reading whose count fills the light, or a recorded misprint, is no disagreement
assert ce.better_grid(RIGHT, [("1-across", ["1"]), ("1-across", ["5"])]) == ({}, None)
assert ce.better_grid(RIGHT, [("1-across", ["6"])], recorded=lambda lid, c: (lid, c) == ("1-across", "6")) == ({}, None)


def clue(n, count, see=None):
    return {"tokens": [[n]], "enums": [count], "see": see}


# numbered: the lists as read and the mended ones are two groups, of any size, an empty one too
three = [((k,), {"across": [clue(1, "5")], "down": [clue(2, "4", see=1)]}) for k in "abc"]
for groups in ((three, []), (three[:2], three[2:]), (three[:1], three[1:])):
    assert ce.numbered(groups) == ([("1-across", ["5"])] * 3, {1: {"2-down"}})
print("ok")
