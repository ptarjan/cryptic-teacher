#!/usr/bin/env python3
# The blocks a solver adds, taken from the printed solution and held to all the page says of them (tools/added_blocks.py).
#
#     python3 tests/test_added_blocks.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import added_blocks as B
from _check import indented as check, fails

AXES = "a and b stand for numbers; A and D denote Across and Down. No light begins with a zero. The ab blocked cells lie symmetrically about the vertical and horizontal axes."
MINES = ("The mines will be represented by blocked squares. Each digit counts the number of mines in the adjacent squares. Entries are integers expressed to "
         "base 4. The sets of entries across and down are clued in numerical order.")
CROSS = ["123", "4#5", "678"]       # across 1 123, 3 678; down 1 146, 2 358


def page(preamble, across, down, size=3):
    return {"preamble": preamble, "blocksToAdd": True, "openGrid": {"way": "plain"}, "dimensions": {"cols": size, "rows": size}}, [
        (f"{k}-offgrid", {"clue": {"text": text}, **({"label": label} if label else {})}, way) for k, (label, text, way) in enumerate(
            [(*c, "across") for c in across] + [(*c, "down") for c in down], 1)]


def fill(rows):
    return {(x, y): "" if ch == "#" else ch for y, row in enumerate(rows) for x, ch in enumerate(row)}


def numbered(rows=CROSS, note="Values: a 1, b 1, c 3.", third="5bA + 63 (c)", label="3", preamble=AXES):
    got = page(preamble, [("1", "See bD (c)"), (label, third)], [("1", "aA + 23 (c)"), ("2", "See bA (3)")])
    return B.answers(got[0], fill(rows), [note, note], got[1])


def test_numbered():
    got, why = numbered()
    check("each numbered clue has the light of its number", why is None and got == {
        "1-offgrid": "123", "2-offgrid": "678", "3-offgrid": "146", "4-offgrid": "358"})
    check("a sum that does not come to its light is refused", "is 679" in (numbered(third="5bA + 64 (c)")[1] or ""))
    check("so is a clue that counts another length", "counts b (1)" in (numbered(third="5bA + 63 (b)")[1] or ""))
    check("a clue of another number", "not numbered so" in (numbered(label="4")[1] or ""))
    check("another number of blocks", "1 blocks, and the preamble has ab (2)" in (numbered(note="a 1, b 2, c 3.")[1] or ""))
    check("a count in letters the note gives no value", "no value" in (numbered(note="")[1] or ""))
    check("blocks that are not symmetrical", "both axes" in (numbered(rows=["#23", "415", "678"])[1] or ""))
    check("a light that begins with 0", "begins with a 0" in (numbered(rows=["123", "4#5", "078"])[1] or ""))


def mined(rows, across, down):
    got = page(MINES, [("", c) for c in across], [("", c) for c in down], len(rows))
    return B.answers(got[0], fill(rows), ["E=5"], got[1])


def test_mines():
    good = ["111", "1#1", "111"]
    check("clues in numerical order take the lights so, two alike where one says twice", mined(good, ["EK (3; twice)"], ["KE (3; twice)"]) == (
        {"1-offgrid": "111", "2-offgrid": "111"}, None))
    check("one that does not say twice is refused", "2 times" in (mined(good, ["EK (3)"], ["KE (3; twice)"])[1] or ""))
    check("a list with a clue over", "2 clues ask" in (mined(good, ["EK (3; twice)", "E (2)"], ["KE (3; twice)"])[1] or ""))
    check("a digit that counts other mines", "has 1 mines" in (mined(["112", "1#1", "111"], ["EK (3; twice)"], ["KE (3; twice)"])[1] or ""))
    check("a product in base 4", "is 25" in (mined(good, ["EE (3; twice)"], ["KE (3; twice)"])[1] or ""))


def test_which_pages():
    one = page(MINES, [], [])[0]
    check("the readers' blocks are taken where all see the same", B.blacks(one, [["1#"], ["2#"]]) == {(1, 0)} and not B.blacks(one, [["1#"], ["#2"]]))
    check("a page that prints bars is another", not B.stated({**one, "bars": ["..."]}) and not B.stated({**one, "blocksToAdd": False}))
    check("the note's values, and none that two readers type otherwise", B.values(["x is 4. O/Q=31/149; K=2, e 22, f23."] * 2) == {
        "K": 2, "e": 22, "f": 23} and B.values(["a 1,", "a 2,"]) == {})


test_numbered()
test_mines()
test_which_pages()
print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
