#!/usr/bin/env python3
# Squares that hold a whole playing card or a number of two digits (`squaresHold`): the checks pass a right puzzle and refuse each
# wrong copy, a fill is cut at its values, and two lights that cross have to give the whole card alike.
#
#     python3 tests/test_square_values.py
import copy
import sys

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import apply_solution
import full_squares
import puzzle_integrity as pi
import puzzle_schema
import solve_packet
import source_rows
import square_values
from groups import entry_id


def light(number, direction, *cells, **more):
    (x, y), down = cells[0], direction == "down"
    plain = all(at == (x + i * (not down), y + i * down) for i, at in enumerate(cells))
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(cells),
            **({} if plain else {"cells": [{"x": u, "y": v} for u, v in cells]}), "clue": {"text": "2 x 3"}, "solution": None, **more}


#: A card over the corners of which lie the two below it, and a fourth card apart, in no light. The lights' letters stand beside the cards.
CARDS = {"id": "cards-1", "dimensions": {"cols": 3, "rows": 2}, "numeric": True, "squaresHold": "card", "lightPaths": "line",
         "squareLabels": [["", "", ""], ["", "", ""]],
         "board": {"shape": "tiles", "curves": [
             {"points": [[-0.72, 1.44], [0.28, 1.44], [0.28, 3.18], [-0.72, 3.18], [-0.72, 1.44]], "repeat": [{"times": 2, "by": [1.44, 0]}]},
             {"points": [[0, 1.44], [0, 0], [1, 0], [1, 1.44]]}, {"points": [[0.28, 1.73], [0.72, 1.73]]},
             {"points": [[3, 0], [4, 0], [4, 1.73], [3, 1.73], [3, 0]]}],
             "cells": [{"at": [0, 0], "in": [0.5, 0.7]}, {"at": [0, 1], "in": [-0.2, 2], "repeat": [{"times": 2, "at": [1, 0], "by": [1.44, 0]}]},
                       {"at": [2, 0], "in": [3.5, 0.7]}]},
         "drawn": [{"words": "A", "at": [-3, 1], "size": 0.4}, {"words": "B", "at": [-1, -1.9], "size": 0.4}, {"words": "C", "at": [1, -1.9], "size": 0.4}],
         "entries": [light(1, "across", (0, 1), (1, 1), label="A"), light(2, "down", (0, 0), (0, 1), label="B"),
                     light(3, "down", (0, 0), (1, 1), label="C")],
         "unclued": [{"cells": [{"x": 2, "y": 0}], "note": "The card left over"}]}
FILL = {"1-across": "10H/AS", "2-down": "KC10H", "3-down": "K\u2663/a\u2660", "1-unclued": "7D"}
#: Four squares that the page names and has no light through, for numbers that sums give.
SUMS = {"id": "sums-1", "dimensions": {"cols": 2, "rows": 2}, "numeric": True, "squaresHold": "two digits", "looseClues": True, "lightPaths": "line",
        "squareLabels": [["A", "C"], ["B", "D"]], "board": {"shape": "tiles", "points": [[0, 0], [1.4, 0], [1.4, 1], [0, 1]], "cells": [
            {"at": [0, 0], "corners": [0, 1, 2, 3], "repeat": [{"times": 2, "at": [1, 0], "by": [2, 0]}, {"times": 2, "at": [0, 1], "by": [0, 1]}]}]},
        "entries": [light(n, "across", at, label=name, clue={"lines": []}) for n, (name, at) in enumerate(
            (("A", (0, 0)), ("B", (0, 1)), ("C", (1, 0)), ("D", (1, 1))), 1)],
        "offGrid": [{"noAnswer": True, "clue": {"text": "2A = B"}}, {"noAnswer": True, "clue": {"text": "C + D = 99"}}]}


def faults(puzzle):
    flags = []
    for ask in (pi.check_paths, pi.check_grid, pi.check_loose, pi.check_extra_cells):
        ask(puzzle, flags)
    keys = ("squaresHold", "split", "solution:")
    return [why for *_, why in flags] + square_values.faults(puzzle) + full_squares.problems(puzzle) + [
        why for why in puzzle_schema.validate(puzzle_schema.order(copy.deepcopy(puzzle))) if any(key in why for key in keys) and "null" not in why]


