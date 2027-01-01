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
import ring_lights
import solve_packet
import typed_boards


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
# Three hexagons in a row over two, and three triangles under a numbered corner.
HEX = {"id": "hex-1", "dimensions": {"cols": 3, "rows": 2}, "lightPaths": "line",
       "board": {"shape": "hex", "bars": [[1, 0, 2, 0]]}, "blank": ["...", "..o"],
       "squareLabels": [["1", "2", ""], ["", "", ""]],
       "entries": [light(1, "across", 0, 0, 2), light(2, "down", 1, 0, 2, [(1, 0), (0, 1)])]}
TRIANGLE = {"id": "triangle-1", "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line",
            "board": {"shape": "triangle", "columns": True}, "blank": ["o..", "...", "..o"], "startHidden": True,
            "squareLabels": [["", "", ""], ["", "1", ""], ["", "", ""]],
            "entries": [light(1, "across", 1, 0, 6, [(1, 0), (2, 0), (2, 1), (1, 2), (0, 2), (0, 1)])]}


OCTAGON = {"id": "octagon-1", "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "board": {"shape": "octagon"},
           "squareLabels": [["1", "2", "3"], ["4", "", ""], ["5", "", ""]],
           "entries": [light(1, "across", 0, 0, 3), light(4, "across", 0, 1, 3), light(5, "across", 0, 2, 3),
                       light(1, "down", 0, 0, 3), light(2, "down", 1, 0, 3), light(3, "down", 2, 0, 3)]}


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


for p in (ROUND, DIAMOND, HEX, TRIANGLE, OCTAGON):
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
refuses(HEX, "a step between squares that only touch in a square grid", "share no side",
        lambda p: p["entries"].append(light(3, "down", 0, 0, 2, [(0, 0), (1, 1)])))
refuses(HEX, "a bar between squares apart", "is not between two squares", lambda p: p["board"].update(bars=[[0, 0, 2, 0]]))
refuses(HEX, "a bar off the page", "is not between two squares", lambda p: p["board"].update(bars=[[2, 0, 2, 1]]))
refuses(HEX, "rings", "a hex board has no rings", lambda p: p["board"].update(rings=[3, 3]))
refuses(HEX, "bars of a square grid", "bars in `board`", lambda p: p.update(bars=["r..", "..."]))
refuses(TRIANGLE, "a drawn corner with no number", "no number, and is not blank", lambda p: p.update(blank=["...", "...", "..o"]))
refuses(DIAMOND, "numbers along the rows", "line by line",
        lambda p: p.update(squareLabels=[["1", "2", "3"], ["4", "", ""], ["5", "", ""]]))
refuses(DIAMOND, "rings on a diamond", "no rings", lambda p: p["board"].update(rings=[3, 3, 3]))
refuses(OCTAGON, "bars", "draws its bars nowhere", lambda p: p.update(bars=["r..", "...", "..."]))
refuses(OCTAGON, "columns", "a octagon board has no columns", lambda p: p["board"].update(columns=True))
refuses(OCTAGON, "lines that state no squares", "off the slant", lambda p: p.update(openGrid={"way": "straight"}))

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

# A page of hexagons goes the same way: here two numbers side by side with a light round each, three rows of 3, 4 and 3
# hexagons (the lights of 1 and 2 share the two between them), then the same squares with lights between numbers.
ROWS = [[2, ". . ."], [1, ". 1 2 ."], [2, ". . ."]]
RINGED = {"shape": "hex", "lines": ROWS, "italic": [2]}
WORDS = {name: {"clues": {"1": {"clue": "First", "enum": None}, "2": {"clue": "Second", "enum": None}},
                "labels": {}, "preamble": ""} for name in ("one", "two")}
body, why = made(seen=(RINGED, RINGED), typed_=WORDS)
check("a typed page of hexagons is held for nothing", why is None and faults({"id": "hex-2", **body}) == [])
check("a light goes round each number, its start unknown", body["startHidden"] and [
      (e["number"], e["length"], len({(c["x"], c["y"]) for c in e["cells"]})) for e in body["entries"]]
      == [(1, 6, 6), (2, 6, 6)])
