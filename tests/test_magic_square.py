#!/usr/bin/env python3
"""The magic square a numerical fills beside its grid (magic_square.faults, Listener 1876): the right fill stands and a wrong one is refused."""
import copy
import sys

import _path  # puts tools/ on sys.path
import apply_solution
import magic_square
from _check import got_want_below as same, fails

SAYS = ("When the nine digits, zero excluded, are inserted appropriately in the right-hand diagram, it becomes a magic square. The eight 3-digit "
        "numbers, reading across from left to right, downwards and diagonally from top left and top right corners are denoted by P, Q, R, S, T, "
        "U, V, W, not necessarily respectively. The left-hand side of each clue is of the form M/N, an integer, in which the six digits of M and "
        "the three digits of N are all different (zero excluded).")
#: {light: its number}; the clues' left-hand sides, a prime for a light read backwards and p(...) for a line in any order.
LIGHTS = {"A": "419538", "D": "379452", "G": "718536", "K": "324678", "b": "937182", "d": "462918", "e": "156792", "f": "147396"}
SIDES = ("A\u2032/p(P)", "D/Q", "G/R", "K/S", "b/T", "d\u2032/U", "e/V", "f/W")
SQUARE = "618/753/294"


def page(rows=None, lights=LIGHTS, **more):
    return {"id": "listener-99999", "numeric": True, "looseClues": True, "preamble": SAYS, "dimensions": {"cols": 6, "rows": 8},
            "figures": [copy.deepcopy(magic_square.PRINTED)],
            "magicSquare": {"named": "PQRSTUVW", **({"rows": rows.split("/")} if rows else {})},
            "entries": [{"number": n, "direction": "across", "label": label, "length": 6, "position": {"x": 0, "y": n - 1},
                         "clue": {"lines": []}, **({"solution": answer} if answer else {})} for n, (label, answer) in enumerate(lights.items(), 1)],
            "offGrid": [{"label": str(n), "noAnswer": True, "clue": {"text": f"{side} = 2c"}} for n, side in enumerate(SIDES, 1)], **more}


def wrong(rows=None, **more):
    return [why.removeprefix("magicSquare: ") for why in magic_square.faults(page(rows, **more))]


TURNED = ["its lines cannot be P, Q, R, S, T, U, V, W: no way to share them out makes each clue's left-hand side a whole number of digits all "
          "different (is the square turned or mirrored?)"]
EMPTY = dict.fromkeys(LIGHTS)

same("the letters the preamble gives its lines", magic_square.told(SAYS), "PQRSTUVW")
same("a preamble with no such square", magic_square.told("The nine digits are in each row."), None)
same("the right square", wrong(SQUARE), [])
same("its lines as the clues need them", magic_square.lines_named(page(SQUARE), SQUARE.split("/")),
     [{"P": "672", "Q": "618", "R": "294", "S": "159", "T": "654", "U": "753", "V": "834", "W": "852"}])
same("a page not yet solved", wrong(lights=EMPTY), [])
for name, rows in (("turned once", "276/951/438"), ("turned twice", "492/357/816"), ("mirrored", "816/357/492"), ("upside down", "294/753/618")):
    same(f"the square {name}", wrong(rows), TURNED)
same("a light with another number", wrong(SQUARE, lights={**LIGHTS, "D": "379458"}), TURNED)
same("a digit twice", wrong("618/753/299"), ["it does not hold each of the digits 1 to 9 once"])
same("sums unlike", wrong("123/456/789"), ["its rows, columns and diagonals do not add up alike: [6, 12, 15, 18, 24]"])
same("a row short", wrong("618/753"), ["its rows are not three strings of three digits"])
same("every light answered and no square", wrong(), ["every light is answered, and the square has no `rows`"])
same("a square before the lights", wrong(SQUARE, lights=EMPTY), ["it has `rows`, and not every light is answered"])
same("other letters", len(wrong(magicSquare={"named": "ABCDEFGH"})), 1)
same("no figure to fill", len(wrong(SQUARE, figures=[])), 1)
same("a clue missing", len(wrong(SQUARE, offGrid=page()["offGrid"][1:])), 1)
same("words, not numbers", wrong(SQUARE, numeric=False), ["magicSquare beside no `numeric`"])

ANSWERS = {f"{e['number']}-across": {"answer": e["solution"], "definition": ""} for e in page()["entries"]}


def fill(**more):
    puzzle, why = apply_solution.loose_fill(page(lights=EMPTY), {**copy.deepcopy(ANSWERS), **more})
    return [w.removeprefix("magicSquare: ") for w in why], puzzle["magicSquare"].get("rows")


same("a fill with its square", fill(magicSquare=SQUARE), ([], ["618", "753", "294"]))
same("a fill with the square turned", fill(magicSquare="276/951/438")[0], TURNED)
same("a fill with no square", fill()[0], ["every light is answered, and the square has no `rows`"])

sys.exit(1 if fails else 0)
