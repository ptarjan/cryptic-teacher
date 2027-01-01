#!/usr/bin/env python3
# A fleet of ships to black out, and clues that lead to their names or to the lights between them (tools/fleet.py).
#
#     python3 tests/test_fleet.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import fleet as F
from _check import indented as check, fails

GRID = ("CAT", "A#O", "BEE")
BLACK = {(1, 1)}
LETTERS = {(x, y): ch for y, row in enumerate(GRID) for x, ch in enumerate(row) if ch != "#"}
CLUES = (("BN", "CAT"), ("AO", "CAB"), ("BO", "ARES"), ("CO", "TOE"), ("BP", "BEE"))


def page(clues=CLUES, ships="one 1 x 1", solved=False, marked=()):
    """Three rows of three with one ship in the middle square, and a clue for each light and for the ship."""
    return {"preamble": "The battleships are blacked out squares in horizontal and vertical blocks which do not touch even at corners. "
                        f"There are {ships} ships, named after gods. "
                        "The clues hit each light and each ship once and lead either to the light or to the name of the ship.",
            "openGrid": {"way": "either"}, "blocksToAdd": True, "dimensions": {"cols": 3, "rows": 3},
            "edgeLabels": {"top": {"labels": ["A", "B", "C"]}, "left": {"labels": ["N", "O", "P"]}},
            "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []},
                         **({"solution": row.replace("#", "")} if solved else {})} for y, row in enumerate(GRID)],
            "offGrid": [{"label": label, "clue": {"text": "Word"}, **({"solution": word} if solved else {}), **({"notEntered": True} if k in marked else {})}
                        for k, (label, word) in enumerate(clues, 1)],
            **({"fullSquares": [{"x": 1, "y": 1, "empty": True}]} if solved else {})}


def lay(clues=CLUES, black=BLACK, **said):
    """What fleet.lay() says of page(clues) answered by the words of `clues`."""
    return F.lay(page(clues, **said), black, LETTERS, {f"{k}-offgrid": word for k, (_, word) in enumerate(clues, 1)})


def refused(said, got):
    return got[0] is None and said in got[1]


def test_stated():
    check("the preamble's fleet", F.fleet(page(ships="five 1 x 1 ships, four 2 x 1, and one 5 x 1")) == {1: 5, 2: 4, 5: 1})
    check("the page is a fleet's", F.stated(page()))
    check("not without its blocks to add", not F.stated({**page(), "blocksToAdd": False}))
    check("not with bars", not F.stated({**page(), "bars": ["...", "...", "..."]}))
    check("not where no fleet is counted", not F.stated(page(ships="some")))


def test_lay():
    check("the clue whose square is the ship's leads to its name", lay() == ({"3-offgrid"}, None))
    check("ships touching at a corner", refused("touch or bend", lay(black={(1, 1), (2, 2)})))
    check("a fleet of another count", refused("the preamble has {1: 2}", lay(ships="two 1 x 1")))
    check("a label that names no square", refused("names no square", lay((("BZ", "CAT"), *CLUES[1:]))))
    check("an answer not through its square", refused("no light through its square", lay((("BN", "CAB"), *CLUES[1:]))))
    check("a ship hit twice", refused("2 times in all", lay((CLUES[0], ("BO", "CAB"), *CLUES[2:]))))
    check("a light hit twice and one not at all", refused("hit 3 of the 4 lights", lay((CLUES[0], ("AN", "CAT"), *CLUES[2:]))))


def test_faults():
    check("a page that is none of these", F.faults({**page(), "openGrid": {"way": "plain"}}) == [])
    check("an unsolved page", F.faults(page()) == [])
    check("one that gives the ships away", len(F.faults(page(marked=(3,)))) == 1)
    check("a solved page", F.faults(page(solved=True, marked=(3,))) == [])
    check("the ship's clue not marked", len(F.faults(page(solved=True))) == 1)
    check("a light's clue marked", len(F.faults(page(solved=True, marked=(1, 3)))) == 1)


for test in (test_stated, test_lay, test_faults):
    test()
sys.exit(1 if fails else 0)