check("a clue printed in italics says so", body["entries"][1]["clue"]["italics"] == [{"at": 0, "length": 6}])
check("a number no clue leads to has an unclued light", len(made(
      seen=({**RINGED, "unclued": [2], "italic": []},) * 2,
      typed_={k: {**t, "clues": {"1": t["clues"]["1"]}} for k, t in WORDS.items()})[0]["unclued"]) == 1)
check("a number with no clue holds the page", "not the same" in made(seen=(RINGED, RINGED), typed_={
      k: {**t, "clues": {"1": t["clues"]["1"]}} for k, t in WORDS.items()})[1])

CROSSED = {"shape": "hex", "lines": [[2, "1 . 2"], [1, "3 . 4 5"], [2, "6 . 7"]], "cuts": [[4, 5]]}
NAMED = {name: {"clues": {"1": {"clue": "Over two", "enum": count}, "3": {"clue": "Three", "enum": "3"}},
                "labels": {"1": f"1{dash}2 and 6{dash}7", "3": f"3{dash}4"}, "preamble": ""}
         for name, dash, count in (("one", "-", "2 words: 3, 3"), ("two", " \u2014 ", "3,3"))}
body, why = made(seen=(CROSSED, CROSSED), typed_=NAMED)
check("a page whose clues name two numbers is held for nothing", why is None and faults({"id": "hex-3", **body}) == [])
check("its lights run from the one number to the other, an answer over two of them linked",
      [(e["label"], e["length"], e["clue"], e.get("group")) for e in body["entries"]]
      == [("1-2", 3, {"text": "Over two", "enumeration": "3,3"}, ["1-across", "6-across"]),
          ("3-4", 3, {"text": "Three", "enumeration": "3"}, None), ("6-7", 3, {"text": "See 1"}, None)])
check("a thick side stands between two numbers", body["board"]["bars"] == [[2, 1, 3, 1]])
BENT = {name: {**t, "labels": {**t["labels"], "3": "2-6"}} for name, t in NAMED.items()}
check("two numbers in no line hold the page", "no straight line" in made(seen=(CROSSED, CROSSED), typed_=BENT)[1])


# ---- Rings whose lines do not meet, a ring for the clues' numbers, dots and circles.
def typed_page(names, count=lambda name: None):
    names = list(names)
    return {who: {"clues": {n: {"clue": f"Clue {n}", "enum": count(n)} for n in names}, "labels": {}, "preamble": ""} for who in ("one", "two")}


def every(puzzle):
    """The faults of the checks that read a board, its loose lines and its headings."""
    flags = []
    for ask in (pi.check_paths, pi.check_grid, pi.check_loose, pi.check_clue_groups, pi.check_extra_cells):
        ask(puzzle, flags)
    return [why for _, _, why in flags]


TURNED = {"rings": [8, 8, 4, 2], "turned": [0, 0, 1, 1], "numberRing": True, "dots": [[0, 4], [0.5, 0.5]]}
body, why = made(seen=(TURNED, TURNED), typed_=typed_page(map(str, range(1, 9)), lambda n: "3"))
RING = {"id": "round-3", **(body or {})}
check("a page with a ring for the clues' numbers is held for nothing", why is None and every(RING) == [])
check("the ring is no row, and the dots are counted from the row inside it", RING["dimensions"] == {"cols": 8, "rows": 3}
      and RING["board"] == {"shape": "round", "rings": [8, 4, 2], "turned": [0, 1, 1], "numberRing": True}
      and RING["drawn"] == [{"points": [[0, 3]]}, {"points": [[0.5, -0.5]]}])
check("a radius runs through the turned squares, over the top", [[x for x, _ in apply_solution.groups.cells(e)] for e in RING["entries"][:3]]
      == [[0, 7, 5], [1, 1, 1], [2, 1, 1]])
check("which clue is for which radius is not told", all(e["unnumbered"] and e["clue"] == {"lines": []} for e in RING["entries"])
      and [o["label"] for o in RING["offGrid"]] == [str(n) for n in range(1, 9)] and not any(map(any, RING["squareLabels"])))
refuses(RING, "a radius that takes the next square of a turned ring", "no radius runs through",
        lambda p: p["entries"][2].update(cells=[{"x": 2, "y": 0}, {"x": 3, "y": 1}, {"x": 1, "y": 2}]))
