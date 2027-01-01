#!/usr/bin/env python3
# A page whose clashing letters name their square's column and row (Listener 4263, preamble_grants.COORDINATES): the code grants
# it on the preamble's words alone, and the 26 letters of an indexing row and column prove every clash. The grid is made up.
#
#     python3 tests/test_coordinate_clashes.py
import _path  # puts tools/ on sys.path
import copy
import sys

import full_squares
import preamble_grants
from _check import fails, quiet as check

WORDS = ("where crossing entries clash, both letters are to be entered, in either order; the two letters specify the cell's grid "
         "coordinates. The indexing row and column (shaded) comprise the 26 letters of the alphabet")
PREAMBLE = f"Solvers must place the answers. In each cell {WORDS} in an order to be determined."
OVER, BESIDE = "CHVSWXDJZFPQY", "TROUBLEMAKING"
#: Down a stair, so that every column and row but the last column has a clash, and each clash shares its row or column with another.
STAIR = {(n, n) for n in range(1, 13)} | {(n, n + 1) for n in range(1, 13)}


def light(number, direction, x, y, **more):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": 13, "clue": {"lines": []}, **more}


def page(preamble=PREAMBLE):
    entries = [light(1, "across", 1, 0, uncrossed=True), light(2, "down", 0, 1, uncrossed=True)]
    entries += [light(n + 20, "across", 1, n) for n in range(1, 14)] + [light(n + 40, "down", n, 1) for n in range(1, 14)]
    p = {"id": "x-1", "preamble": preamble, "dimensions": {"cols": 14, "rows": 14}, "entries": entries, "fullSquares": []}
    return {**p, "preambleGrants": preamble_grants.with_squares_read(p, [])}


def fill(stair=STAIR, over=OVER, beside=BESIDE, other={}):
    """Every light's letters: E wherever two agree, at a clash the column's letter across and the row's down, and `other` letters."""
    laid = {"1-across": list(over), "2-down": list(beside)}
    for n in range(1, 14):
        laid[f"{n + 20}-across"] = [other.get((x, n, "across"), OVER[x - 1] if (x, n) in stair else "E") for x in range(1, 14)]
        laid[f"{n + 40}-down"] = [other.get((n, y, "down"), BESIDE[y - 1] if (n, y) in stair else "E") for y in range(1, 14)]
    return laid


def refused(name, words, laid, puzzle=None):
    squares, why = full_squares.worked_out(puzzle or page(), laid)
    check(f"{name}: refused", squares == [] and words in (why or ""))


p = page()
check("the code reads the grant", p["preambleGrants"] == [{"grants": ["fullSquares"], "coordinates": True, "words": WORDS}])
check("... which has no fault", preamble_grants.problems(p) == [])
plain = page("In each cell where crossing entries clash, both letters are to be entered, in either order.")
check("a page that only has clashes has no such grant", not full_squares.by_coordinates(plain))
claimed = {**plain, "preambleGrants": [{**p["preambleGrants"][0], "words": "where crossing entries clash, both letters are to be entered"}]}
check("... nor may claim it", any("`coordinates` is read by code" in w for w in preamble_grants.problems(claimed)))

squares, why = full_squares.worked_out(p, fill())
check("every clash names its square", why is None and {(s["x"], s["y"]) for s in squares} == STAIR)
check("... and holds its two letters", {"x": 1, "y": 1, "holds": "CT"} in squares)
refused("a wrong letter at a crossing", "its column and row are", fill(other={(5, 9, "across"): "O"}))
refused("a wrong letter at a clash", "its column and row are", fill(other={(1, 1, "down"): "S"}))
refused("one letter twice in the index", "not the 26 letters", fill(over="CHVSWXDJZFPQC"))
refused("two names the other way about", "its column and row are", fill(over="THVSWXDJZFPQY", beside="CROUBLEMAKING"))
refused("a clash by itself", "only clash of its column and of its row", fill(stair=(STAIR - {(1, 2)})))
refused("two columns with no clash", "no clash shows", fill(stair=STAIR - {(12, 12), (12, 13)}))
clued = copy.deepcopy(p)
clued["entries"][0]["clue"]["lines"] = [3]
refused("an indexing row with a clue", "0 across lights have no clue", fill(), clued)

held = copy.deepcopy(p)
for e in held["entries"]:
    e["solution"] = "".join(fill()[full_squares.entry_id(e)])
held["fullSquares"] = squares
check("the filed page has no fault", full_squares.problems(held) == [])
held["entries"][0]["solution"] = "HCVSWXDJZFPQY"
check("... and one with two names changed has", any("its column and row are" in w for w in full_squares.problems(held)))

sys.exit(1 if fails else 0)
