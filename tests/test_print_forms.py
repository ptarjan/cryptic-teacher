#!/usr/bin/env python3
# What a printed solution shows of its own form: words under a `numeric` mark, lines read off the grid, a numerical of few lights
# and answers along the arms of grey cells (hand_answers.in_letters and read_lines, apply_solution.figures_throughout, open_grid.lay_arms).
#
#     python3 tests/test_print_forms.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import sys
import _path  # puts tools/ on sys.path
import apply_solution
import hand_answers as H
import open_grid
import puzzle_paths
from _check import indented as check, fails


def light(number, direction, x, y, size=3, lines=(), text=None):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": size,
            "clue": {"lines": list(lines)} if text is None else {"text": text}}


# A word square clued by sums of its words' letters (Listeners 916, 997), marked `numeric` for its clues
square = {"id": "listener-99999", "number": 99999, "series": "listener", "numeric": True, "looseClues": True,
          "preamble": "Each word is clued by the sum of its letters.", "dimensions": {"cols": 3, "rows": 3},
          "entries": [light(k, way, *at, lines=[k + 1]) for k in (1, 2, 3) for way, at in (("across", (0, k - 1)), ("down", (k - 1, 0)))],
          "offGrid": [{"noAnswer": True, "clue": {"text": "A = 1"}}] + [{"bothWays": True, "label": str(k), "clue": {"text": "= 30"}} for k in (1, 2, 3)]
          + [{"cells": [{"x": k, "y": k} for k in range(3)], "label": "1-9", "clue": {"text": "= 34"}}]}
typed = lambda *grids: {f"r{k}": [{"number": "99,999", "grid": list(g)}, {"number": 99999, "grid": list(g)}] for k, g in enumerate(grids)}
WORDS = ("BIT", "ICE", "TEN")
check("words in every reading undo a numeric mark", H.in_letters(square, typed(WORDS, WORDS)))
check("not where one reader typed a figure", not H.in_letters(square, typed(WORDS, ("B1T", "ICE", "TEN"))))
check("nor on one reading", not H.in_letters(square, {"r": typed(WORDS)["r0"][1:]}))
check("nor in a puzzle that speaks of no words", not H.in_letters({**square, "preamble": "Each clue is a sum."}, typed(WORDS, WORDS)))
check("nor once an entry is answered", not H.in_letters({**square, "entries": [{**square["entries"][0], "solution": "123"}, *square["entries"][1:]]},
                                                        typed(WORDS, WORDS)))
check("nor where squares hold values", not H.in_letters({**square, "squaresHold": "card"}, typed(WORDS, WORDS)))
held = {(x, y): ch for y, row in enumerate(WORDS) for x, ch in enumerate(row)}
check("a word square's lines and a line of squares are read off it", H.read_lines(square, held) == {
    "2-offgrid": "BIT", "3-offgrid": "ICE", "4-offgrid": "TEN", "5-offgrid": "BCN"})
check("a word that reads otherwise down is not", H.read_lines(square, {**held, (2, 0): "D"}) == {
    "3-offgrid": "ICE", "5-offgrid": "BCN"})
check("a filed line stays", "5-offgrid" not in H.read_lines({**square, "offGrid": [*square["offGrid"][:4], {**square["offGrid"][4], "solution": "BCN"}]}, held))
check("a page whose clues have lights gives no lines", H.read_lines({**square, "looseClues": False}, held) == {})

# Six lights of sums make a numerical (Listener 942); six of words, or figures beside them, do not
few = {"id": "listener-99999", "series": "listener", "dimensions": {"cols": 3, "rows": 3}, "entries": [
    light(n, way, *at, text=text) for n, way, at, text in (
        (1, "across", (0, 0), "A."), (4, "across", (0, 1), "√(A² + B²)"), (5, "across", (0, 2), "B - C"),
        (1, "down", (0, 0), "A + 1"), (2, "down", (1, 0), "A × C"), (3, "down", (2, 0), "B."))]}
SUMS = {"1-across": "481", "4-across": "769", "5-across": "128", "1-down": "471", "2-down": "862", "3-down": "198"}
check("six lights of sums in figures make a numerical", apply_solution.figures_throughout(few, SUMS))
check("not where a crossing disagrees", not apply_solution.figures_throughout(few, {**SUMS, "3-down": "199"}))
worded = {**few, "entries": [{**few["entries"][0], "clue": {"text": "Year of the plague"}}, *few["entries"][1:]]}
check("nor with a clue in prose", not apply_solution.figures_throughout(worded, SUMS))
check("nor with a clue lost", not apply_solution.figures_throughout({**few, "entries": [{**few["entries"][0], "clue": {}}, *few["entries"][1:]]}, SUMS))

# Arms out of grey cells, the second clockwise of the first (Listener 4256's squares; 3529's hexagons go by the same walk)
arms = {"dimensions": {"cols": 4, "rows": 4}, "marked": [{"x": 1, "y": 1, "shaded": True}], "printed": [{"x": 1, "y": 1, "letter": "A"}],
        "offGrid": [{"label": "A", "clue": {"text": "5"}}], "openGrid": {"way": "arms"}}
cells = {(x, y): ch for y, row in enumerate(("1234", "5#67", "8901", "2345")) for x, ch in enumerate(row)}
check("the two arms that read an answer are found", open_grid.lay_arms(arms, cells, {"1-offgrid": "6793"}) == ({"1-offgrid": "2,1 3,1 1,2 1,3"}, None))
check("an answer no arms read is refused", "read on 0" in open_grid.lay_arms(arms, cells, {"1-offgrid": "9367"})[1])
twice = {**cells, (1, 0): "5", (2, 1): "5", (3, 1): "5", (1, 2): "5", (1, 3): "5"}
check("so is one that two pairs read", "read on 2" in open_grid.lay_arms(arms, {**twice, (3, 1): "5"}, {"1-offgrid": "555"})[1])
check("and a letter in no grey cell", "0 grey cells" in open_grid.lay_arms({**arms, "printed": []}, cells, {"1-offgrid": "6793"})[1])
# The print of Listener 3529 letters all its grey cells, six of them with letters no clue has
board = json.loads(puzzle_paths.resolve_puzzle("listener-3529").read_text())
rows = ("G5L2Y", "816971P", "O6535J33", "823N6850H", "T2626W1075", "3F9V32Q12I", "A3399U3360", "276K2388C", "M7052B85", "249618S", "R7E1D")
TOLD = {f"{k}-offgrid": word for k, word in enumerate((
    "3226153399", "8511", "88326105", "3228", "158", "215", "7233", "67293", "95816536", "73927052", "39263", "38523", "407", "8169428832",
    "33602597", "96722368", "63651075", "1307207566"), 1)}


def on_board(rows):
    page = {**board, "entries": [{**e, "solution": row} for e, row in zip(board["entries"], rows)]}
    held = {(e["position"]["x"] + k, e["position"]["y"]): ch for e in page["entries"] for k, ch in enumerate(e["solution"])}
    laid, why = open_grid.lay_arms(page, held, TOLD)
    page["offGrid"] = [{**item, "solution": TOLD[f"{k}-offgrid"], "path": (laid or {}).get(f"{k}-offgrid", "")} for k, item in enumerate(board["offGrid"], 1)]
    return why or " / ".join(open_grid.arms_faults(page))


check("a letter no clue has fills a grey cell", on_board(rows) == "")
check("a figure does not", "no clue fills 1,4" in on_board((*rows[:4], "92626W1075", *rows[5:])))
sys.exit(1 if fails else 0)