refuses(RING, "a square the turned ring has not", "is inside the square held at",
        lambda p: p["entries"][0]["cells"].__setitem__(1, {"x": 0, "y": 1}))
refuses(RING, "a turn as wide as a square", "how many columns past the top", lambda p: p["board"].update(turned=[0, 2, 1]))
refuses(RING, "a number ring over clues not numbered in turn", "not numbered 1 to 8", lambda p: p["offGrid"][0].update(label="9"))
refuses(RING, "a dot outside the number ring", "off the round board", lambda p: p["drawn"].append({"points": [[0, -2]]}))
# A ring of four whose last square, which runs over the top, is cut in two (Listener 3689 has two such in a ring of 15).
HALVED = {**TURNED, "cut": {"2": [8]}}
body, why = made(seen=(HALVED, HALVED), typed_=typed_page(map(str, range(1, 9)), lambda n: "3"))
CUT = {"id": "round-6", **(body or {})}
check("a page some of whose squares are cut in two is held for nothing", why is None and every(CUT) == [] and CUT["board"]["halved"] == [[7, 1]])
check("a radius runs through the half under it", [[x for x, _ in apply_solution.groups.cells(CUT["entries"][n])] for n in (0, 7)]
      == [[0, 0, 5], [7, 7, 5]])
refuses(CUT, "a radius that takes the other half", "no radius runs through", lambda p: p["entries"][0]["cells"].__setitem__(1, {"x": 7, "y": 1}))
refuses(CUT, "the whole of a square that is cut", "is inside the square held at", lambda p: p["board"].pop("halved"))
refuses(CUT, "a cut where no square begins", "no square of ring 1 begins at column 2", lambda p: p["board"]["halved"].append([2, 1]))
refuses(CUT, "a cut of a square one column wide", "which no line halves", lambda p: p["board"]["halved"].append([2, 0]))
refuses(CUT, "a cut named twice", "or one twice", lambda p: p["board"]["halved"].append([7, 1]))
halves = CUT["board"]
check("the squares of a cut ring go round in turn", ring_lights.ring_squares(halves, 8, 1) == [1, 3, 5, 7, 0]
      and [ring_lights.round_from(halves, 8, 7, 1, n) for n in (-1, 0, 1, 2)] == [5, 7, 0, 1])
check("a bar before a half ends the light of the square before it", [[c["x"] for c in lit["cells"]] for lit in typed_boards.ring_lights(
    [".", ".", ".", ".", ".", "r", ".", "r"], 1, ring_lights.ring_squares(halves, 8, 1))] == [[7], [0, 1, 3, 5]])
for what, reading, said in (("a cut where no square begins", {**TURNED, "cut": {"2": [3]}}, "no square of ring 1 begins at column 2"),
                            ("a number ring with something in it", {**TURNED, "circled": {"0": [1]}}, "has nothing in it"),
                            ("a turn that is not one for each ring", {**TURNED, "turned": [0, 0, 1]}, "does not say for each ring")):
    got = made(seen=(reading, reading), typed_=typed_page(map(str, range(1, 9))))
    check(f"a page is held for {what}", got[0] is None and said in got[1])
body, why = made(circled={"1": [2], "2": [1]}, marked={"1": {"2": "x"}})
check("a circle stands in its square, beside a letter where there is one", why is None and body["marked"]
      == [{"x": 1, "y": 1, "text": "x", "circle": True}, {"x": 0, "y": 2, "circle": True}])

# ---- Two clues for each two radii, which for which being the solver's to find; an answer may go outwards.
PAIRED = {"rings": [4] * 6, "unclued": [1], "pairs": True}
body, why = made(seen=(PAIRED, PAIRED), typed_=typed_page(("1", "1-2", "3", "3-2"), lambda n: "6"))
PAIRS = {"id": "round-4", "preamble": "Answers go inwards or outwards.", **(body or {})}
check("a page of pairs is held for nothing, one circle in six being enough to check radii", why is None and every(PAIRS) == [])
check("each clue says the two radii it may be for", [(o["label"], o["among"]) for o in PAIRS["offGrid"]]
      == [("1", ["1-down", "2-down"])] * 2 + [("3", ["3-down", "4-down"])] * 2)
