#!/usr/bin/env python3
"""Full squares whose two answers share its letters by a rule of the preamble (tools/paired_squares.py: Listeners 2112, 2208, 2320, 2353)."""
import copy
import sys

import _path  # puts tools/ on sys.path
import full_squares
import paired_squares
from _check import got_want_below as same, fails

TRIANGLES = "Lights are entered on the principle that letters clued once belong to the upper triangle of each square and those clued twice to the lower."
FLEXIBLE = ("All lights contain at least one instance where two consecutive letters must occupy the same square. Where these check with similar "
            "\u2018pairs\u2019 in other lights their order is flexible.")
HALVED = ("Each answer is to be entered in half as many squares as the word contains letters, e.g. nisi as NI/SO, cake as C/K A/E. Four of the squares "
          "contain two letters each, and these eight letters are the block-letters in the above examples. Where a square with two letters is "
          "cross-checked, the two letters may be used (and entered in the diagram) in either order.")


def light(number, direction, x, y, count):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": 2,
            "clue": {"text": "Some words", "enumeration": str(count)}}


def page(says, count=3):
    return {"id": "listener-99999", "preamble": says, "preambleGrants": [{"grants": ["fullSquares"], "words": "each square"}], "fullSquares": [],
            "dimensions": {"cols": 2, "rows": 2},
            "entries": [light(1, "across", 0, 0, count), light(3, "across", 0, 1, count), light(1, "down", 0, 0, count), light(2, "down", 1, 0, count)]}


def laid(*answers):
    return dict(zip(("1-across", "3-across", "1-down", "2-down"), (a.split("/") for a in answers)))


def squares(*holds):
    return [{"x": x, "y": y, "holds": h} for x, y, h in holds]


ONCE, PAIRS = laid("AB/C", "D/EF", "A/DH", "CG/E"), laid("AB/C", "D/FE", "BA/D", "C/EF")
same("letters clued once and twice", full_squares.worked_out(page(TRIANGLES), ONCE, set(ONCE)),
     (squares((0, 0, "AB"), (1, 0, "CG"), (0, 1, "DH"), (1, 1, "EF")), None))
same("pairs in either order", full_squares.worked_out(page(FLEXIBLE), PAIRS, set(PAIRS)), (squares((0, 0, "AB"), (1, 1, "FE")), None))
same("the same fills are refused where the page states no rule", [bool(full_squares.worked_out(page("Fill it."), a, set(a))[1]) for a in (ONCE, PAIRS)],
     [True, True])
same("and under the other's rule", [bool(paired_squares.unproved(page(FLEXIBLE), ONCE)), bool(paired_squares.unproved(page(TRIANGLES), PAIRS))],
     [True, True])
same("a letter that the other answer lacks", paired_squares.unproved(page(TRIANGLES), {**ONCE, "2-down": ["CG", "K"]}),
     "cell (1, 1) takes EF and K, which the preamble's rule does not allow")
same("an answer of another length", paired_squares.unproved(page(TRIANGLES), {**ONCE, "2-down": ["CG", "EK"]}),
     "2-down has 4 letters, and its clue counts 3")
same("a cut that the crossings do not settle", paired_squares.unproved(page(FLEXIBLE), laid("AA/A", "A/AA", "AA/A", "A/AA")),
     "the crossings let 1-across, 1-down, 2-down, 3-across be cut in more ways than one")
same("a light with no pair", paired_squares.unproved(page(FLEXIBLE, 2), laid("A/C", "D/E", "A/D", "C/E")),
     "1-across has no two letters in a square, and the preamble gives every light a pair")

# A word hidden in a clue that the crossings turn away is no rival of the answer.
HELD = {(0, 0): {"1-across": "AB", "1-down": "A"}}
same("the rule turns a word away", [paired_squares.turns_away(p, "1-down", {(0, 0): a}, HELD) for p, a in
                                   ((page(TRIANGLES), "C"), (page(TRIANGLES), "B"), (page("Fill it."), "C"))], [True, False, False])

# A page that halves its answers and prints more of its squares.
CELLS = [(0, 0), (1, 0), (0, 1), (1, 1)]


def halved(*holds):
    return paired_squares.halved_unproved(page(HALVED), {c: {"1-across": h} for c, h in zip(CELLS, holds)}, CELLS[:len(holds)])


same("what the preamble says", (paired_squares.count(page(HALVED)), full_squares.counted(page(HALVED)), full_squares.either_order(page(HALVED)),
                                full_squares.either_order(page(TRIANGLES)), paired_squares.turned(page("Five of the answers are reversed (R)."))),
     (4, {4}, True, False, 5))
same("its squares and their letters", halved("NS", "IO", "CK", "AE"), None)
same("another letter", halved("NS", "IO", "CK", "AT"), "the full squares hold T that the preamble's examples do not, and lack E")
same("too few squares", halved("NS", "IO", "CK"), "the fill makes 3, and the preamble says 4")

# The filed puzzle is held to the same.
filed = copy.deepcopy(page(TRIANGLES))
filed["fullSquares"] = full_squares.worked_out(page(TRIANGLES), ONCE, set(ONCE))[0]
for e in filed["entries"]:
    got = ONCE[f"{e['number']}-{e['direction']}"]
    e.update({"solution": "".join(got), "split": "/".join(got)})
same("a filed page that agrees", full_squares.problems(filed), [])
filed["entries"][3].update({"solution": "CGK", "split": "CG/K"})
same("one wrong letter", any("does not allow" in why for why in full_squares.problems(filed)), True)
sys.exit(1 if fails else 0)