def solved(puzzle, fill):
    p = copy.deepcopy(puzzle)
    p["entries"] = [apply_solution.with_split(p, e, fill[entry_id(e)]) for e in p["entries"]]
    for n, light_ in enumerate(p.get("unclued") or (), 1):
        light_.update(apply_solution.with_split(p, light_, fill[f"{n}-unclued"]))
    return p


KNOWN = solved(CARDS, FILL)
#: Listener 2052's Section I and Section II: a clue to the ranks of a light, and one to its suits.
TWICE = {**CARDS, "entries": [{**e, "alsoClued": [{"text": "3 x 5"}]} for e in CARDS["entries"]]}
check("a light has a clue to its ranks and one to its suits", pi.also_clued_faults(TWICE) == [], pi.also_clued_faults(TWICE))
check("but not on a page of numbers alone", pi.also_clued_faults({k: v for k, v in TWICE.items() if k != "squaresHold"}) != [])
TOTALS = solved(SUMS, {"1-across": "12", "2-across": "24", "3-across": "50", "4-across": "49"})
for name, puzzle in {"cards": CARDS, "cards, solved": KNOWN, "sums": SUMS, "sums, solved": TOTALS}.items():
    check(f"a page of {name} passes", faults(puzzle) == [], faults(puzzle))
check("an answer is cut a card a square", [e["split"] for e in KNOWN["entries"]] == ["10H/AS", "KC/10H", "KC/AS"] and KNOWN["entries"][0]["solution"] == "10HAS")
check("and a number of two digits", TOTALS["entries"][0]["split"] == "12")
check("a fill agrees where the lights cross", apply_solution.check_fill(CARDS, FILL)[1:] == (3, []), apply_solution.check_fill(CARDS, FILL)[2])
for what, answer in (("suit", "KC/AH"), ("rank", "KC/2S")):
    check(f"another {what} at a crossing is refused", any("disagree" in why for why in apply_solution.check_fill(CARDS, {**FILL, "3-down": answer})[2]))
check("an answer short of a card is refused", apply_solution.check_fill(CARDS, {**FILL, "3-down": "KC"})[2] != [])
check("a solver is told what a square takes", "PLAYING CARD" in "\n".join(solve_packet.figure_board_lines(CARDS))
      and "TWO DIGITS" in "\n".join(solve_packet.figure_board_lines(SUMS)))


def refuses(what, puzzle, needle, mutate):
    p = copy.deepcopy(puzzle)
    mutate(p)
    said = faults(p)
    check(f"refuses {what}", any(needle in why for why in said), said)


def held(n, **new):
    return lambda p: p["entries"][n].update(new)