check("a page of pairs is held for a clue short", "not two for each two" in made(
      seen=(PAIRED, PAIRED), typed_=typed_page(("1", "1-2", "3")))[1])


def filled(lines, first=("ABCDEF", None)):
    """What the fill that gives the four radii the clue `lines` is told, and the puzzle it leaves."""
    p, words = copy.deepcopy(PAIRS), [first, ("GHIJKL", "LKJIHG"), ("MNOPQR", None), ("STUVWX", None)]
    fill = {f"{n}-down": {"answer": word, "line": k, **({"from": frm} if frm else {})}
            for n, (k, (word, frm)) in enumerate(zip(lines, words), 1)}
    return p, fill, apply_solution.loose_fill(p, fill)[1]


p, fill, said = filled([2, 1, 3, 4])
check("a fill says which clue of the two is for which radius", said == [] and [e["clue"]["lines"] for e in p["entries"]] == [[2], [1], [3], [4]])
check("a clue's answer is the word clued, not as it is entered outwards", fill["1-offgrid"]["answer"] == "LKJIHG")
steps, said = apply_solution.fill_alterations(p, fill, {"2-down": "GHIJKL"}, {"2-down": "LKJIHG"})
check("an answer entered outwards is filed as reversed", not said and steps == {"2-down": {"from": "LKJIHG", "steps": [{"op": "reversal"}]}})
check("a clue of the next pair is refused", any("not one of those the page gives it" in why for why in filled([3, 1, 2, 4])[2]))
lost = copy.deepcopy(PAIRS)
lost["offGrid"][0]["among"] = ["1-down", "3-down"]
check("lines that share only some of their lights are refused", any("not one for each" in why for why in pi.loose_faults(lost)))

# ---- A barred round grid: its lights are read off its bars.
BARRED = {"rings": [8] * 4, "bars": {"0": [3, 7], "2": [1]}, "inner": {"0": [1]}, "numbers": {"0": [2, 3, 4, 5, 6, 7, 8], "1": [1], "2": [1]},
          "headings": ["ARCS", "RADIALS"]}
NAMES = ["2", "6", "9", *(k for k in ("1", "2-2", "3", "4", "5", "6-2", "7", "8"))]
body, why = made(seen=(BARRED, BARRED), typed_=typed_page(NAMES))
check("a barred round page is held for nothing", why is None and every({"id": "round-5", **body}) == [])
check("its arcs run from bar to bar, one over the top, and its radials to a bar or the hub",
      [(e["number"], e["direction"], e["length"]) for e in body["entries"]]
      == [(1, "down", 4), (2, "across", 4), (2, "down", 4), (3, "down", 4), (4, "down", 4), (5, "down", 4), (6, "across", 4),
          (6, "down", 4), (7, "down", 4), (8, "down", 3), (9, "across", 8)]
      and [c["x"] for c in body["entries"][6]["cells"]] == [6, 7, 0, 1])
check("a clue typed 6-2 is the radial's", body["entries"][6]["clue"]["text"] == "Clue 6" and body["entries"][7]["clue"]["text"] == "Clue 6-2")
check("its two headings are the page's", [(g["heading"], len(g["lights"])) for g in body["clueGroups"]] == [("ARCS", 3), ("RADIALS", 8)])
for what, reading, said in (("a number missing", {**BARRED, "numbers": {**BARRED["numbers"], "2": []}}, "no number is printed"),
                            ("a number too many", {**BARRED, "numbers": {**BARRED["numbers"], "1": [1, 2]}}, "no light starts"),
                            ("a thick line on the hub", {**BARRED, "inner": {"3": [1]}}, "no square with another inside")):
    got = made(seen=(reading, reading), typed_=typed_page(NAMES))
    check(f"a barred round page is held for {what}", got[0] is None and said in got[1])

WIDER = {**BARRED, "rings": [8, 8, 8, 4]}
body, why = made(seen=(WIDER, WIDER), typed_=typed_page(NAMES))
check("the radials of a barred round grid go two to a wider square on the hub", why is None and every({"id": "round-6", **body}) == []
      and [e["cells"][-1] for e in body["entries"] if e["number"] in (3, 4) and "cells" in e] == [{"x": 2, "y": 3}]
      and [e["length"] for e in body["entries"] if e["number"] in (3, 4)] == [4, 4])
