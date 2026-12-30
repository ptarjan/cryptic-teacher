#!/usr/bin/env python3
"""An answer entered with its second half laid over its first (Listener 1047, "Space Saver") is altered by one step, `halving`, on a page
that says so and no other, and its preamble's own words prove which squares are full (full_squares.HALVED)."""
import sys

import _path  # puts tools/ on sys.path
import apply_solution
import full_squares
import puzzle_integrity
from _check import got_want_below as same, fails
from groups import entry_id

SAYS = ("The number in brackets after each clue is the number of letters in the word sought. But only half of that number of squares is to be "
        "used in writing the answer into the diagram. There are in the diagram {} squares containing two letters each.")
WHOLE = {"1-across": "BASEBALL", "2-across": "DODO"}


def page(says=SAYS.format("two"), count=2, **grant):
    return {"id": "listener-99999", "preamble": says, "fullSquares": [],
            "preambleGrants": [{"grants": ["fullSquares"], "words": says[:40], **({"count": count} if count else {}), **grant}],
            "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4, "clue": {"text": "Game", "enumeration": "8"}},
                        {"number": 2, "direction": "across", "position": {"x": 0, "y": 1}, "length": 2, "clue": {"text": "Bird", "enumeration": "4"}}]}


def step(entered, before="BASEBALL", via=None, **keys):
    alteration, _ = apply_solution.altered(page(**keys), "1-across", before, entered, via)
    return alteration and [s["op"] for s in alteration["steps"]]


same("BALL is laid over BASE", step("BASLEL"), ["halving"])
same("one step, whatever words a fill puts between", step("BASLEL", via=["BASELL"]), ["halving"])
same("the pair in the other order is not this page's", step("BALSEL"), None)
same("but is where the halving is the solver's to find", step("BALSEL", says="ALL answers are to be entered economically.", halves=True), ["halving"])
same("a letter of the halves gone", step("BASLE") == ["halving"], False)
same("an odd count has no halves", full_squares.halving(page())("ABC", "AB"), False)
OTHER = {"preamble": "Some squares contain two letters."}
same("another page has no such step", ("halving" in puzzle_integrity.fill_ops(OTHER, "1-across"),
                                       puzzle_integrity.alteration_ops(OTHER)["halving"]("BASEBALL", "BASLEL")), (False, False))


def proof(**keys):
    laid = {"1-across": ["B", "A", "SL", "EL"], "2-across": ["D", "O"]}
    return full_squares.worked_out(page(**keys), laid, set(WHOLE), WHOLE)


same("the words and the count prove the squares", proof(), ([{"x": 2, "y": 0, "holds": "SL"}, {"x": 3, "y": 0, "holds": "EL"}], None))
same("another count does not", proof(count=3)[0], [])
same("nor a preamble that does not halve", proof(says="Some squares, two in all, contain two letters each, as a solver will find.")[0], [])
same("each light is an entry of the page", [entry_id(e) for e in page()["entries"]], sorted(WHOLE))
sys.exit(1 if fails else 0)
