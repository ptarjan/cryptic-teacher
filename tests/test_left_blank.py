#!/usr/bin/env python3
# A page whose answers all lose one letter and go in with squares left blank (Listener 3871): where the blanks go is proved by the
# clues' counts and the crossings, but for the one ambiguity its preamble speaks of (tools/left_blank.py). The grids are made up.
#
#     python3 tests/test_left_blank.py
import _path  # puts tools/ on sys.path
import sys

import full_squares
import left_blank
import preamble_grants
import read_preamble
from _check import detailed_got as check, fails
from groups import cells, entry_id

OCCUR = "subtractions (always producing an actual word) and/or additions (not substantially changing anything) occur in all solutions"
SAYS = f"Cluing is normal, but {OCCUR} going into its grid. A solitary ambiguity in placing additions wants fixing so that nothing shows what is missing."
#: One way to space the answers, and a grid with two, of which the first draws its blanks in fewer strokes.
ONE = ["ST.P", "TAR.", ".RAN", "P.NS"]
TWO, OTHER = ["..A.", "S..S", ".STS", ".BTB"], ["..A.", ".S.S", "S.TS", ".BTB"]


def proof(rows, wholes=None, preamble=SAYS, counts=None, defined=True, parts=None):
    """worked_out of a square grid whose rows and columns are its lights, '.' a square left blank."""
    entries = [{"number": i + 1, "direction": way, "position": {"x": 0, "y": i} if way == "across" else {"x": i, "y": 0}, "length": len(rows), "clue": {"text": "A clue"}}
               for way in ("across", "down") for i in range(len(rows))]
    laid = {entry_id(e): (parts or {}).get(entry_id(e)) or [rows[y][x].replace(".", "") for x, y in cells(e)] for e in entries}
    for e in entries:
        eid = entry_id(e)
        e["clue"]["enumeration"] = str((counts or {}).get(eid) or len((wholes or {}).get(eid) or "".join(laid[eid])))
    p = {"preamble": preamble, "entries": entries, "fullSquares": []}
    p["preambleGrants"] = preamble_grants.with_squares_read(p, [])
    return full_squares.worked_out(p, laid, set(laid) if defined else set(), wholes)


got, why = proof(ONE, {"1-across": "STEP"})
check("the squares left blank are filed", got == [{"x": x, "y": y, "empty": True} for y, row in enumerate(ONE) for x, ch in enumerate(row) if ch == "."], why)
got, why = proof(TWO, {"3-across": "STES"})
check("of two spacings, the one that draws the letter in fewer strokes", len(got) == 7 and left_blank.strokes({(s["x"], s["y"]) for s in got}) == 10, why)
for what, rows, more, says in (
        ("the other spacing", OTHER, {"wholes": {"3-across": "STES"}}, "the one ambiguity can be settled with"),
        ("two spacings where the preamble speaks of no ambiguity", TWO, {"wholes": {"3-across": "STES"}, "preamble": SAYS.split(" A solitary")[0]}, "in more ways than the preamble says"),
        ("an answer of another length than its clue counts", ONE, {"wholes": {"1-across": "STEP"}, "counts": {"1-across": 5}}, "STEP, 4 letters, and its clue counts 5"),
        ("two letters subtracted", ONE, {"wholes": {"1-across": "STEP", "2-across": "TIAR"}}, "the letters subtracted are E, I"),
        ("no letter subtracted", ONE, {}, "the letters subtracted are none"),
        ("one of two Es left in", ["ST.E", "TAR.", ".RAN", "P.NS"], {"wholes": {"1-across": "STEE"}}, "more or less than every one of one letter"),
        ("the letter left in another answer", ["ST.P", "TER.", ".RAN", "P.NS"], {"wholes": {"1-across": "STEP"}}, "still has the letter"),
        ("a light that is not altered", ["ST.P", "TARB", ".RAN", "P.NS"], {"wholes": {"1-across": "STEP"}}, "2-across goes in with nothing subtracted"),
        ("a crossing that disagrees", ONE, {"wholes": {"1-across": "STEP"}, "parts": {"1-down": ["S", "T", "", "X"]}}, "cell (0, 3) takes X and P"),
        ("a blank in one of two answers", ONE, {"wholes": {"1-across": "STEP"}, "parts": {"1-down": ["S", "", "T", "P"]}}, "cell (0, 1) takes nothing and T"),
        ("two letters in a square", ONE, {"wholes": {"1-across": "STEP"}, "parts": {"1-across": ["ST", "", "", "P"]}}, "a letter or nothing in each"),
        ("an answer with no definition", ONE, {"wholes": {"1-across": "STEP"}, "defined": False}, "no definition is given")):
    got, why = proof(rows, **more)
    check(f"{what} proves nothing", not got and says in str(why), why)
got, why = proof(ONE, {"1-across": "STEP"}, "Subtractions occur in all solutions.")
check("another preamble's blanks are not proved so", not got, why)

# The preamble says it in no word a reader is sure of, so code reads it.
page = {"id": "t-1", "preamble": SAYS, "entries": [{"number": 1, "direction": "across", "clue": {"text": "A clue"}}]}
check("the grant is made whatever the reader says", read_preamble.ask(page, lambda prompt: {"grants": []})["preambleGrants"] == [
    {"grants": ["fullSquares"], "words": OCCUR}], "")
check("a word's spacings", left_blank.spacings("AB", 3) == [("A", "B", ""), ("A", "", "B"), ("", "A", "B")], left_blank.spacings("AB", 3))

sys.exit(1 if fails else 0)