ASTRIDE = {**BARRED, "rings": [8, 8, 4, 4], "turned": [0, 0, 0, 1]}
got = made(seen=(ASTRIDE, ASTRIDE), typed_=typed_page(NAMES))
check("a barred round page is held where a square lies over two inside it", got[0] is None and "lies over two" in got[1])

# ---- What a solve is told.
said = "\n".join(solve_packet.board_lines(RING))
check("the packet says how a round grid lies, its dots and its outer ring", "THE GRID IS ROUND" in said and '"from": "CAT"' in said
      and "numbers of the clues" in said and "0,3 0.5,-0.5" in said and solve_packet.board_lines(DIAMOND) == [])
check("and the lights a clue may be for", "goes in one of 1-down, 2-down" in "\n".join(solve_packet.line_lines(PAIRS)))

# Numbered radii, and a ring whose words, bar to bar, are clued under a heading of their own with no number (Listener 3954).
ROTARY = {"rings": [6, 6], "bars": {"1": [1, 5]}, "looseRings": [1], "headings": ["RADIAL", "ROTARY"]}
ROTARY_READ = {name: {"clues": {**{str(n): {"clue": f"Clue {n}", "enum": "2"} for n in range(1, 7)},
                                "unnumbered-1": {"clue": "Pair", "enum": "2"}, "unnumbered-2": {"clue": "Four", "enum": "4"}},
                      "labels": {}, "preamble": ""} for name in ("one", "two")}
body, why = made((ROTARY, ROTARY), ROTARY_READ)
check("a ring's clues with no number are loose lines under their heading, and its words bar to bar are lights of no number",
      why is None and faults({"id": "round-3", **body}) == [] and [o.get("heading") for o in body["offGrid"]] == ["ROTARY", None]
      and sorted(e["length"] for e in body["entries"] if e.get("unnumbered")) == [2, 4], why or body)
ROTARY_READ["one"]["clues"]["unnumbered-2"]["enum"] = ROTARY_READ["two"]["clues"]["unnumbered-2"]["enum"] = "3"
check("and are held where they are not as long as the words between the bars",
      "letters long" in (made((ROTARY, ROTARY), ROTARY_READ)[1] or ""))

INSERTED = {"rings": [6, 6], "bars": {"1": [1, 5]}, "looseRings": [1], "inserted": 2, "lights": {"3": [0, 0, "down", 2], "4": [2, 1, "down", -2]}, "dots": [[2.5, 1.5]]}
INSERTED_READ = {name: {"clues": {"1": {"clue": "One", "enum": "1"}, "2": {"clue": "Three", "enum": "3"},
                                  "3": {"clue": "In", "enum": "2"}, "4": {"clue": "Out", "enum": "2"}},
                        "labels": {"2": "2*"}, "preamble": ""} for name in ("one", "two")}
body, why = made((INSERTED, INSERTED), INSERTED_READ)
check("clues each one letter short of the ring's words are loose lines with their numbers and stars, the radii lights",
      why is None and faults({"id": "round-4", **body}) == [] and [o["label"] for o in body["offGrid"]] == ["1", "2*"]
      and sorted(e["length"] for e in body["entries"] if e.get("unnumbered")) == [2, 4], why or body)
INSERTED_READ["one"]["clues"]["2"]["enum"] = INSERTED_READ["two"]["clues"]["2"]["enum"] = "4"
check("and are held where a word is as long as its light", "letters long" in (made((INSERTED, INSERTED), INSERTED_READ)[1] or ""))

# ---- What a round page may print beside plain radii (the seen row's ringClues, names, groups, shaded and sectors).
def round_page(row, **clues):
    """`row` filed from two readers' `clues` {key: (words, count)}, `label` theirs by key: (body, why)."""
    labels = clues.pop("labels", {})
    return made((row, row), {who: {"clues": {k: {"clue": c, "enum": n} for k, (c, n) in clues.items()}, "labels": labels, "preamble": ""}
                             for who in ("one", "two")})


