#!/usr/bin/env python3
"""Empty squares that the preamble counts as shapes and not as squares (Listener 4255: "spaces for five rocks of equal size
but different shapes"). The page is made up."""
import sys

import _path  # puts tools/ on sys.path
import full_squares
import preamble_grants
from _check import want_got_args as check, fails

SAID = "The garden has spaces for two beds of equal size but different shapes."
PAGE = {"preamble": SAID, "openGrid": {"way": "either"}}
GRANT = {"grants": ["fullSquares"], "shapes": 2, "words": "spaces for two beds of equal size but different shapes"}

check("the words make the grant", GRANT, preamble_grants.empty_squares(PAGE))
check("none without them", None, preamble_grants.empty_squares({**PAGE, "preamble": "The garden has two beds."}))
check("none on a page with printed bars", None, preamble_grants.empty_squares({"preamble": SAID}))

held = {**PAGE, "preambleGrants": [GRANT]}
BAR, ELL = [(0, 0), (1, 0), (2, 0)], [(0, 2), (1, 2), (0, 3)]


def said(*groups, holds="", page=held):
    return full_squares.shapes_unproved(page, {sq: holds for group in groups for sq in group})


check("two shapes of one size", None, said(BAR, ELL))
check("refused: one shape turned", True, "two of one shape" in (said(BAR, [(4, 0), (4, 1), (4, 2)]) or ""))
check("refused: unlike sizes", True, "of 2, 3 squares" in (said(BAR, ELL[:2]) or ""))
check("refused: one square too many", True, "make 3" in (said(BAR, ELL, [(5, 5)]) or ""))
check("refused: shapes that touch are one", True, "make 1" in (said(BAR, [(0, 1), (1, 1), (0, 2)]) or ""))
check("refused: a square of several letters", True, "several letters" in (said(BAR, ELL, holds="AB") or ""))
check("nothing asked without the grant", None, said(BAR, page=PAGE))

check("the grant as code reads it passes", [], preamble_grants.problems(held))
check("refused: a count the words do not give", True, any("`shapes` is read by code" in f for f in
                                                          preamble_grants.problems({**PAGE, "preambleGrants": [{**GRANT, "shapes": 3}]})))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
