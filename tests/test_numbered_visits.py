#!/usr/bin/env python3
# Answers read along squares numbered in the order they are visited, a magic square (tools/numbered_visits.py, tools/hand_answers.py
# --grids: Listener 3257).
#
#     python3 tests/test_numbered_visits.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy

import _path  # puts tools/ on sys.path
import numbered_visits as N
import provenance
from _check import indented as check, fails

ROWS = [[1, 15, 14, 4], [12, 6, 7, 9], [8, 10, 11, 5], [13, 3, 2, 16]]     # every row and column adds up to 34
PATH = "ABCDEFGHIJKLMNOP"      # the letter of the square visited first, second ...
SAID = ("Each shaded square is visited once only, and if these squares are numbered in the (clue) order they are visited, from 1-16, "
        "they form a \"magic square\", in which the sum of each row and each column is a constant.")


def page(starts=(("a", 1), ("b", 6), ("c", 11)), rows=ROWS):
    """A 6 x 6 grid whose middle 4 x 4 is shaded, its lights the shaded rows, solved."""
    at = {n: (x + 1, y + 1) for y, row in enumerate(ROWS) for x, n in enumerate(row)}
    marks = [{"x": x, "y": y, "shaded": True} for y in range(1, 5) for x in range(1, 5)]
    for letter, n in starts:
        next(m for m in marks if (m["x"], m["y"]) == at[n])["text"] = letter
    return {
        "id": "listener-3257", "number": 3257,
        "preamble": SAID, "marked": marks, "dimensions": {"cols": 6, "rows": 6},
        "entries": [{"number": y, "direction": "across", "position": {"x": 1, "y": y}, "length": 4,
                     "solution": "".join(PATH[n - 1] for n in row)} for y, row in enumerate(ROWS, 1)],
        "offGrid": [{"label": label, "clue": {"text": "A knight"}, "solution": word}
                    for label, word in zip("abc", ("ABCDE", "FGHIJ", "KLMNOP"))],
        "source": {}, "solutions": {"origin": "published", "visits": {"rows": rows}}}


def of(puzzle, rows=ROWS):
    held = {(e["position"]["x"] + k, e["position"]["y"]): ch for e in puzzle["entries"] for k, ch in enumerate(e["solution"])}
    return N.answers(puzzle, held, rows)


solved = page()
got, why = of(solved)
check("each clue has the letters from its own square to the next clue's", why is None and list(got.values()) == ["ABCDE", "FGHIJ", "KLMNOP"])
check("the filed page has no fault", N.faults(solved) == [])
check("without the numbers nothing is answered", "no two readers" in of(solved, None)[1])
swapped = copy.deepcopy(ROWS)
swapped[0][0], swapped[1][1] = 6, 1
check("two numbers changed about are no magic square", "row 1 adds up to" in of(solved, swapped)[1])
check("nor is a number twice", "each once" in of(solved, [[1, 1, 14, 4], *ROWS[1:]])[1])
check("nor a row short", "4 rows of 4" in of(solved, ROWS[:3])[1])
check("letters out of the clues' order are refused", "not their order from 1" in of(page((("a", 1), ("b", 11), ("c", 6))))[1])
check("so is a first letter that is not at 1", "not their order from 1" in of(page((("a", 2), ("b", 6), ("c", 11))))[1])
check("and a clue no square shows the letter of", "each once" in of(page((("a", 1), ("b", 6))))[1])

wrong = copy.deepcopy(solved)
wrong["offGrid"][1]["solution"] = "FGHIX"
check("another answer is a fault", "FGHIX" in "".join(N.faults(wrong)))
check("the numbers on a page that asks for none are one", N.faults({**solved, "preamble": "A grid."}) != [])
check("a page without them has none", N.faults({**solved, "solutions": {"origin": "model"}}) == [])
check("no other page is answered by it", of({**solved, "preamble": "A grid."}) == ({}, None))
check("a square not all shaded is none", N.stated({**solved, "marked": solved["marked"][1:]}) is None)
check("no paper printed them where the answers are a model's", any("solutions.visits" in f for f in provenance.check(
    {**solved, "solutions": {**solved["solutions"], "origin": "model"}})))
one = {"grid": [], "visits": ROWS}
check("two readers alike give the numbers", N.typed({"a": [one], "b": [{"visits": swapped}], "c": [one]}) == ROWS)
check("one alone does not", N.typed({"a": [one], "b": [{"visits": swapped}], "c": [{}]}) is None)
print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