SIX = {str(n): (f"Clue {n}", None) for n in range(1, 7)}
body, why = round_page({"rings": [6] * 3, "ringClues": {"1": {"heading": "RING", "clues": {"a": "a", "b": "b"}}}, "unclued": [2]}, **SIX, a=("Left", None), b=("Right", None))
check("a ring clued with no word of where each answer begins is an open chain, its clues loose lines",
      why is None and every({"id": "round-7", **body}) == [] and [(o["label"], o.get("heading")) for o in body["offGrid"]] == [("a", "RING"), ("b", None)]
      and [(e["length"], e["direction"]) for e in body["entries"] if e.get("chain") == "open"] == [(6, "across")], why)
check("and it is held where a ring's clue is not typed", "`ringClues`" in (round_page(
    {"rings": [6] * 3, "ringClues": {"1": {"clues": {"a": "a", "c": "c"}}}}, **SIX, a=("Left", None))[1] or ""))
starred = {**SIX, "3": ("Clue 3", None)}
body, why = round_page({"rings": [6] * 3, "unclued": [0, 1, 2]}, **starred, labels={"3": "3R*", "4": "4*"})
check("a radius keeps the R and the star printed at its clue, its number alone in the grid", why is None and every({"id": "round-8", **body}) == []
      and {e["number"]: e.get("label") for e in body["entries"]} == {1: None, 2: None, 3: "3R*", 4: "4*", 5: None, 6: None}, why)
wrong = copy.deepcopy(body)
wrong["entries"][2]["label"] = "5R*"
check("a label of another radius is refused", every({"id": "round-8", **wrong}) != [])
SPLIT = {"rings": [6] * 3, "unclued": [0, 1, 2], "groups": [["1-3", [1, 2, 3], ["g1", "g2", "g3"]], ["4-6", [4, 5, 6], ["h1", "h2", "h3"]]]}
said_ = {f"{g}{n}": (f"Clue {g}{n}", None) for g in "gh" for n in (1, 2, 3)}
body, why = round_page(SPLIT, **said_)
check("clues printed for a few radii together go in one of those", why is None and every({"id": "round-9", **body}) == []
      and [o["among"] for o in body["offGrid"]][::3] == [["7-down", "8-down", "9-down"], ["10-down", "11-down", "12-down"]], why)
few = {**SPLIT, "groups": [["1-3", [1, 2, 3], ["g1", "g2"]], ["4-6", [4, 5, 6], ["h1", "h2"]]]}
said_ = {k: c for k, c in said_.items() if k[1] != "3"}
body, why = round_page(few, **said_)
short = "4 clue lines" if body is None else " ".join(every({"id": "round-10", **body}))
check("a radius short of a clue is a fault, unless the preamble counts it unclued", "clue lines" in (why or short)
      and every({"id": "round-10", **body, "preamble": "The two unclued radial answers are linked."}) == [], why or short)
body, why = round_page({"rings": [6] * 3, "shaded": {"0": [2, 4]}, "sectors": list("ABCDEF"), "unclued": [0, 1, 2]}, **SIX)
check("a shaded square is marked, and the rim's names are the board's", why is None and every({"id": "round-11", **body}) == []
      and [(m["x"], m["y"]) for m in body["marked"] if m.get("shaded")] == [(1, 0), (3, 0)] and body["board"]["sectors"] == list("ABCDEF"), why)

# Radii that run on from the innermost ring to the outermost, and words named by their place in a ring.
WRAPPED = {"rings": [6] * 3, "wraps": True, "marked": {"1": {"3": "B"}}, "unclued": [0],
           "lights": {"1": [0, 1, "down", 3], "2": [4, 2, "down", -3], "3": [5, 0, "down", 3], "2a": [2, 1, "across", 4], "2b": [0, 1, "across", 2]}}
body, why = round_page(WRAPPED, **{k: (f"Clue {k}", None) for k in ("1", "2", "3", "2a", "2b")})
wrapped = {"id": "round-13", "preamble": "The three spaces must be considered continuous.", **(body or {})}
check("a radius runs on from the innermost ring to the outermost", why is None and every(wrapped) == []
      and [[c["y"] for c in e.get("cells", [])] for e in body["entries"]][:3] == [[1, 2, 0], [2, 1, 0], []], why or every(wrapped))
