#!/usr/bin/env python3
# A grid that is no rectangle of squares (`board`): puzzle_integrity.board_faults passes a right one and refuses a wrong
# copy, and the path checks take its lights.
#
#     python3 tests/test_board.py
import copy
import os
import sys

from _check import detailed_below as check, fails

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import apply_solution
import file_typed_pages as typed
import puzzle_integrity as pi


def light(number, direction, x, y, length, cells=None, **keys):
    at = {"cells": [{"x": u, "y": v} for u, v in cells]} if cells else {}
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": length, **at,
            "clue": {"text": "A clue"}, "solution": None, **keys}


# Four radii of three rings, the innermost of two squares.
ROUND = {"id": "round-1", "dimensions": {"cols": 4, "rows": 3}, "lightPaths": "line",
         "board": {"shape": "round", "rings": [4, 4, 2], "sectors": ["Bull", "Ram"]},
         "squareLabels": [["1", "2", "3", "4"], [""] * 4, [""] * 4],
         "unclued": [{"cells": [{"x": 0, "y": 2}, {"x": 2, "y": 2}]}],
         "entries": [light(1, "down", 0, 0, 3), light(2, "down", 1, 0, 3, [(1, 0), (1, 1), (0, 2)]),
                     light(3, "down", 2, 0, 3), light(4, "down", 3, 0, 3, [(3, 0), (3, 1), (2, 2)])]}
# Printed line by line down the page: 2 and 3 are the squares below 1, to the left and the right.
DIAMOND = {"id": "diamond-1", "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "board": {"shape": "diamond"},
           "squareLabels": [["1", "3", "5"], ["2", "", ""], ["4", "", ""]],
           "entries": [light(1, "across", 0, 0, 3, label="1R"), light(2, "across", 0, 1, 3, label="2R"),
                       light(4, "across", 0, 2, 3, label="4R"), light(1, "down", 0, 0, 3, label="1L"),
                       light(3, "down", 1, 0, 3, label="3L"), light(5, "down", 2, 0, 3, label="5L")]}


def faults(puzzle):
    flags = []
    pi.check_paths(puzzle, flags)
    return [why for _, _, why in flags]


def refuses(puzzle, what, needle, mutate):
    p = copy.deepcopy(puzzle)
    mutate(p)
    said = faults(p)
    check(f"refuses {what}", any(needle in why for why in said))
    if not any(needle in why for why in said):
        print(f"    said {said}", file=sys.stderr)


for p in (ROUND, DIAMOND):
    check(f"{p['id']} passes check_paths", faults(p) == [])
    check(f"{p['id']} has a coherent grid", apply_solution.check_geometry(p) == [])

refuses(ROUND, "rings that do not share the columns", "not a count for each", lambda p: p["board"].update(rings=[4, 3, 2]))
refuses(ROUND, "too few rings", "not a count for each", lambda p: p["board"].update(rings=[4, 2]))
refuses(ROUND, "sectors that do not share the columns", "3 sectors", lambda p: p["board"].update(sectors=["a", "b", "c"]))
refuses(ROUND, "a light in a square the ring has not", "inside the square held at (0, 2)", lambda p: p["entries"][1].pop("cells"))
refuses(ROUND, "a ring's word there", "unclued light 1: (1, 2)", lambda p: p["unclued"][0]["cells"].append({"x": 1, "y": 2}))
refuses(ROUND, "a mark there", "a mark: (3, 2)", lambda p: p.update(marked=[{"x": 3, "y": 2, "text": "*"}]))
refuses(ROUND, "a radius that turns", "does not go straight in",
        lambda p: p["entries"][1].update(cells=[{"x": 1, "y": 0}, {"x": 1, "y": 1}, {"x": 2, "y": 2}]))
refuses(ROUND, "an arc that skips a square", "not the next square of its ring",
        lambda p: p["entries"].append(light(5, "across", 0, 1, 2, [(0, 1), (2, 1)])))
refuses(ROUND, "a board without line paths", "board goes with", lambda p: p.pop("lightPaths"))
refuses(DIAMOND, "numbers along the rows", "line by line",
        lambda p: p.update(squareLabels=[["1", "2", "3"], ["4", "", ""], ["5", "", ""]]))
