#!/usr/bin/env python3
"""A cuboid in layers (`openGrid` way "cuboid"), on a small one of 2 by 3 by 4 laid as Listener 4176 is: its lines lie where their numbers
say, and one change breaks each check."""
import copy
import sys

import _path  # puts tools/ on sys.path
import cuboid
import open_grid
import source_rows
from _check import fails
from _check import want_got_args as check

SAID = ("The grid is in the shape of a cuboid, shown as four layers which solvers should imagine stacked in front of one another. From each Width "
        "answer a letter must be omitted wherever it occurs, before entry, running left or right from the indicated cell to the opposite side of its "
        "layer. Each other answer is entered in two parts, in the order given in brackets. The three-letter part is vertical, running up or down from "
        "the indicated cell to the opposite side of its layer. The four-letter part starts at the other indicated cell and runs through the grid from "
        "the front layer to the back or vice versa. The letters omitted from Width answers, in clue order, spell out one word. The title (two words in "
        "total) are spelt out in a continuous path around the edges of the cuboid.")
#: The layers stand in two rows of two, each two squares wide and three high, with a black row and column between.
CORNERS = [(0, 0), (3, 0), (0, 4), (3, 4)]
ROWS = ["..#..", "..#..", "..#..", "#####", "..#..", "..#..", "..#.."]


def page():
    """The page before it is solved."""
    texts = [(4, 1, 4), (0, 5, 3), (3, 6, 2), (4, 4, 5)]    # x, y, number
    names = ["Layer 1 (front)", "Layer 2", "Layer 3", "Layer 4 (back)"]
    lines = [{"heading": "Width", "label": "4", "clue": {"text": "A clue", "enumeration": "3"}},
             {"label": "3", "clue": {"text": "Another", "enumeration": "3"}},
             {"heading": "Height & Depth", "label": "2, 5", "clue": {"text": "A third (3+4)", "enumeration": "7"}}]
    puzzle = {"id": "test-1", "preamble": SAID, "looseClues": True, "lightPaths": "line", "openGrid": {"way": "cuboid"},
              "dimensions": {"cols": 5, "rows": 7}, "squareLabels": [[""] * 5 for _ in range(7)], "entries": open_grid.row_entries(ROWS), "offGrid": lines,
              "marked": [{"x": x, "y": y, "text": str(n)} for x, y, n in texts],
              "drawn": [{"words": name, "at": [x + 1, y - .2]} for name, (x, y) in zip(names, CORNERS)]}
    assert cuboid.lay(puzzle) is None
    return puzzle


def one(what, want, change, of):
    puzzle = copy.deepcopy(of)
    change(puzzle)
    told = open_grid.faults(puzzle)
    check(f"{what}: {told}", True, any(want in why for why in told))


PAGE = page()
check("the page keeps its rules", [], open_grid.faults(PAGE))
#: A number on the right goes left, one at the foot goes up, and one in the back layer comes to the front.
check("the squares of each line", [[(4, 1), (3, 1)], [(0, 5), (1, 5)], [(3, 6), (3, 5), (3, 4), (4, 4), (1, 4), (4, 0), (1, 0)]], cuboid.lines(PAGE)[0])
one("another square", "not the squares their numbers fix: ['4']", lambda p: p["offGrid"][0]["cells"].reverse(), PAGE)
one("a path of its own", "not the squares their numbers fix: ['3']", lambda p: p["offGrid"][1].update(path="0,5 1,5"), PAGE)
one("no squares", "not the squares their numbers fix: ['2, 5']", lambda p: p["offGrid"][2].pop("cells"), PAGE)
one("parts the other way", "a number is not `marked` once", lambda p: (p["offGrid"][2]["clue"].update(text="A third (4+3)"), p["marked"][3].update(y=5)), PAGE)
one("parts of other lengths", "the lengths of its parts", lambda p: p["offGrid"][2]["clue"].update(text="A third (5+2)"), PAGE)
one("a number twice", "a number is not `marked` once", lambda p: p["marked"].append({"x": 0, "y": 0, "text": "4"}), PAGE)
one("layers not numbered", "not numbered from the front to the back", lambda p: p["drawn"].pop(), PAGE)
one("layers back to front", "not numbered from the front to the back", lambda p: p["drawn"][0].update(words="Layer 1 (back)"), PAGE)
one("another key", "takes no `wraps`", lambda p: p["openGrid"].update(wraps=True), PAGE)
for words, what in (("wherever it occurs", "a letter is left out"), ("vice versa", "runs through the layers"), ("stacked", "a cuboid shown as layers"),
                    ("around the edges", "words run round the edges")):
    one(f"a preamble without {words!r}", what, lambda p, words=words: p.update(preamble=p["preamble"].replace(words, "")), PAGE)