refuses("cards in no numerical", CARDS, "goes with numeric", lambda p: p.pop("numeric"))
refuses("cards beside squares said to take several letters", CARDS, "beside fullSquares", lambda p: p.update(fullSquares=[]))
refuses("a kind of value there is none of", CARDS, "squaresHold", lambda p: p.update(squaresHold="domino"))
refuses("a card with no suit", KNOWN, "10 is no card", held(0, solution="10AS", split="10/AS"))
refuses("a card with no rank", KNOWN, "S is no card", held(0, solution="10HS", split="10H/S"))
refuses("a rank there is none of", KNOWN, "1H is no card", held(0, solution="1HAS", split="1H/AS"))
refuses("a letter no card has", KNOWN, "AX is no card", held(0, solution="10HAX", split="10H/AX"))
refuses("an answer with no cut", KNOWN, "cut into its 2 squares", lambda p: p["entries"][0].pop("split"))
refuses("a cut of another length", KNOWN, "cut into its 2 squares", held(0, split="10H/A/S"))
refuses("a cut that is not the answer's", KNOWN, "cut into its 2 squares", held(0, split="10H/AC"))
refuses("a number of one digit", TOTALS, "7 is no number of two digits", held(0, solution="7", split="7"))
refuses("a number that begins with nought", TOTALS, "07 is no number of two digits", held(0, solution="07", split="07"))
NOUGHT = solved({**SUMS, "squaresHold": "00 to 99"}, {"1-across": "07", "2-across": "14", "3-across": "00", "4-across": "99"})
check("a page of 00 to 99 has a 0 before a single digit", faults(NOUGHT) == [] and [e["solution"] for e in NOUGHT["entries"]][::2] == ["07", "00"], faults(NOUGHT))
check("and its solver is told so", "\"07/52\"" in "\n".join(solve_packet.figure_board_lines(NOUGHT)) and "07/52" not in "\n".join(solve_packet.figure_board_lines(SUMS)))
check("a light of several is cut two digits a square", square_values.cut(NOUGHT, "070099") == ["07", "00", "99"])
refuses("a single digit there without its 0", NOUGHT, "7 is no number of two digits", held(0, solution="7", split="7"))
TWENTYTWO = solved({**SUMS, "squaresHold": "1 to 22"}, {"1-across": "7", "2-across": "14", "3-across": "1", "4-across": "22"})
check("a page of 1 to 22 enters a number as it is", faults(TWENTYTWO) == [] and [e["solution"] for e in TWENTYTWO["entries"]] == ["7", "14", "1", "22"], faults(TWENTYTWO))
check("its solver is told so", "FROM 1 TO 22" in "\n".join(solve_packet.figure_board_lines(TWENTYTWO)))
check("its light of several is cut at the strokes", square_values.cut(TWENTYTWO, "1/12/22") == ["1", "12", "22"])
check("and with none a digit a square, never by a guess", square_values.cut(TWENTYTWO, "11222") == ["1", "1", "2", "2", "2"])
ROW = {**TWENTYTWO, "entries": [{**light(1, "across", (0, 0), (1, 0)), "solution": "112", "split": "11/2"}]}
check("a filed answer is laid as its split cuts it", full_squares.laid(ROW, ROW["entries"][0], "112", str) == ["11", "2"])
check("and another answer as its own strokes do", full_squares.laid(ROW, ROW["entries"][0], "1/12", str) == ["1", "12"])
check("numbers all of one digit are cut in the file too", apply_solution.with_split(ROW, light(1, "across", (0, 0), (1, 0)), "8/9").get("split") == "8/9")
refuses("a number past 22", TWENTYTWO, "23 is no number from 1 to 22", held(0, solution="23", split="23"))
THIRTYSIX = solved({**SUMS, "squaresHold": "1 to 36"}, {"1-across": "7", "2-across": "14", "3-across": "1", "4-across": "36"})
check("a page of 1 to 36 takes its numbers alike", faults(THIRTYSIX) == [] and "FROM 1 TO 36" in "\n".join(solve_packet.figure_board_lines(THIRTYSIX)), faults(THIRTYSIX))
refuses("a number past 36", THIRTYSIX, "37 is no number from 1 to 36", held(0, solution="37", split="37"))
for top in (70, 99, 100):
    upto = solved({**SUMS, "squaresHold": f"1 to {top}"}, {"1-across": "7", "2-across": "14", "3-across": "1", "4-across": str(top)})
    check(f"a page of 1 to {top} takes its numbers alike", faults(upto) == [] and f"FROM 1 TO {top}" in "\n".join(solve_packet.figure_board_lines(upto)), faults(upto))
    refuses(f"a number past {top}", upto, f"{top + 1} is no number from 1 to {top}", held(0, solution=str(top + 1), split=str(top + 1)))
