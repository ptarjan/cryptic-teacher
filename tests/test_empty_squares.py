#!/usr/bin/env python3
"""A page whose bars the solver finds and whose preamble has squares left empty (Listener 1556's safe: "on each disc some spaces are left
blank") gets its `fullSquares` grant from those words by code, and a fill then files the empty squares."""
import sys

import _path  # puts tools/ on sys.path
import full_squares
import preamble_grants
from _check import got_want_below as same, fails

SAID = {"on each disc some spaces are left blank.": ("some spaces are left blank", None),
        "Three cells will remain empty after all answers have been entered.": ("Three cells will remain empty", 3),
        "The initially completed grid will have seven blank cells.": ("have seven blank cells", 7),
        "The initially completed grid will have seven blank cells and three cells containing clashes.":
            ("have seven blank cells and three cells containing clashes", 10),
        "Solvers must shade 56 empty squares in the completed grid in order to confirm the theme.": ("must shade 56 empty squares", 56),
        "The grid includes 22 blank squares.": ("includes 22 blank squares", 22),
        "Seven cells must be left blank initially.": None, "The unused cells may be blacked out or left blank.": None,
        "Some spaces are filled.": None}


def page(preamble, **keys):
    return {"id": "listener-99999", "preamble": preamble, "looseClues": True, "openGrid": {"way": "dial"}, "entries": [], **keys}


for said, want in SAID.items():
    grant = want and {"grants": ["fullSquares"], **({"count": want[1]} if want[1] else {}), "words": want[0]}
    same(said, preamble_grants.empty_squares(page(said)), grant)
FIRST, *_ = SAID
grant = preamble_grants.empty_squares(page(FIRST))
same("a grid with its bars is not asked", preamble_grants.empty_squares({"preamble": FIRST, "entries": []}), None)
same("nor one whose squares the solver blacks out", preamble_grants.empty_squares(page(FIRST, blocksToAdd=True)), None)
other = {"grants": ["noDefinition"], "words": "some spaces"}
same("a reading gets it, in place of the reader's own and beside the rest",
     preamble_grants.with_squares_read(page(FIRST), [other, {"grants": ["fullSquares"], "words": "some spaces"}]), [other, grant])
same("and the grant is sound", preamble_grants.problems(page(FIRST, preambleGrants=[grant])), [])

ROWS = [{"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 4, "clue": {"lines": []}} for n in (1, 2)]


def filed(preamble, *rows):
    p = page(preamble, entries=ROWS, fullSquares=[], preambleGrants=[grant])
    return full_squares.worked_out(p, {f"{n}-across": row.split("/") for n, row in enumerate(rows, 1)})


same("the empty squares are filed", filed(FIRST, "D//E/R", "/U/V/"),
     ([{"x": 1, "y": 0, "empty": True}, {"x": 0, "y": 1, "empty": True}, {"x": 3, "y": 1, "empty": True}], None))
same("a disc with no blank is refused", filed(FIRST, "D//E/R", "O/U/V/E"),
     ([], "the preamble has blank squares in every row, and 2-across has none"))
same("where the page does not say each row has one, it may be full", filed("some spaces are left blank", "D//E/R", "O/U/V/E")[1], None)
# clashes numbered by how far apart their letters stand (Listener 3808): the count is granted, and each number comes once
DOTS = ("A dot must be placed in the centre of 25 squares where letters clash, conceptually numbered by the separation in "
        "alphabetical positions of the clashing letters.")
same("dots at the clashes are a counted grant", preamble_grants.blank_clashes({"preamble": DOTS})["count"], 25)
same("dots where nothing is numbered are none", preamble_grants.blank_clashes({"preamble": DOTS.split(",")[0] + "."}), None)
HELD = {(0, 0): {"1-across": "A", "1-down": "B"}, (1, 0): {"1-across": "F", "2-down": "D"}, (2, 0): {"1-across": "E", "3-down": "H"}}
same("separations of 1, 2 and 3 number three dots", full_squares._dots_unnumbered({3}, HELD, set(HELD)), None)
same("a separation that comes twice is refused",
     "stand 1, 2, 2 apart" in full_squares._dots_unnumbered({3}, {**HELD, (2, 0): {"1-across": "E", "3-down": "G"}}, set(HELD)), True)
same("another number of clashes than the page says is refused", "has 3 clashes" in full_squares._dots_unnumbered({25}, HELD, set(HELD)), True)
sys.exit(1 if fails else 0)