check("the words of a ring have their place in it as their labels", [e.get("label") for e in body["entries"]] == [None, None, None, "2a", "2b"])
check("a board whose radii wrap says so in its preamble", any("considered continuous" in f for f in every({**wrapped, "preamble": ""})))
gap = copy.deepcopy(wrapped)
gap["entries"][3]["length"] = 3
check("and the words named in a ring fill it", any("do not fill it" in f for f in every(gap)))
check("an ordinary round page wraps no radius", any("does not go straight in" in f for f in every({**wrapped, "board": {"shape": "round"}})))

# A radius numbered at the hub and read outwards, and one answer over two lights.
OUTWARD = {"rings": [6] * 3, "bars": {"1": [1, 4]}, "lights": {"2": [1, 2, "down", -3], "7": [0, 1, "across", 3], "8": [5, 1, "across", -3]}, "linked": {"7": ["8"]}, "unclued": ["8"]}
clued = {str(k): (f"Clue {k}", "6" if k == 7 else None) for k in range(1, 8)}
body, why = round_page(OUTWARD, **clued)
by_id = {f"{e['number']}-{e['direction']}": e for e in (body or {"entries": []})["entries"]}
check("a radius numbered at the hub is read outwards", why is None and every({"id": "round-14", **body}) == []
      and [c["y"] for c in by_id["2-down"]["cells"]] == [2, 1, 0], why or every({"id": "round-14", **body}))
check("one answer over two lights is clued at the first", why is None and by_id["7-across"]["group"] == ["7-across", "8-across"]
      and by_id["8-across"]["clue"]["text"] == "See 7", why)
check("and is held where both lights have a clue of their own", "one answer over lights" in (round_page(
    {**OUTWARD, "unclued": []}, **clued, **{"8": ("Another", None)})[1] or ""))
body, why = round_page({**OUTWARD, "unclued": []}, **clued, **{"8": ("See Circular 7.", None)})
check("a page's own pointer at the other light is the words it keeps", why is None
      and [e["clue"]["text"] for e in body["entries"] if e["number"] == 8] == ["See Circular 7."], why)
body, why = round_page({"rings": [6] * 3, "sectors": ["I", "II"], "bars": {"0": [1]}, "unclued": [1, 2],
                        "lights": {"1": [0, 0, "across", 6], **{str(100 + n): [n, 0, "down", 3] for n in range(6)}},
                        "groups": [["I", [100, 101, 102], ["I", "I-2", "I-3"]], ["II", [103, 104, 105], ["II", "II-2", "II-3"]]]},
                       **{k: (f"Clue {k}", None) for k in ("1", "I", "I-2", "I-3", "II", "II-2", "II-3")})
check("words with numbers go round a grid whose radii are clued by sector", why is None and every({"id": "round-15", **body}) == []
      and body["squareLabels"][0] == ["1", *[""] * 5], why or every({"id": "round-15", **body}))

# A word read anticlockwise, and a ring cut finer than the one outside it.
back = {**copy.deepcopy(ROUND), "entries": [*ROUND["entries"], light(5, "across", 1, 1, 3, [(1, 1), (0, 1), (3, 1)])]}
back["squareLabels"][1][1] = "5"
check("a light may go round its ring anticlockwise", pi.board_faults(back) == [])
back["entries"][-1]["cells"] = [{"x": x, "y": 1} for x in (1, 0, 1)]
check("and not turn about on the way", any("not the next square" in why for why in pi.board_faults(back)))
FINER = {"id": "round-12", "dimensions": {"cols": 4, "rows": 3}, "lightPaths": "line", "board": {"shape": "round", "rings": [4, 2, 4]},
         "squareLabels": [["1", "", "2", ""], [""] * 4, [""] * 4], "entries": [light(1, "down", 0, 0, 3), light(2, "down", 2, 0, 3)]}
check("a ring may be cut finer than the one outside it", not any("is not a count" in why for why in pi.board_faults(FINER)))
FINER["dimensions"]["cols"], FINER["board"]["rings"] = 6, [6, 2, 3]
check("but only where one is a whole share of the other", any("is not a count" in why for why in pi.board_faults(FINER)))

sys.exit(1 if fails else 0)