refuses(DIAMOND, "rings on a diamond", "no rings", lambda p: p["board"].update(rings=[3, 3, 3]))

LOOSE = copy.deepcopy(ROUND)
LOOSE.update(looseClues=True, squareLabels=[[""] * 4] * 3, offGrid=[{"clue": {"text": f"Clue {n}"}} for n in range(6)])
for e in LOOSE["entries"]:
    e.update(unnumbered=True, clue={"lines": []})
check("radii with no printed number take loose clue lines, some of them a ring's", faults(LOOSE) == [])
refuses(LOOSE, "fewer clue lines than radii", "but 3 clue lines", lambda p: p["offGrid"].__delitem__(slice(3, None)))

# A round page as two readers typed it, with the grid read off its picture, becomes such a puzzle.
SEEN = {"rings": [4, 4, 2], "bars": {"1": [2, 4], "2": [1]}, "unclued": [1, 2], "clues": {"2": "Whole words"}}
READ = {name: {"clues": {"1": {"clue": "Fish", "enum": "hyphenated"}, "2": {"clue": f"Cut {name}", "enum": None},
                         "3": {"clue": "Third", "enum": "3"}, "4": {"clue": "Fourth", "enum": None}},
               "labels": {}, "preamble": ""} for name in ("one", "two")}


def made(seen=(SEEN, SEEN), typed_=READ, **more):
    return typed.board_puzzle(typed_, [{**s, **more} for s in seen])


body, why = made()
check("a typed round page is held for nothing", why is None and faults({"id": "round-2", **body}) == [])
check("its clues are the radii, a cut one in the words seen, a bracket of words kept in the clue",
      [(e["number"], e["direction"], e["length"], e["clue"]) for e in body["entries"]]
      == [(1, "down", 3, {"text": "Fish (hyphenated)"}), (2, "down", 3, {"text": "Whole words"}),
          (3, "down", 3, {"text": "Third", "enumeration": "3"}), (4, "down", 3, {"text": "Fourth"})])
check("a radius runs into the wide square of the ring inside",
      body["entries"][1]["cells"] == [{"x": 1, "y": 0}, {"x": 1, "y": 1}, {"x": 0, "y": 2}])
check("a bar stands where the numbered segment begins", body["bars"] == ["....", "r.r.", "..r."])
check("an unclued circle is cut at its bars, one of them through the top",
      [[c["x"] for c in u["cells"]] for u in body["unclued"]] == [[1, 2], [3, 0], [0, 2]])
body, why = made(marked={"1": {"3": "x"}, "0": {"2": ""}})
check("a marked square stands where its segment begins", why is None and faults({"id": "round-2", **body}) == []
      and body["marked"] == [{"x": 1, "y": 0}, {"x": 2, "y": 1, "text": "x"}])
body, why = made(black={"0": [4]}, clues={"2": "Whole words"},
                 typed_={k: {**v, "clues": {n: c for n, c in v["clues"].items() if n != "4"}} for k, v in READ.items()})
check("a black outer square takes its radius and leaves its circle", why is None
      and [e["number"] for e in body["entries"]] == [1, 2, 3]
      and all({"x": 3, "y": 0} not in u["cells"] for u in body["unclued"]))
for what, got, said in (
        ("one reading of the grid", made(seen=(SEEN,)), "no two readings"),
        ("two that differ", made(seen=(SEEN, {**SEEN, "unclued": [1]})), "no two readings"),
        ("one reader", made(typed_={"one": READ["one"]}), "one reader alone"),
        ("a bar inside a wide square", made(bars={"2": [2]}), "no square of ring 2"),
        ("a mark inside a wide square", made(marked={"2": {"2": "x"}}), "no square of ring 2"),
        ("fewer clues than radii", made(rings=[8, 4]), "not the same"),
        ("differing words", made(clues={}), "differ on clues"),
        ("a label no field holds", made(typed_={**READ, "two": {**READ["two"], "labels": {"2": "2R"}}}), "typed a label")):
    check(f"a round page is held for {what}", got[0] is None and said in got[1])

sys.exit(1 if fails else 0)