TWENTY = solved({**SUMS, "squaresHold": "1 to 20"}, {"1-across": "7", "2-across": "14", "3-across": "1", "4-across": "20"})
check("a page of 1 to 20 takes its numbers alike", faults(TWENTY) == [] and "FROM 1 TO 20" in "\n".join(solve_packet.figure_board_lines(TWENTY)), faults(TWENTY))
refuses("a number past 20", TWENTY, "21 is no number from 1 to 20", held(0, solution="21", split="21"))
#: Listener 1580's words: squares of the duodecimal digits, ten and eleven a square each.
SCALE = "10 and 11 are to be reckoned as digits in the duodecimal scale."
TWELVE = solved({**SUMS, "squaresHold": "0 to 11", "preamble": SCALE}, {"1-across": "0", "2-across": "1", "3-across": "10", "4-across": "11"})
check("a duodecimal page enters ten and eleven a square each", faults(TWELVE) == [] and [e["solution"] for e in TWELVE["entries"]] == ["0", "1", "10", "11"], faults(TWELVE))
check("its solver is told so", "FROM 0 TO 11" in "\n".join(solve_packet.figure_board_lines(TWELVE)))
check("its light of several is cut at the strokes", square_values.cut(TWELVE, "6/9/10/11") == ["6", "9", "10", "11"])
refuses("a number past 11", TWELVE, "12 is no number from 0 to 11", held(0, solution="12", split="12"))
laid = {"preamble": "Each light is a number. " + SCALE}
square_values.lay(laid)
check("the preamble's words make the page one", laid.get("squaresHold") == "0 to 11" and laid.get("numeric") is True, laid)
for said in ("Numbers are in the duodecimal scale.", "10 and 11 are to be reckoned as one digit each.", "Each digit from 0 to 11 appears once."):
    other = {"preamble": said}
    square_values.lay(other)
    check(f"no grant from {said!r}", "squaresHold" not in other and "numeric" not in other, other)
    check(f"and it is refused on {said!r}", any("needs the preamble's words" in why for why in faults({**TWELVE, "preamble": said})))
check("its columns may have names of their own", not any("beside openGrid" in why for why in faults({**TWENTY, "openGrid": {"ownNames": True}})))
check("and its squares no other open way", any("beside openGrid" in why for why in faults({**TWENTY, "openGrid": {"way": "batches"}})))
check("numbers to 22 stand on no such page", any("beside openGrid" in why for why in faults({**TWENTYTWO, "openGrid": {"ownNames": True}})))
refuses("nought where numbers begin at 1", TWENTYTWO, "0 is no number from 1 to 22", held(0, solution="0", split="0"))
refuses("a 0 before a number entered as it is", TWENTYTWO, "07 is no number from 1 to 22", held(0, solution="07", split="07"))
#: A plain square of four: no card board, no names at the squares, and each light has its own clue.
TERMS = {**{k: v for k, v in ROW.items() if k not in ("board", "squareLabels", "lightPaths", "looseClues", "offGrid")},
         "squaresHold": "terms in x", "entries": [light(1, "across", (0, 0), (1, 0)), light(1, "down", (0, 0), (0, 1))]}
SIGNED = solved(TERMS, {"1-across": "8x\u2074/\u22122x", "1-down": "8X4/13"})
check("a term is held with its sign and its power", faults(SIGNED) == [] and [e["split"] for e in SIGNED["entries"]] == ["8X4/-2X", "8X4/13"], faults(SIGNED))
check("its characters are an answer's there, and not on a page of numbers", source_rows.is_grid_answer("8X4-2X", TERMS) and not source_rows.is_grid_answer("8X4-2X", {"numeric": True}))
check("two terms that differ in sign disagree at a crossing", any("disagree" in why for why in apply_solution.check_fill(TERMS, {"1-across": "2X/3", "1-down": "-2X/3"})[2]))
check("its solver is told so", "TERM OF AN EXPRESSION" in "\n".join(solve_packet.figure_board_lines(TERMS)))
for bad in ("0X", "1X", "X1", "-", "4-", "07"):
    refuses(f"{bad} for a term", SIGNED, f"{bad} is no term in x", held(0, solution=bad + "3", split=bad + "/3"))
refuses("an unclued card of no kind", KNOWN, "unclued light 1: D is no card", lambda p: p["unclued"][0].update(solution="D", split="D"))
refuses("a name the page prints nowhere", CARDS, "is not printed at its first square", held(0, label="X"))
refuses("cards that lie apart on a page of letters", CARDS, "share no side", lambda p: (p.pop("squaresHold"), p["entries"].append(
    light(4, "across", (0, 1), (2, 0), label="A2"))))

sys.exit(1 if fails else 0)