one("a preamble of five layers", "counts other layers", lambda p: p.update(preamble=p["preamble"].replace("four layers", "five layers")), PAGE)

#: The letters of each layer, front to back. The path round the edges goes through every square that is in no line.
LAYERS = ["CE/KG/OR", "AT/ET/UN", "BA/AT/HD", "OL/SS/IM"]
ROUND = {"solution": "BACKGROUNDHIMS", "path": "0,4 3,0 0,0 0,1 1,1 1,2 0,2 3,2 4,2 1,6 0,6 3,6 4,6 4,5"}


def solved(layers):
    """A solve of the page: TOE without its O, ART without its R, and a line of seven letters."""
    puzzle = copy.deepcopy(PAGE)
    held = {(left + x, top + y): ch for (left, top), rows in zip(CORNERS, layers) for y, row in enumerate(rows.split("/")) for x, ch in enumerate(row)}
    for e in puzzle["entries"]:
        e["solution"] = "".join(held[e["position"]["x"] + n, e["position"]["y"]] for n in range(e["length"]))
    for item, whole in zip(puzzle["offGrid"], ("TOE", "ART", None)):
        item["solution"] = "".join(held[c["x"], c["y"]] for c in item["cells"])
        if whole:
            item["alteration"] = {"from": whole}
    return {**puzzle, "uncluedPaths": [dict(ROUND)]}


def whole(k, word, count="3"):
    """Line k (from 0) is altered from `word`, which its clue counts."""
    return lambda p: (p["offGrid"][k].update(alteration={"from": word}), p["offGrid"][k]["clue"].update(enumeration=count))


def edges(solution, squares, many="two"):
    return lambda p: (p.update(preamble=p["preamble"].replace("(two words", f"({many} words")), p["uncluedPaths"][0].update(solution=solution, path=squares))


SOLVED, WAY = solved(LAYERS), ROUND["path"].split()
check("the solve keeps them too", [], open_grid.faults(SOLVED))
check("its lines", ["TE", "AT", "ISOLATE"], [item["solution"] for item in SOLVED["offGrid"]])
one("an answer that does not read", "line 3: ISOLATED", lambda p: p["offGrid"][2].update(solution="ISOLATED"), SOLVED)
one("a letter that is left out once of twice", "line 1: TE is not TEE without one letter", whole(0, "TEE"), SOLVED)
one("two letters left out", "line 2: AT is not CART without one letter", whole(1, "CART", "4"), SOLVED)
one("an answer longer than its clue counts", "line 2: ART is not as long", whole(1, "ART", "4"), SOLVED)
one("no whole answer", "line 1: TE is not a word without", lambda p: p["offGrid"][0].pop("alteration"), SOLVED)
one("a line of the other list altered", "goes in whole", whole(2, "ISOLATED", "7"), SOLVED)
one("left-out letters that spell nothing", "the letters left out, OR, are not 2 words", lambda p: p.update(
    preamble=p["preamble"].replace("spell out one word", "spell out two words")), SOLVED)
one("no words round the edges", "a solve has one `uncluedPaths`", lambda p: p.pop("uncluedPaths"), SOLVED)
one("other letters", "does not read along its path", edges("BACKGROUNDHIMA", ROUND["path"]), SOLVED)
one("a path that is no such number of words", "is not fourteen words".replace("fourteen", "14"), edges(ROUND["solution"], ROUND["path"], "fourteen"), SOLVED)
one("a path that stops short", "squares in no line and not on the path", edges("BACKGROUND", " ".join(WAY[:10]), "one"), SOLVED)
one("a path over a face, where no edge is", "does not run from square to touching square", edges("BEC", "0,4 3,1 0,0"), SOLVED)
#: S is beside both of the squares with an M, so the last letters go two ways.
one("a path that goes two ways", "reads 2 ways round the edges", lambda p: None, solved(["CS/KG/OR", "AU/ET/UN", "BT/AT/HD", "PE/MS/IM"]))

check("a clue that counts the whole answer", True, source_rows.count_waived(PAGE, "1-offgrid", [3], 2))
check("another page's does not", False, source_rows.count_waived({**PAGE, "openGrid": {"way": "straight"}}, "1-offgrid", [3], 2))

sys.exit(1 if fails else 0)
