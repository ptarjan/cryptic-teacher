#!/usr/bin/env python3
# Pages of one figure of their own (tools/figure_pages.py): each form lays a made-up page of its kind, the board's checks
# pass it, and a page whose words, clues or row do not fit the figure is held.
#
#     python3 tests/test_figure_pages.py
import copy
import json
import math
import pathlib
import re
import sys

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import curves
import draw_art
import figure_pages
import grid_parts
import groups
import open_grid
import puzzle_integrity as pi
import ring_lights
import square_values
import tiled_pages
import tiles
import two_routes
from apply_solution import check_geometry

BOTH = " They are read clockwise or anticlockwise."


def page(names, preamble, more=""):
    return {"clues": {k: {"clue": f"Clue {k}{more}", "enum": None} for k in names}, "labels": {}, "preamble": preamble}


def lay(typed, row, other=None):
    return tiled_pages.tiled_puzzle({"a": typed, "b": other or typed}, {"shape": "tiles", **row})


def passes(name, typed, row):
    body, why = lay(typed, row)
    check(f"{name}: the page is laid", why is None, why)
    whole = {"id": "listener-9001", "title": "", **body}
    check(f"{name}: the board's checks pass it", tiles.faults(whole) == [] and pi.named_faults(body, body.get("offGrid") or []) == [],
          tiles.faults(whole))
    return body


def held(name, typed, row, why):
    body, said = lay(typed, row)
    check(f"{name} is held", body is None and why in str(said), said)


def cells(e):
    return pi.groups.cells(e)


# Wheels of four quarters over one another: a word of five, its first or last letter in the numbered middle.
said = ("Clue answers, each of five letters, are entered beginning or ending in the numbered centres. The letters in the numbered centres, "
        "read in order, give a quotation." + BOTH)
row = {"wheels": {"rows": [[0, [1, 2]], [0, [3, 4]]]}}
body = passes("wheels", page("1234", said), row)
check("a wheel's light is its four quarters and its middle, which starts or ends it",
      [e["length"] for e in body["entries"]] == [5] * 4 and body["startHidden"] == {"squares": "light", "centre": "end"}
      and cells(body["entries"][0])[-1] == (1, 1))
check("two wheels side by side share a quarter", len(set(cells(body["entries"][0])) & set(cells(body["entries"][1]))) == 1)
held("a wheel with no clue", page("123", said), row, "are not the same")
held("a page that does not say where a word begins", page("1234", said.replace("beginning or ending in", "round")), row, "begins or ends in the middle")
held("a number in two wheels", page("123", said), {"wheels": {"rows": [[0, [1, 2]], [0, [2, 3]]]}}, "2 is in two places")

# Stars: six points round each number, none of them where a word is said to start.
said = "All lights are located around their numbers, starting at any point of a star." + BOTH
row = {"stars": {"rows": [[0.5, [1]], [0, [2, 3]]]}}
body = passes("stars", page("123", said), row)
check("a star's light is its six points", [e["length"] for e in body["entries"]] == [6] * 3 and body["startHidden"] == {"squares": "light"})
held("unchecked letters that are not as many as the cells in one light", page("123", said + " Unchecked letters give LIMP IX."), row, "unchecked letters")

# A clock of twelve rings, their double clues naming none of them.
said = "Each ring is serviced by a double clue. This number indicates the ring. The eleven-lettered lights go clockwise."
names = [f"unnumbered-{k}" for k in range(1, 13)]
row = {"clock": {"rings": 12, "lines": [0, 105, 255]}}
CLOCK = body = passes("a clock", page(names, said, ": a light"), row)
check("each double clue goes among the twelve rings of eleven", [e["length"] for e in body["entries"]] == [11] * 12
      and [len(line["among"]) for line in body["offGrid"]] == [12] * 12)
laid = curves.cells(body["board"])
hubs = [[sum(axis) / len(e["cells"]) for axis in zip(*(curves.middle(laid[c["x"], c["y"]]) for c in e["cells"]))] for e in body["entries"]]
check("the light numbered n is the ring at n o'clock, 12 at the top", [round(math.degrees(math.atan2(x, -y)) / 30) % 12 for x, y in hubs]
      == [e["number"] % 12 for e in body["entries"]])
held("a clue that is not double", page(names, said), row, "is not double")
held("a clock short of a clue", page(names[1:], said, ": a light"), row, "11 clues")
held("a clock of other lines", page(names, said, ": a light"), {"clock": {"rings": 12, "lines": [0, 90, 255]}}, "is laid for 12")

# A lattice: the six spaces round each numbered ring.
said = ("Answers must be entered in the six spaces around the numbered rings, with their beginnings, endings, or both, in the numbered rings." + BOTH)
row = {"lattice": {"lines": [[[1, None], [3, None]], [[0, None], [2, 1], [4, None]], [[1, None], [3, None]]], "shaded": []}}
body = passes("a lattice", page("1", said), row)
check("a ring's light is the six spaces round it", [e["length"] for e in body["entries"]] == [6])
held("a ring with a place missing beside it", page("1", said), {"lattice": {**row["lattice"], "lines": [[[1, None]], *row["lattice"]["lines"][1:]]}},
     "has not six spaces")
held("a shaded space that is not there", page("1", said), {"lattice": {**row["lattice"], "shaded": [[[1, 0], [0, 1], [2, 1]]]}}, "none of the lattice's")

# Seven-sided blocks: a word round each from its thick radius, and one round each place where three meet.
BLOCKS = {"blocks": [[9, 2, "left", 3], [13, 2, "right", 3], [5, 4, "down", 3], [17, 4, "down", 0], [11, 6, "up", 6], [3, 8, "left", 6],
                     [7, 8, "right", 1], [15, 8, "left", 0], [19, 8, "right", 4], [11, 10, "down", 2], [5, 12, "up", 0], [17, 12, "up", 6],
                     [9, 14, "left", 5], [13, 14, "right", 0]], "first": [4, 1]}
said = ("The seven-lettered lights are inserted in the blocks, beginning at the thicker radii, and are read in a clockwise direction. Where three "
        "blocks meet, the triangles contain the six-lettered lights, again read clockwise. Thirty-two of the triangles have one side forming "
        "part of the perimeter. The clues are given in no special order.")
typed = page([str(n) for n in range(1, 23)], said)
for n, clue in enumerate(typed["clues"].values()):
    clue["enum"] = "7" if n < 14 else "6"
BLOCK_PAGE = typed
body = passes("blocks", typed, {"blocks": BLOCKS})
told = body["startHidden"]["told"]
check("the words of seven start where the page draws them, and no word of six does",
      len(told) == 14 and {e["length"] for e in body["entries"] if pi.entry_id(e) in told} == {7}
      and [e["length"] for e in body["entries"] if pi.entry_id(e) not in told] == [6] * 8)
check("lights the page does not number take ours in reading order, after its one number", [e["number"] for e in body["entries"]] == list(range(2, 24))
      and [e["position"]["y"] for e in body["entries"]] == sorted(e["position"]["y"] for e in body["entries"]))
check("the triangles on the edge go round from the one numbered 1", sum(len(u["cells"]) for u in body["unclued"]) == 32
      and body["unclued"][0]["cells"][0] == {"x": 4, "y": 1} and body["squareLabels"][1][4] == "1")
held("an edge of another count than the page's", {**typed, "preamble": said.replace("Thirty-two", "Thirty-one")}, {"blocks": BLOCKS}, "32 triangles")
seven = next(e for e in body["entries"] if pi.entry_id(e) in told)
six = next(e for e in body["entries"] if pi.entry_id(e) not in told)    # a seven lies in one row, which tells its start by itself
check("a light whose start is told is read one way, and one whose start is not any way round",
      len(list(ring_lights.ways(cells(seven), ring_lights.rule_for(body["startHidden"], pi.entry_id(seven))))) == 1
      and len(list(ring_lights.ways(cells(six), ring_lights.rule_for(body["startHidden"], pi.entry_id(six))))) > 1)
check("`told` passes the page that speaks of its thick radii", ring_lights.spell_faults(body) == [], ring_lights.spell_faults(body))
for what, wrong in {"a page that does not": {**body, "preamble": "The lights go clockwise."},
                    "a light the puzzle has not": {**body, "startHidden": {**body["startHidden"], "told": ["99-across"]}},
                    "every light": {**body, "startHidden": {**body["startHidden"], "told": [pi.entry_id(e) for e in body["entries"]]}}}.items():
    check(f"`told` is refused for {what}", "startHidden.told" in str(ring_lights.spell_faults(wrong)))

# A pyramid unfolded: tiers and sectors of four faces, words between two numbers of the base, and a legend round it all.
base = [[6 * y + x + 1 for x in range(6)] for y in range(6)]
base[3][3] = None
row = {"pyramid": {"base": base, "sectors": 6, "tiers": 6}}
said = ("Each face has six horizontal tiers and six sectors. Along the 2nd, 4th, and 6th tiers, a legend runs, against the sun. It enters the base-square "
        "at No. 1, and runs helically, with the sun, up to square 15. The intermediate tiers (the 3rd and 5th) bear lights of six letters, and the "
        "sectors on each face bear clued but mixed five-letter lights. Some short words can be traced from the given end-numbers.")
typed, heads = page([], said), [(f"CLUES TO {what} / {face} Face:", label) for what, labels in (("TIERS 3 AND 5", "35"), ("SECTORS", "123456"))
                                for face in ("North", "West", "East", "South") for label in labels]
heads += [("The Base-square (all three-letter words unless indicated):", label) for label in ("2-14", "3-15", "36-34")]
for n, (heading, label) in enumerate(heads):
    typed["clues"][f"c{n}"] = {"clue": f"Clue {n}", "enum": None, "heading": heading}
    typed["labels"][f"c{n}"] = label
PYRAMID = body = passes("a pyramid", typed, row)
at = {line["label"]: line["among"] for line in body["offGrid"][-3:]}
by_id = {pi.entry_id(e): e for e in body["entries"]}
check("each clue has the one light its tier, sector or two squares name", all(len(line["among"]) == 1 for line in body["offGrid"])
      and len({line["among"][0] for line in body["offGrid"]}) == len(body["entries"]) == 35)
check("a word between two numbers runs straight from the first to the second", [cells(by_id[at[k][0]]) for k in ("2-14", "3-15", "36-34")]
      == [[(1, 0), (1, 1), (1, 2)], [(2, 0), (2, 1), (2, 2)], [(5, 5), (4, 5), (3, 5)]])
legend = [(c["x"], c["y"]) for c in body["unclued"][-1]["cells"]]
check("the legend goes in round the base with the sun, past the black square", legend[:7] == [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (5, 1)]
      and legend[-1] == (2, 2) and len(legend) == 33 and (3, 3) not in legend)
bent = copy.deepcopy(typed)
bent["labels"]["c33"] = "3-16"
held("two numbers in no straight line", bent, row, "3-16 is no straight run")
other = copy.deepcopy(typed)
other["clues"]["c0"]["heading"] = heads[2][0]
check("two readers who head a clue differently are held", lay(typed, row, other)[0] is None)

# Patches: two hexagons one over the other, a diamond at each side; a word round each, and spaces alike over a thick line.
PATCHES = {"patches": {"thick": [[[1, 0], [2, 0], [3, 1], [2, 2], [1, 2], [0, 1], [1, 0]], [[1, 2], [0, 3], [1, 4], [2, 4], [3, 3], [2, 2]],
                                 [[0, 1], [-1, 2], [0, 3]], [[3, 1], [4, 2], [3, 3]]],
                       "thin": [[[0, 1], [3, 1]], [[0, 3], [3, 3]], [[1, 0], [1, 4]], [[2, 0], [2, 4]], [[-1, 2], [1, 2]], [[2, 2], [4, 2]],
                                [[0, 1], [0, 3]], [[3, 1], [3, 3]]], "lists": {"4-Clues": 2, "6-Clues": 2}, "starred": ["1", "b"]}}
said = ("Each clue leads to a word which must be entered clockwise in a region whose spaces contain the correct number of letters, except for those "
        "marked *, which are entered anti-clockwise. Adjacent spaces in neighbouring regions carry the same letter. The 6-clues are normal, and in "
        "order, starting from the topmost hexagon of the left-hand column and reading from top to bottom of each column in turn. The 4-clues are "
        "not in any special order.")
RIM = " By starting at the top left-hand triangular space and reading clockwise, a phrase occupies the 12 spaces on the rim."
body = passes("patches", page(("1", "2", "a", "b"), said), PATCHES)
by_id = {pi.entry_id(e): e for e in body["entries"]}
check("a region's word goes round its spaces", sorted(e["length"] for e in body["entries"]) == [4, 4, 6, 6] and body["startHidden"] == {"squares": "light"})
check("clues in order have one region each, and the others any of their size", [len(line["among"]) for line in body["offGrid"]] == [2, 2, 1, 1]
      and [cells(by_id[body["offGrid"][k]["among"][0]])[0][1] for k in (2, 3)] == [0, 2])
check("a clue keeps its star", [line["label"] for line in body["offGrid"]] == ["1*", "2", "a", "b*"])
rim = figure_pages.patches_board(PATCHES["patches"])[2]["rim"]
check("spaces either side of a thick line are alike, and the rest are the rim", len(body["edgesMatch"]) == 5
      and {tuple(at) for pair in body["edgesMatch"] for at in pair}.isdisjoint(rim) and len(rim) == 10)
check("the rim goes clockwise", (rim + rim)[rim.index((0, 0)):][:5] == [(0, 0), (1, 0), (2, 0), (6, 1), (6, 2)])


body = passes("a rim of triangular spaces", page(("1", "2", "a", "b"), said + RIM.replace("12", "8")), PATCHES)
check("a rim counted by its triangular spaces leaves its squares out", {(c["x"], c["y"]) for u in body["unclued"] for c in u["cells"]} == set(rim) - {(1, 0), (1, 3)}
      and body["unclued"][0]["cells"][0] == {"x": 0, "y": 0})


def patched(**more):
    return {"patches": {**PATCHES["patches"], **more}}


held("a list longer than its regions", page(("1", "2", "a", "b"), said), patched(lists={"4-Clues": 1, "6-Clues": 3}), "1 clues under '4-Clues'")
held("a page whose * no reader saw", page(("1", "2", "a", "b"), said), patched(starred=[]), "marked *")
held("a rim of another count", page(("1", "2", "a", "b"), said + RIM), PATCHES, "10 spaces are on the rim")
held("a list in no stated order", page(("1", "2", "a", "b"), said.replace("not in any special order", "normal")), PATCHES, "what order the 4-clues")
held("a figure whose edge is part thin", page(("1", "2", "a", "b"), said), patched(thick=PATCHES["patches"]["thick"][:3], thin=[*PATCHES["patches"]["thin"], [[3, 1], [4, 2], [3, 3]]]),
     "not all thick")

# What the board's check lets run aslant: a light labelled by the two numbers at its ends, and no other.
slant = {"id": "tiles-1", "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "board": {"shape": "tiles"},
         "squareLabels": [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"]],
         "entries": [{"number": 10, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3, "label": "1-9",
                      "cells": [{"x": k, "y": k} for k in range(3)], "clue": {"text": "A clue"}, "solution": None}]}
check("a light between its two numbers may run aslant", tiles.between_numbers(slant, slant["entries"][0]))
for what, more in {"with no label": {"label": ""}, "labelled by other numbers": {"label": "1-8"},
                   "that bends": {"cells": [{"x": 0, "y": 0}, {"x": 1, "y": 1}, {"x": 2, "y": 1}], "label": "1-6"}}.items():
    check(f"a light {what} may not", not tiles.between_numbers(slant, {**slant["entries"][0], **more}))

check("a row that lacks part of its figure is held", "does not say all" in str(lay(page("1", "Lights go clockwise."), {"blocks": {"first": [0, 0]}})[1]))
check("every figure has its key among the rows' keys", set(figure_pages.FIGURES) == set(tiled_pages.FIGURES))

# A football: two words round each face, the cells of a side and of a corner in the two and three faces that meet there.
BALL = [[1, 2, 9, 13, 14], [1, 14, 15, 16, 17], [1, 17, 18, 3, 2], [2, 3, 4, 10, 9], [3, 18, 19, 5, 4], [4, 5, 6, 11, 10], [5, 19, 20, 7, 6],
        [6, 7, 8, 12, 11], [7, 20, 16, 15, 8], [8, 15, 14, 13, 12], [9, 10, 11, 12, 13], [16, 20, 19, 18, 17]]
FACES = [*"i ii iii iv v vi vii viii ix x xi xii".split(), *map(str, range(1, 21))]
said = ("The diagram represents the complete surface of a football, with two entries running round each shape, not necessarily in the same "
        "direction.")
names = [key for n in FACES for key in (n, n + "-2")]
typed, row = page(names, said), {"football": BALL}
body = passes("a football", typed, row)
whole = {"id": "listener-9001", "title": "", **body}
check("a football has a ring of twelve for each hexagon and of ten for each pentagon, every number ours",
      [(e["length"], e["number"], e.get("unnumbered", False)) for e in body["entries"]]
      == [(12, n, True) for n in range(1, 21)] + [(10, n, True) for n in range(21, 33)])
check("a side's two cells and a corner's three are listed", len(body["edgesMatch"]) == 90 + 3 * 60)
check("a hexagon's clues are for its own ring, and a pentagon's for any of the twelve",
      {len(c["among"]) for c in body["offGrid"][:24]} == {12} and [c["among"] for c in body["offGrid"][24:26]] == [["1-across"]] * 2)


def ball_faults(change=lambda puzzle: None):
    puzzle = copy.deepcopy(whole)
    change(puzzle)
    return " ".join([*grid_parts.faults(puzzle, {}), *pi.among_faults(puzzle, puzzle["offGrid"])])


def swapped(puzzle):
    puzzle["edgesMatch"][0][1], puzzle["edgesMatch"][-1][1] = puzzle["edgesMatch"][-1][1], puzzle["edgesMatch"][0][1]


check("the ball as laid has no fault", ball_faults() == "", ball_faults())
for name, change, why in [
        ("a pair left out", lambda p: p["edgesMatch"].pop(), "90 sides"),
        ("two pairs crossed", swapped, "edgesMatch"),
        ("no list of what meets", lambda p: p.pop("edgesMatch"), "is for the faces of a football"),
        ("a preamble that is silent", lambda p: p.update(preamble="Two entries go round."), "the preamble does not say"),
        ("a light with its answer", lambda p: p["entries"][0].update(solution="ABCDEFGHIJKL"), "names the two clue lines"),
        ("a ring a cell short", lambda p: p["entries"][0].update(length=11), "twenty rings"),
        ("a clue for a hexagon left out", lambda p: p["offGrid"].pop(), "not 2 for each of 1"),
        ("one word said for each light", lambda p: p["startHidden"].pop("words"), "answers")]:
    check(f"a football with {name} is refused", why in ball_faults(change), ball_faults(change))
held("a football a clue short", page(names[:-1], said), row, "are not two for each")
held("a page that is no football", page(names, said.replace("football", "box")), row, "surface of a football")
held("faces that close into no ball", typed, {"football": [*BALL[:-1], [16, 17, 18, 19, 20]]}, "football")
held("a pentagon left out", typed, {"football": BALL[:-1]}, "twelve pentagons")

# ---- a globe as two round maps: six columns, two rings on the left and one on the right

SAID = ("Solvers are to envisage a terrestrial globe with its hemispheres separated by a shaded band containing (commencing at 4) a phrase. The longitudinal "
        "lights occur as hidden anagrams in the two quoted paragraphs. All are clued in their proper longitudinal sequence. Latitudinal lights are clued normally.")
MAPS = {"left": {"rings": [6, 6], "bars": {"0": [6], "1": [6, 3]}, "inner": {"1": [5, 2]}, "outer": {"0": [2]}, "marks": {"0": {"5": 4}, "1": {"5": 2, "2": 3}}, "hub": 1,
                 "shaded": {"0": [1, 2, 3, 4, 5, 6]}, "turn": 2},
        "right": {"rings": [6], "bars": {"0": [1, 4]}, "outer": {"0": [4]}, "marks": {"0": {"1": 5, "4": 6}}, "hub": 7, "turn": 5}}


def maps(side=None, **change):
    return {"globe": {name: {**one, **(change if name == side else {})} for name, one in MAPS.items()}}


def globe_page(names="2356ab", said=SAID):
    made = page(list(names), said)
    for n in {*names} - {"a", "b"}:
        made["clues"][n]["enum"] = "3"
    return made


body = passes("a globe", globe_page(), maps())
check("the lights go round each map, and from pole to pole over both rims", [(e["number"], e["direction"], e["length"]) for e in body["entries"]]
      == [(2, "across", 3), (3, "across", 3), (5, "across", 3), (6, "across", 3), *((n, "down", 5) for n in range(8, 12)), (12, "down", 4), (13, "down", 2), (14, "down", 2)])
check("the paragraphs count the lights from the pole and the others", [(c["answers"], c["among"]) for c in body["offGrid"]]
      == [(4, [f"{n}-down" for n in range(8, 12)]), (3, [f"{n}-down" for n in range(12, 15)])])
check("the band is a light with no clue, from its number", body["unclued"][0]["cells"] == [{"x": x, "y": 2} for x in (1, 2, 3, 4, 5, 0)] and len(body["marked"]) == 6)
check("a bar on the rims is one bar, and the maps are turned by sixths of a cell", [4, 2, 4, 3] in body["board"]["bars"] and body["board"]["turn"] == [20, 50])
other = globe_page()
other["labels"], other["preamble"] = {"b": "b. (2, 3, etc.)"}, SAID + " LONGITUDINAL CLUES (1 to 7)"
first = globe_page()
first["clues"]["b"]["clue"] = "(2, 3, etc.) Clue b"
check("words one reader has in a clue's label and the other before the clue are one typing", lay(first, maps(), other)[1] is None, lay(first, maps(), other)[1])
held("a page of two maps that says no globe", globe_page(said=SAID.replace("globe", "map")), maps(), "a globe")
held("a globe that does not say how its lights are clued", globe_page(said=SAID.replace("hidden anagrams", "answers")), maps(), "two paragraphs")
held("a band that starts elsewhere", globe_page(said=SAID.replace("at 4", "at 3")), maps(), "shaded cells")
held("a globe a clue short", globe_page("235ab"), maps(), "not the same")
held("rims whose thick arcs do not meet", globe_page(), maps("right", outer={"0": [3]}), "do not meet")
held("a light that starts with no number", globe_page(), maps("right", marks={"0": {"1": 5}}), "numbers")
held("a ring with no bar", globe_page(), maps("right", bars={}), "no bar")
held("maps of unlike rings", globe_page(), maps("right", rings=[5]), "as many cells")
long = globe_page()
long["clues"]["3"]["enum"] = "4"
held("a clue longer than its light", long, maps(), "not as long")

# ---- what is drawn beside the cells lies over the cells it belongs to, as the app places the two (tools/draw_art.js)
NUMBER = r"-?\d+(?:\.\d+)?"


def ends(d):
    """The points a path goes through, an arc's or a curve's only where it ends."""
    return [tuple(map(float, re.findall(NUMBER, part)[-2:])) for part in re.findall(r"[MLAC][^MLACZ]*", d)]


def off_lines(p, lines):
    """How far `p` is from the nearest of the board's `lines`."""
    def far(a, b):
        u, v = b[0] - a[0], b[1] - a[1]
        t = max(0, min(1, ((p[0] - a[0]) * u + (p[1] - a[1]) * v) / (u * u + v * v or 1)))
        return ((p[0] - a[0] - t * u) ** 2 + (p[1] - a[1] - t * v) ** 2) ** 0.5
    return min(far(*line) for line in lines)


def placed(body):
    """The app's own drawing of a laid page: the board's lines, and each shape's (class, points, svg), all from its left top corner."""
    svg = draw_art.drawing({"id": "listener-9001", **body})
    ruled, drawn = re.search(r'class="board-lines".*?</svg>', svg, re.DOTALL)[0], re.search(r'class="drawn".*?</svg>', svg, re.DOTALL)[0]
    runs = [ends(part) for d in re.findall(r' d="([^"]*)"', ruled) for part in re.findall(r"M[^M]*", d)]
    u, v = map(float, re.search(rf'translate\(({NUMBER}) ({NUMBER})\)', drawn).groups())
    shapes = [(re.search(r'class="([^"]*)"', one)[1], [(x + u, y + v) for x, y in ends(re.search(r' d="([^"]*)"', one)[1])], one)
              for one in re.findall(r"<path[^>]*>", drawn)]
    return [pair for run in runs for pair in zip(run, run[1:] + run[:1])], shapes


def over(name, body, near=0.1):
    lines, shapes = placed(body)
    wrong = [(kind, p) for kind, points, _ in shapes for p in points if off_lines(p, lines) > near]
    check(f"{name}: each shape drawn has its corners on the lines of the cells", shapes and not wrong, wrong[:5])
    return shapes


def box(points):
    return [f(p[k] for p in points) for f in (min, max) for k in (0, 1)]


def within(name, body, past=0.05):
    """For art that keeps to no line of the cells: it is inside the figure, or no more than `past` outside it."""
    lines, shapes = placed(body)
    (a, b, c, d), (e, f, g, h) = box([q for line in lines for q in line]), box([p for _, points, _ in shapes for p in points])
    check(f"{name}: what is drawn is on the figure, not beside it", shapes and min(e - a, f - b, c - g, d - h) > -past, (a, b, c, d, e, f, g, h))
    return (a, b, c, d), shapes


said = ("Clue answers, each of five letters, are entered beginning or ending in the numbered centres. The letters in the numbered centres, "
        "read in order, give a quotation." + BOTH)
body = passes("wheels round one filled in", page("12345678", said), {"wheels": {"rows": [[0, [1, 2, 3]], [0, [4, None, 5]], [0, [6, 7, 8]]]}})
shapes = over("wheels", body)
check("the wheel filled in is black in the middle of the eight", [kind for kind, _, _ in shapes] == ["f-black", "edge-line"]
      and all(abs(v - w) < 0.02 for v, w in zip(box(shapes[0][1]), (2.464, 2.464, 4.464, 4.464), strict=True)), shapes[0][1])

(a, b, c, d), shapes = within("a clock", CLOCK, 1)
rounds = [box(points) for kind, points, _ in shapes if kind == "edge-line"]
check("the clock's circles go round its own middle", rounds and all(abs(e + g - a - c) < 0.1 and abs(f + h - b - d) < 0.1 for e, f, g, h in rounds[-3:]), rounds[-3:])

square = lambda x, y: [[x, y], [x + 2, y], [x + 2, y + 2], [x, y + 2]]
body = passes("blocks with black squares and a dashed line", BLOCK_PAGE, {"blocks": {
    **BLOCKS, "black": [square(7, 4), square(13, 4), square(7, 10), square(13, 10)], "dashed": [[[5, 4], [7, 6]], [[7, 6], [7, 8]], [[7, 8], [5, 9]]]}})
shapes = over("blocks", body)
dashes = [(points, one) for kind, points, one in shapes if "dashed" in kind]
check("a dashed line is the thinnest, over paper in place of the triangles' side", len(dashes) == 3 == sum(kind == "f-paper" for kind, _, _ in shapes)
      and all('class="edge-line thin dashed"' in one and "non-scaling-stroke" in one for _, one in dashes))
wide = {float(n) for _, _, one in shapes for n in re.findall(r"stroke-width:([\d.]+)", one)}
check("a block's thick radius is a little lighter than the line round it", wide == {figure_pages.RADIUS, 0.12}, wide)

shapes = over("a pyramid", PYRAMID, 0.01)
check("the base's filled square is drawn black", "f-black" in [kind for kind, _, _ in shapes])

# The two forms of tiled_pages.py that draw on a board of cells typed by their corners.
for name, (board, _, drawn) in {"a triangle of triangles": tiled_pages.triangle_board({"side": 5, "letters": 2, "clued": "own", "at": "middle"}),
                                "a dodecahedron's net": tiled_pages.dodecahedron_board({"1": "anticlockwise"})}.items():
    within(name, {"dimensions": dict(zip(("cols", "rows"), board["size"], strict=True)), "drawn": drawn, "entries": [],
                  "board": {"shape": "tiles", "points": board["points"], "cells": board["cells"]}})

CHAIN = ("The word-chain, beginning at 1 and running clockwise to the centre of the puzzle, consists of nine words. "
         "Where the words are indirect, three numbers will suffice to show the running of the words.")
HEXAGRAM = {"rings": 2, "numbers": {"1": ["top", 1, 1], "2": ["upper right", 1, 1], "3": ["upper right", 2, 1], "4": ["top", 1, 2]}}


def chained(*names, count=None, preamble=CHAIN):
    return {"clues": {f"c{k}": {"clue": f"Clue {k}", "enum": count} for k, _ in enumerate(names)}, "labels": {f"c{k}": n for k, n in enumerate(names)}, "preamble": preamble}


body = passes("words past the numbers of a hexagon", chained("1-2-3", "1--3"), {"hexagram": HEXAGRAM})
check("a word goes by way of its middle number, and round the ring between two in one ring",
      [(e["label"], cells(e)) for e in body["entries"]] == [("1-2-3", [(0, 0), (1, 0), (2, 0), (1, 1)]), ("1-3", [(0, 0), (0, 1), (1, 1)])], body["entries"])
check("the chain fills the rings", [len(u["cells"]) for u in body["unclued"]] == [12, 6])
check("a light is named by three numbers only where it passes the middle one", tiles.past_numbers(body, body["entries"][0])
      and not tiles.past_numbers(body, {**body["entries"][0], "label": "1-9-3"}))
star = {**HEXAGRAM, "star": ["top", 1, 1], "numbers": {"1": ["top", 1, 2], "2": ["upper right", 1, 1]}}
passes("a chain from the asterisk", chained("1-2", preamble=CHAIN.replace("at 1 ", "at the asterisk, ")), {"hexagram": star})
held("a word four ways are left for", chained("4-3-5"), {"hexagram": {**HEXAGRAM, "numbers": {**HEXAGRAM["numbers"], "5": ["lower right", 1, 1]}}}, "may go 4 ways")

# A word two ways are left for has both, and the letters about it settle which.
body = passes("a word two ways are left for", chained("4-3", "1-2-3", "1-3"), {"hexagram": HEXAGRAM})
either = body["entries"][0]
OUTER, INNER = [(1, 0), (2, 0), (1, 1)], [(1, 0), (0, 1), (1, 1)]
check("its two ways are listed in reading order", two_routes.routes(either) == [OUTER, INNER] and cells(either) == OUTER, either)
check("and no other light has two", [two_routes.KEY in e for e in body["entries"]] == [True, False, False] and two_routes.faults(body) == [], two_routes.faults(body))
names = [groups.entry_id(e) for e in body["entries"]]


def turned(*words):
    """(what is wrong, the squares of the word of two ways) once the three words are laid."""
    laid = copy.deepcopy(body)
    return two_routes.turn(laid, {n: w for n, w in zip(names, words) if w}), cells(laid["entries"][0])


check("the other words settle its way", turned("BCD", "ABCD", "AXD") == ([], OUTER) and turned("BXD", "ABCD", "AXD") == ([], INNER), turned("BXD", "ABCD", "AXD"))
check("letters that fit both ways are refused", "fit both ways" in turned("BCD", "ABCD", "")[0][0])
check("and letters that fit neither", "neither way" in turned("BQD", "ABCD", "AXD")[0][0])
solved = {**body, "entries": [either, *({**e, "solution": w} for e, w in zip(body["entries"][1:], ("ABCD", "AXD")))]}
check("one answer is laid by the solved lights, or not at all", cells(two_routes.settled(solved, names[0], "BXD")["entries"][0]) == INNER
      and two_routes.settled(solved, names[0], "BQD") is None and cells(either) == OUTER)
backward = {**either, "cells": either["otherCells"], "otherCells": either["cells"]}
check("an unsolved light may not claim the later way", "nobody has found" in " ".join(two_routes.faults({**body, "entries": [backward]})))
check("a light of two ways needs the preamble's rule", "preamble" in " ".join(two_routes.faults({**body, "preamble": "A hexagon."})))
held("a count that is not the cells", chained("1-3", count="4"), {"hexagram": HEXAGRAM}, "has 3 cells")
held("a name that is no number of the hexagon", chained("1-7"), {"hexagram": HEXAGRAM}, "not named by")
held("a chain that begins elsewhere", chained("1-2"), {"hexagram": star}, "does not begin in the first cell")

PATIENCE = ("Roman numerals refer to radial lights and letters to circular lights. Section I concerns only the pip-values of the cards, and "
            "Section II concerns only the suits. Insert both the rank and suit of each card.")
DIAL = {"starts": {"A": [1, 1], "B": [1, 5], "C": [1, 9]}, "pile": [["Top", "left", 1]]}
dealt = [*figure_pages.ROMAN, "A", "B", "C"]
cards = page([n + part for part in ("", "-2") for n in dealt], PATIENCE)
body = passes("a game of clock patience", cards, {"dial": DIAL})
by_name = {e["label"]: e for e in body["entries"]}
check("a letter's four cards go on round the ring, and a numeral's stand at its hour", cells(by_name["C"]) == [(8, 0), (9, 0), (10, 0), (11, 0)]
      and cells(by_name["XIII"]) == [(12, 0), (12, 1), (12, 2), (12, 3)] and len(by_name) == 16)
check("a light has its clue of each section", (by_name["A"]["clue"]["text"], by_name["A"]["alsoClued"][0]["text"]) == ("Clue A", "Clue A-2"), by_name["A"])
held("a letter of three cards", cards, {"dial": {**DIAL, "starts": {**DIAL["starts"], "B": [1, 4]}}}, "has 3 cells")
held("two letters in one cell", cards, {"dial": {**DIAL, "starts": {**DIAL["starts"], "B": [1, 1]}}}, "no cell of its own")
held("a dial whose clues name a letter it lacks", page([n + part for part in ("", "-2") for n in [*dealt, "D"]], PATIENCE), {"dial": DIAL}, "D")
held("a dial whose preamble does not say what is clued", page([n + part for part in ("", "-2") for n in dealt], "Roman numerals refer to radial lights and letters to circular lights."),
     {"dial": DIAL}, "first clues")

# A wall of bricks: three courses of one-wide bricks with two of long ones between them.
COURSES = [[["", 1]] * 6, [["1", 2.5], ["2", 2], ["3", 1.5]], [["", 1]] * 6, [["4", 2.5], ["5", 2], ["6", 1.5]], [["", 1]] * 6]
CLIMBS = ("A plant (5, two words) climbs the wall from A to B. Five more flowering plants run from left to right along the bottom of the wall, climb the far end "
          "and run back across the top (2, 3, 3, 3, 2). A further two seven-letter plants run across the stretchers. Clues are given to words grouped round the stretchers.")
numbered = [str(n) for n in range(1, 7)]
body = passes("a wall of bricks", page(numbered, CLIMBS), {"wall": {"courses": COURSES}})
# Solved, a light's cells stand in its answer's order, letters in any: they are still the long brick and those that touch it.
solved = copy.deepcopy({**body, "entries": [{**e, "solution": "A" * e["length"]} for e in body["entries"]]})
solved["entries"][0]["cells"].reverse()
check("a solved brick's cells may stand in any order", tiles.faults(solved) == [], tiles.faults(solved))
check("an unsolved one's may not", tiles.faults({**solved, "entries": [{**e, "solution": None} for e in solved["entries"]]}) != [])
far = copy.deepcopy(solved)
far["entries"][0]["cells"][1] = dict(far["entries"][-1]["cells"][-1])
check("a cell that does not touch the brick is refused", "share no side" in str(tiles.faults(far)), tiles.faults(far))
check("a word fills its long brick and all that touch it, that one last", [(len(cells(e)), cells(e)[-1]) for e in body["entries"]]
      == [(7, (0, 1)), (7, (2, 1)), (5, (4, 1)), (7, (0, 3)), (7, (2, 3)), (5, (4, 3))], body["entries"])
runs = [[(c["x"], c["y"]) for c in u["cells"]] for u in body["unclued"]]
check("the climber goes up the left end, and the rest on round from its foot", runs[0] == [(0, y) for y in (4, 3, 2, 1, 0)]
      and sum(runs[1:6], []) == [*((x, 4) for x in range(1, 6)), (4, 3), (5, 2), (4, 1), *((x, 0) for x in range(5, 0, -1))], runs)
apart = copy.deepcopy(body)
apart["unclued"][0]["cells"][1:3] = [{"x": 5, "y": 2}, {"x": 0, "y": 2}]
check("a run that leaves the brick it is on is refused", "share no side" in " ".join(tiles.faults(apart)), tiles.faults(apart))
far = copy.deepcopy(body)
far["entries"][0]["cells"] = ring_lights.clockwise([(0, 1), (0, 0), (1, 0), (2, 0), (0, 2), (1, 2), (3, 2)], ring_lights.rule_of(far))
far["entries"][0]["cells"] = [{"x": x, "y": y} for x, y in far["entries"][0]["cells"]]
check("a brick that does not touch the word's own is refused", "share no side" in " ".join(tiles.faults(far)), tiles.faults(far))
held("plants of another length than the wall", page(numbered, CLIMBS.replace("3, 3, 3", "3, 4, 3")), {"wall": {"courses": COURSES}}, "the five plants 13")
held("a course shorter than the wall", page(numbered, CLIMBS), {"wall": {"courses": [COURSES[0], COURSES[1][:2], *COURSES[2:]]}}, "course 2 of the wall is 4.5 wide")

# A dashed line with a width in squares has its dashes in squares: shorter than any side, with gaps between.
svg = draw_art.drawing({"id": "listener-9001", "dimensions": {"cols": 2, "rows": 2}, "entries": [],
                        "drawn": [{"points": [[0, 1], [2, 1]], "dashed": True, "width": 0.1}]})
found = re.search(r"stroke-width:([\d.]+);stroke-dasharray:([\d.]+) ([\d.]+)", svg)
check("a dashed line of a width in squares shows its gaps", found and all(0 < float(n) < 0.5 for n in found.groups()), svg[-400:])

# The ball solved: each light is its two answers end to end, each either way, and a hexagon's is short of a letter of one of them.
SOLVED = json.loads((pathlib.Path(__file__).parent.parent / "puzzles/listener/2001/listener-3617.json").read_text(encoding="utf-8"))


def solved_faults(change=lambda puzzle: None):
    puzzle = copy.deepcopy(SOLVED)
    change(puzzle)
    return " ".join(grid_parts.faults(puzzle, {}))


def turned(puzzle):
    light = puzzle["entries"][0]
    light["cells"] = light["cells"][1:] + light["cells"][:1]


check("the solved ball has no fault", solved_faults() == "", solved_faults())
for name, change, why in [
        ("a letter omitted in one of its two places", lambda p: p["entries"][16].update(solution="CROSOTETSUBO"), "omitted wherever it occurs"),
        ("no letter omitted", lambda p: p["offGrid"][25].update(solution="MOLEULE"), "omitted wherever it occurs"),
        ("another word's letters", lambda p: p["entries"][14].update(solution="MENDERAERBUM"), "is not MENDER and UMBRELLA"),
        ("a pentagon's letter omitted", lambda p: p["offGrid"][1].update(solution="LEUCOMAS"), "LEUCOMASEM is not LEUCOMAS and MES"),
        ("a light whose line has no answer", lambda p: p["offGrid"][0].pop("solution"), "both answered"),
        ("a light of two faces' lines", lambda p: p["entries"][20]["clue"].update(lines=[2, 3]), "is not LEUCOMA and MARIE"),
        ("a light begun a cell on", turned, "are one place on the ball, and hold"),
        ("no word of an omitted letter", lambda p: p.update(preamble=p["preamble"].replace("omitted wherever", "gone wherever")), "1-across: ")]:
    check(f"a solved ball with {name} is refused", why in solved_faults(change), solved_faults(change)[:300])


# Cards on a table: two rows, the second over the first, sums of the ranks in a first list and of the suits in a second.
said = "The clues are products. The rank and suit of each card should be inserted in the diagram."
TABLE = {"cards": {"card": [1, 1], "rows": [[0, 0, 1, 0, 2], [0.5, 0.5, 1, 0, 1]], "arrows": True, "lines": True,
                   "names": {"A": ["W", "1.1", "1.2"], "B": ["NW", "1.1", "2.1"], "C": ["E", "2.1"]}}}


def dealt(change=None, **more):
    return {"cards": {**TABLE["cards"], **more, "names": {**TABLE["cards"]["names"], **(change or {})}}}


def sums(names, preamble=said):
    typed = page(names, preamble)
    typed["clues"] = {k: {"clue": "4·5", "enum": str(n)} for n, k in enumerate(typed["clues"], 9)}
    return typed


body = passes("a table of cards", sums(["A", "B", "C", "A-2", "B-2", "C-2", "unnumbered-1"]), TABLE)
by = {e["label"]: (e["length"], e["clue"]["text"], [c["text"] for c in e["alsoClued"]]) for e in body["entries"]}
check("a line of cards is a light, its rank sum and its suit sum two clues to it, the count part of the sum",
      by == {"A": (2, "4·5 (9)", ["4·5 (12)"]), "B": (2, "4·5 (10)", ["4·5 (13)"]), "C": (1, "4·5 (11)", ["4·5 (14)"])}, by)
check("a square holds a card, and a sum under no letter is a line of its own",
      body["squaresHold"] == "card" and body["numeric"] and body["oneSquareLights"] and [c["noAnswer"] for c in body["offGrid"]] == [True])
check("what shows of a card with a corner under another is the rest of it",
      sorted(figure_pages.part_seen((0, 0, 1, 1), [(0.5, 0.5, 1.5, 1.5)])) == [(0, 0), (0, 1), (0.5, 0.5), (0.5, 1), (1, 0), (1, 0.5)])
below = passes("cards face down and a stock", sums("ABC"), dealt({"A": ["W", "1.2"], "B": ["", "1.2", "2.1"]}, shaded=["1.1"], stock=3,
                                                                 rows=[*TABLE["cards"]["rows"], [0, 3, 1, 0, 2]]))
check("they are the squares no clue is for", [(u["note"], len(u["cells"])) for u in below["unclued"]] == [("A card face down", 1), ("The stock", 2)])
# A plain square of cards: letters with a way after them, a thick line, one arrow, and a line that one list alone clues.
square = {"cards": {"card": [1, 1], "rows": [[0, 0, 1, 0, 2], [0, 1, 1, 0, 2]], "arrows": ["D1"], "thick": [[[1, 0], [1, 2]]], "dashed": [[[0, 1], [2, 1]]],
                    "names": {"A": ["W", "1.1", "1.2"], "B": ["W", "2.1", "2.2"], "D1": ["NW", "1.1", "2.2"]}}}
valued = "The cards' face values are given by the numbers 2 to 10 then J, Q, K, A, and their suits by C, D, H and S."
plain = passes("a plain square of cards", sums(["A-across", "B-across", "D1"], valued), square)
check("its thick and dashed lines and its one arrow are drawn",
      [sum(bool(d.get(k)) for d in plain["drawn"]) for k in ("width", "dashed", "arrow")] == [1, 1, 1], plain["drawn"])
some = passes("a square with a line one list alone clues", sums(["A-across", "D1", "A-across-2", "B-across-2", "D1-2"], said + " Not every row and column is clued."), square)
check("that line has its one clue", {e["label"]: len(e.get("alsoClued", [])) for e in some["entries"]} == {"A": 1, "B": 0, "D1": 1}, some["entries"])
held("a line with no clue in one list, the page not saying so", sums(["A", "D1", "A-2", "B-2", "D1-2"]), square, "are not the same")
held("a table whose page does not say what a square holds", sums("ABC", "The clues are products."), TABLE, "rank and suit")
held("a table with a letter no clue has", sums("AB"), TABLE, "are not the same")
held("a card no line has", sums("ABC"), dealt({"A": ["W", "1.1"]}), "no light has the cards")
held("a card twice in a line", sums("ABC"), dealt({"A": ["W", "1.1", "1.1", "1.2"]}), "has a card twice")
held("a card that is not laid", sums("ABC"), dealt({"A": ["W", "1.1", "1.3"]}), "does not say all")
held("more cards than a pack", sums("ABC"), dealt(rows=[*TABLE["cards"]["rows"], [0, 3, 1, 0, 50]]), "more than a pack")
held("a card wholly under another", sums("ABC"), dealt(rows=[[0, 0, 1, 0, 2], [0, 0, 1, 0, 1]]), "wholly under")

turned = figure_pages.cards_typing({"clues": {"g-down": {"clue": "(Rev) Prime", "enum": None}, "a-across": {"clue": "Prime (rev)", "enum": None}}, "labels": {}})
check("a light's (Rev) typed before its clue is part of its name, and one in the clue's words is not",
      turned["labels"] == {"g-down": "g (Rev)"} and [c["clue"] for c in turned["clues"].values()] == ["Prime", "Prime (rev)"], turned)
blank = figure_pages.cards_typing({"clues": {"B": {"clue": "------", "enum": "4"}, "C": {"clue": "2·3", "enum": "5"}}, "labels": {}})["clues"]
check("a row of dashes for a clue keeps its count apart, and a sum has its count in its words (Listener 2893)",
      blank == {"B": {"clue": "------", "enum": "4"}, "C": {"clue": "2·3 (5)", "enum": None}}, blank)
passes("a table of the whole pack (Listener 2307)", sums("ABC", "Solvers should insert the rank and suit of each of the 52 cards."), TABLE)

# A stretch of a line named by the letters beside the board, "Aa-Ac": its row, and the columns it starts and ends in.
spans = {"cards": {"card": [1, 1], "rows": [[0, y, 1, 0, 3] for y in range(3)], "names": {
    "Aa": ["", "1.1", "1.2", "1.3"], "Bb": ["", "2.2", "2.3"], "Ca": ["", "3.1", "3.2", "3.3"], "aA": ["", "1.1", "2.1"], "cC": ["", "3.3", "2.3"]},
    "letters": [*([n, "W", f"{k}.1"] for k, n in enumerate("ABC", 1)), *([n, "N", f"1.{k}"] for k, n in enumerate("abc", 1))]}}
SPANS = {"Aa-across": "Aa-Ac", "Bb-across": "Bb-Bc", "Ca-across": "Ca-Cc", "aA-down": "aA-aB", "cC-down": "cC-cB"}


def spanned(**labels):
    """What the board's checks say of the page with these labels in place of its own."""
    typed = sums(SPANS)
    typed["labels"] = {**SPANS, **labels}
    body, why = lay(typed, spans)
    assert why is None, why
    found = []
    pi.check_paths({"id": "listener-9001", "title": "", **body}, found)
    return [why for _, _, why in found]


check("a light named by a row and two columns beside the board is taken, and one by a column and two rows", spanned() == [], spanned())
check("one that names a square too many is not", len(spanned(**{"Bb-across": "Ba-Bc"})) == 1, spanned(**{"Bb-across": "Ba-Bc"}))
check("nor one read the other way", len(spanned(**{"cC-down": "cB-cC"})) == 1)
check("nor one of another row", len(spanned(**{"Bb-across": "Cb-Cc"})) == 1)
check("nor one of two rows and a row", len(spanned(**{"Bb-across": "BA-BC"})) == 1)
check("a letter the page does not print beside the board names nothing", any("not printed" in str(f) for f in spanned(**{"Bb-across": "Bb-Bd"})))

# Such a stretch may lie along the row's own light; two lights on one row the page does not name so may not.
both = {"cards": {**spans["cards"], "names": {**spans["cards"]["names"], "A": ["", "1.1", "1.2", "1.3"], "Ab": ["", "1.2", "1.3"]}}}
both["cards"]["names"].pop("Aa")
ALONG = {**{k: v for k, v in SPANS.items() if k != "Aa-across"}, "A-across": "A", "Ab-across": "Ab-Ac"}
for name, doubled in (("Ab-Ac", 0), ("Ab", 2)):
    typed = sums(ALONG)
    typed["labels"] = {**ALONG, "Ab-across": name}
    body, why = lay(typed, both)
    told = [f for f in check_geometry({"id": "listener-9001", "title": "", **body}) if "share it" in f] if body else [why]
    check(f"a light named {name!r} along its row's own", len(told) == doubled, told)

# Cards in rows, each a light of one letter, over a row of boxes with a card printed above each.
said = ("Each card is a numbered light and carries a letter value. Where cards coincide with those mentioned in the 4-square cardiagram, the letter "
        "is to appear there as well. When completed, the cardiagram spells out a phrase.")
row = {"cardiagram": {"size": [3, 2], "strip": ["10D", "5H", "KC", "AS"]}}
body = passes("numbered cards", page("123456", said), row)
check("each card is a light of one square and the boxes have no clue", [cells(e) for e in body["entries"]] == [[(x, y)] for y in range(2) for x in range(3)]
      and len(body["unclued"][0]["cells"]) == 4 and body["squareLabels"][1] == ["4", "5", "6", ""])
check("a page that numbers every square shows each is a light", pi.lone_faults(body) == [], pi.lone_faults(body))
fewer = {**body, "squareLabels": [body["squareLabels"][0], ["4", "5", "", ""], *body["squareLabels"][2:]]}
check("one that leaves a number out does not", any("longer run" in f for f in pi.lone_faults(fewer)), pi.lone_faults(fewer))
held("a card with no clue", page("12345", said), row, "are not the same")
held("a card printed over two boxes", page("123456", said), {"cardiagram": {**row["cardiagram"], "strip": ["10D", "5H", "KC", "5H"]}}, "there twice")
held("boxes that are not as many as the preamble says", page("123456", said), {"cardiagram": {**row["cardiagram"], "strip": ["10D", "5H", "KC"]}}, "has 3 squares")
held("cards the page does not say are lights", page("123456", said.replace("numbered light", "playing card")), row, "each card is a light")

# Lettered cells that each hold a number, the clues relations of the letters: circles joined by strokes, and the parts of rings.
def relations(clues, top="positive integer not greater than 70", labels=()):
    return {"clues": {k: {"clue": v, "enum": None} for k, v in clues.items()}, "labels": dict(labels), "preamble": f"In each circle is to be placed a different {top}."}


under = "a\u0332"
row = {"lettered": {"circles": {"A": [1, 1, .8], "b": [3, 1, .5], under: [1, 3, .5]}, "joins": [["A", "b"], ["A", under]], "thick": [["A", under]]}}
typed = relations({"A": f"b, {under};", under: "A, b."}, labels={})
other = relations({"A": f"b, {under}", "a": "A, b"}, labels={"a": under})
body, why = lay(typed, row, other)
check("a letter keyed by itself or by its label is one clue, whatever stop ends it", why is None and [o["label"] for o in body["offGrid"]] == ["A", under], why)
check("each circle is a light of one square that says its letter", [(cells(e), e["label"]) for e in body["entries"]] == [([(0, 0)], "A"), ([(1, 0)], "b"), ([(2, 0)], under)]
      and body["squaresHold"] == "1 to 70" and pi.lone_faults(body) == [], body)
check("the strokes run from rim to rim, the thick ones apart", [(d["width"], d["path"]) for d in body["drawn"]] == [("thin", "M1.80 1.00L2.50 1.00"), ("bar", "M1.00 1.80L1.00 2.50")], body["drawn"])
held("a clue of a letter with no circle", relations({"A": "b, c"}), row, "no relation of the cells' letters")
held("numbers up to what no square holds", relations({"A": "b, b"}, "positive integer not greater than 64"), row, "1 to 64")
held("letters not said to differ", {**typed, "preamble": typed["preamble"].replace("a different", "a")}, row, "different number")
rings = {"lettered": {"rings": 2, "parts": 3, "cells": {n: [k // 3, k % 3 + 1] for k, n in enumerate("ABCDEF")}, "apart": ["T"],
                      "paths": [{"style": style, "through": ["A", "E", "hub"]} for style in ("dashed", "dotted", "dash-dot", "crosses")]}}
body = passes("the parts of rings", relations({"1": "A = 2B", "2": "T = F + A"}, "integer less than 100"), rings)
check("rings cut in parts show each is a light by its letter", pi.lone_faults(body) == [] and body["squaresHold"] == "1 to 99" and len(body["drawn"]) == 5, body["drawn"])
held("a clue of a letter the row does not say stands apart", relations({"1": "A = 2U"}, "integer less than 100"), rings, "no relation")

# Two rows of three grids: the clues under a row's number are for the three grids, those under a grid's title for its columns.
said = ("In rows 1-4, solvers must determine in which grid to enter the answers. The other two rows contain a quotation.\n"
        "In each of grids 1-6, solvers must determine in which columns to enter one thematic word and the two clued answers.")
titles = [f"Row {n}" for n in range(1, 5) for _ in range(3)] + [f"Grid {n}" for n in range(1, 7) for _ in range(2)]


def sixfold(titles, said=said):
    typed = page([f"unnumbered-{k}" for k in range(1, len(titles) + 1)], said)
    return {**typed, "labels": dict(zip(typed["clues"], titles))}


row = {"grids": {"side": 3, "rows": [["1", "2"], ["3", "4"]]}}
body = passes("grids in rows of three", sixfold(titles), row)
lines = body["offGrid"]
by_id = {pi.entry_id(e): e for e in body["entries"]}
check("a row's clue is for that row of one of three grids", [cells(by_id[lid]) for lid in lines[3]["among"]] == [[(g * 3 + x, 1) for x in range(3)] for g in range(3)])
check("a grid's clue is for one of its columns, one of which no clue is for", [cells(by_id[lid]) for lid in lines[-1]["among"]]
      == [[(6 + x, 3 + y) for y in range(3)] for x in range(3)] and lines[-1]["spare"] == 1 and "spare" not in lines[0])
check("the rows with no number run across the three grids and have no clue", [len(u["cells"]) for u in body["unclued"]] == [9, 9])
short = [*lines[:-1], {k: v for k, v in lines[-1].items() if k != "spare"}]
check("a line that does not say a column is spare is a fault", pi.among_faults(body, short) != [])
check("and so is a line given another grid's columns", pi.among_faults(body, [*lines[:-1], {**lines[-1], "among": lines[-3]["among"]}]) != [])
held("a clue under the wrong title", sixfold([*titles[:-1], "Grid 1"]), row, "under each title")
held("a page whose count of columns is not the grid's", sixfold(titles, said.replace("the two clued", "the three clued")), row, "what the 3 columns")
held("a page whose rows are numbered out of order", sixfold(titles), {"grids": {"side": 3, "rows": [["3", "4"], ["1", "2"]]}}, "do not run from 1")

# A board of hexagons (Listener 3529): each clue a triangle whose other two sides run out from a grey cell.
said = """Each clue involves a triangle with one vertex at a grey cell. The angle there is 60\u00b0 (if the grey cell is on the periphery of the diagram) or 120\u00b0 (if not), \
with hcf less than 9 in each case. Each arm terminates at a grey cell or on the periphery, and the turn from the first arm to the second is always clockwise.
Just one white cell is double-checked. The completed diagram exhibits 120\u00b0 symmetry.
EXAMPLES
X 7 (1,1)
Then the two might be 8 and 3, and the clue could be entered as shown."""
typed = {**page("abc", said), "clues": {k: {"clue": "14", "enum": "1,2"} for k in "abc"}}
row = {"hexagons": {"columns": [2, 3, 2], "tops": [1, 0, 1], "grey": [[2, 1], [1, 2], [3, 2]], "examples": [["X", ["SE", "8"], ["S", "3"]]]}}
body = passes("numbers out from grey hexagons", typed, row)
check("the example is drawn where the page works it out", [(f["kind"], len(f["lines"]), [w["text"] for w in f["words"]]) for f in body["figures"]] == [("sketch", 3, ["X", "8", "3"])])
check("and its letter's cell alone is shaded", [[line.get("shaded") for line in f["lines"]] for f in body["figures"]] == [[True, None, None]])
check("only the board's cells are squares", [e["length"] for e in body["entries"]] == [2, 3, 2])


def arms(rows=("A6", "61B", "C6"), paths=("2,0 1,1 1,2", "1,2 1,1 0,1", "0,1 1,1 2,0"), words=("616",) * 3, **more):
    whole = {"id": "listener-9001", "title": "", **copy.deepcopy(body), **more}
    for e, letters in zip(whole["entries"], rows):
        e["solution"] = letters
    for item, path, word in zip(whole["offGrid"], paths, words):
        item.update(solution=word, path=path)
    return " / ".join(open_grid.arms_faults(whole))


check("a right fill passes", arms() == "", arms())
for name, why, change in (
        ("a letter in no grey cell", "its letter is in 0 grey cells", {"rows": ("16", "61B", "C6")}),
        ("arms the wrong way round", "is no two whole arms", {"paths": ("1,1 1,2 0,1", "1,2 1,1 0,1", "0,1 1,1 2,0")}),
        ("digits that are not the grid's", "does not read along", {"words": ("626", "616", "616")}),
        ("sides of no such triangle", "do not make a triangle", {"rows": ("A6", "62B", "C6"), "words": ("626",) * 3}),
        ("a preamble that says no rule", "does not say how the arms", {"preamble": "Solve."})):
    check(f"{name} is a fault", why in arms(**change), arms(**change))
# The same on a board of squares (Listener 4256), a box's length and width in base 24; the one clue is the preamble's own example.
boxed = """a, b, c, d (a^2 + b^2 + c^2 = d^2) are integers with no factor other than 1 common to them all, in base 24, with digits A = 1, B = 2, W = 23, Z = 0. \
The clues indicate how many base-24 digits there are in each of a, b, c (none starting with Z). The integers a and b must be entered in perpendicular arms \
extending from the appropriate grey cell, with each arm terminating either at a grey cell or on the grid's periphery; the right angle from a to b is always \
clockwise and there are no empty cells in the completed grid. The letters in the four central cells may be arranged to form WHAP."""


def box_arms(clue="(3,3,1), PEW (9359)", path="3,1 3,2 3,3 2,0 1,0 0,0", word="PCCAVV", printed="Y", preamble=boxed):
    cell = [{"number": n, "direction": "across", "position": {"x": 3, "y": n - 1}, "length": 1, "solution": ch} for n, ch in ((2, "P"), (3, "C"), (4, "C"))]
    return " / ".join(open_grid.box_arms_faults({
        "id": "listener-9002", "preamble": preamble, "openGrid": {"way": "arms"}, "looseClues": True, "dimensions": {"cols": 4, "rows": 4},
        "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4, "solution": "VVAY"}, *cell],
        "marked": [{"x": 3, "y": 0, "shaded": True}], "printed": [{"x": 3, "y": 0, "letter": printed}],
        "offGrid": [{"label": "Y", "clue": {"text": clue}, "solution": word, "path": path}]}))


check("the page's example has nothing wrong but its missing centre", box_arms().endswith("the four central cells do not hold the letters of WHAP")
      and " / " not in box_arms(), box_arms())
for name, why, change in (
        ("a clue whose two numbers differ", "the same in base 24 and base 10", {"clue": "(3,3,1), PEW (9358)"}),
        ("a height of other digits", "no box of that length", {"clue": "(3,3,2), PEW (9359)"}),
        ("arms the wrong way round", "is no two whole arms", {"path": "2,0 1,0 0,0 3,1 3,2 3,3", "word": "AVVPCC"}),
        ("letters that are not the grid's", "does not read along", {"word": "PCCAVW"}),
        ("a grey cell with another letter", "each grey cell prints one clue's", {"printed": "X"}),
        ("a preamble that says no rule", "does not say how the arms", {"preamble": "Solve."})):
    check(f"{name} is a fault on squares", why in box_arms(**change), box_arms(**change))
held("a page that does not work out the example", {**typed, "preamble": said.replace("8 and 3", "8 and 5")}, row, "does not work out the example X")
held("a grey cell off the board", typed, {"hexagons": {**row["hexagons"], "grey": [[1, 3]]}}, "none of the board's")

# A brick wall with a hole (Listener 3733): each row's and column's clues in order, a column through one or other of two bricks.
said = """The clues are listed in the order of their entry into rows and columns. A column consists of whole bricks alternating with pairs of adjoining half-bricks. There is only
one letter in each brick. The customary 180-degree symmetry prevails except for the necessary asymmetry at the vertical edges of the hole."""
names = ["a-across", "b-across", "c-across", "a-down", "b-down", "c-down"]
row = {"masonry": {"rows": [[2, 2, 2], [1, 2, 2, 1], [2, 2, 2]], "level": [[1, 2]]}}
body = passes("a wall of bricks", page(names, said), row)
check("a wall's bars lie between two bricks", body["board"]["bars"] == [[0, 0, 1, 1]], body["board"]["bars"])
check("its lists are headed once each", [line.get("heading") for line in body["offGrid"]] == ["Across", None, None, "Down", None, None])


def wall_of(rows=("CAT", "ORES", "DEN"), paths=("0,0 1,0 2,0", "0,1 1,1 2,1 3,1", "0,2 1,2 2,2", "0,0 0,1 0,2", "1,0 1,1 1,2", "2,0 3,1 2,2"),
            words=("CAT", "ORES", "DEN", "COD", "ARE", "TSN"), **more):
    whole = {"id": "listener-9001", "title": "", **copy.deepcopy(body), **more}
    for e, letters in zip(whole["entries"], rows):
        e["solution"] = letters
    for item, path, word in zip(whole["offGrid"], paths, words):
        item.update(solution=word, path=path)
    return " / ".join(open_grid.masonry_faults(whole))


check("a right wall passes", wall_of() == "", wall_of())
across = ("0,0 1,0 2,0", "0,1 1,1 2,1 3,1", "0,2 1,2 2,2")
for name, why, change in (
        ("a column through a brick outside it", "no run of bricks of its column", {"paths": (*across, "0,0 2,1 0,2", "1,0 1,1 1,2", "2,0 3,1 2,2")}),
        ("a column past a bar", "a printed bar stops it", {"paths": (*across, "0,0 1,1 0,2", "1,0 2,1 1,2", "2,0 3,1 2,2"), "words": ("CAT", "ORES", "DEN", "CRD", "AEE", "TSN")}),
        ("a brick in two columns", "is in two columns' answers", {"paths": (*across, "0,0 0,1 0,2", "1,0 2,1 1,2", "2,0 2,1 2,2"), "words": ("CAT", "ORES", "DEN", "COD", "AEE", "TEN")}),
        ("an answer shorter than the one opposite", "not the same either way up", {"paths": ("0,0 1,0", *across[1:], "0,0 0,1 0,2", "1,0 1,1 1,2", "2,0 3,1 2,2"), "words": ("CA", "ORES", "DEN", "COD", "ARE", "TSN")}),
        ("a preamble that says no rule", "does not say how the rows", {"preamble": "Solve."})):
    check(f"{name} is a fault", why in wall_of(**change), wall_of(**change))
held("a second clue before its first", page(["a-across-2", *names[1:]], said), row, "is no clue of a row or a column")

# Petals out from the centre, black wedges between them, and lights round three of the rings.
said = ("Answers are to be written clockwise, and do not all start at the same point. The clue letter does not indicate the start.\n"
        "Answers to the petal lights radiate from the centre of the diagram, and the clue number is therefore at the end of the required word.")
counts = {"A": "48, 17 Words", "B": "24", "C": "12"}


def petals(counts, said):
    typed = page([*counts, *map(str, range(1, 25))], said)
    for k, clue in typed["clues"].items():
        clue["enum"] = counts.get(k) or str(figure_pages.PETALS[int(k) - 1])
    return typed


row = {"flower": {"petals": figure_pages.PETALS, "circles": {"A": [1, 1], "B": [4, 18], "C": [6, 9]}}}
body = passes("petals and rings", petals(counts, said), row)
by = {e["label"]: e for e in body["entries"]}
check("a petal is read from the centre and its start is told", cells(by["2"]) == [(1, y) for y in range(5)] and "2-down" in body["startHidden"]["told"])
check("a ring is a light round its squares", [by[k]["length"] for k in "ABC"] == [48, 24, 12])
check("a count of words stays in the clue", by["A"]["clue"] == {"text": "Clue A (17 Words)", "enumeration": "48"}, by["A"]["clue"])
check("a letter or number is in the square that prints it", [(t, x, y) for y, r in enumerate(body["squareLabels"]) for x, t in enumerate(r) if t in ("1", "A", "B", "C")]
      == [("C", 8, 0), ("B", 17, 0), ("A", 0, 6), ("1", 0, 7)], body["squareLabels"])
held("a ring whose count is not its squares", petals({**counts, "B": "23"}, said), row, "its ring 24 squares")
held("a page that does not say petals start at the centre", petals(counts, said.replace("radiate from", "run to")), row, "petals are read from the centre")

# A pack dealt round, in rings (Listener 3075) or down one winding path (Listener 3014): words whose letters stand for the ranks.
said = ("Each rank is represented by a different letter. Radial lights read inwards, and only the asterisked clues give the exact order.\n"
        "Solvers should insert the rank and suit of each card.")
row = {"carousel": {"sectors": 4, "rings": 2, "from": 270, "rim": "ABCD", "starts": {"a": [1, 1], "b": [3, 1], "c": [1, 2], "d": [3, 2]}, "long": 2, "arrows": [1]}}
dealt = {**page([*"ABCD", *"abcd"], said), "labels": {"b": "*b"}}
body = passes("a pack dealt in rings", dealt, row)
by = {e["label"]: e for e in body["entries"]}
check("a light to the middle is a sector", cells(by["B"]) == [(1, 0), (1, 1)], cells(by["B"]))
check("a light round runs clockwise from its letter", cells(by["d"]) == [(2, 1), (3, 1)] and body["squareLabels"][1][2] == "d", cells(by["d"]))
check("an asterisk beside a letter goes before the clue", by["b"]["clue"]["text"].startswith("* ") and not by["a"]["clue"]["text"].startswith("*"), by["b"]["clue"])
check("the letters stand for the ranks", body["squaresHold"] == "card" and square_values.ranks_as_letters(body))
held("a preamble that gives no letter to a rank", page([*"ABCD", *"abcd"], said.replace("letter", "number")), row, "a letter stands for each rank")
held("lights that leave a card out", dealt, {"carousel": {**row["carousel"], "starts": {"a": [1, 1], "b": [3, 1], "c": [1, 2], "d": [2, 2]}}}, "do not have every card once")
wound = {"carousel": {"sectors": 5, "rings": 2, "from": 0, "spiral": True, "top": True, "rim": "ABCDE", "starts": {"F": [1, 1], "G": [3, 1], "H": [5, 1], "I": [2, 2], "J": [4, 2]}, "long": 2}}
body = passes("a pack dealt down a winding path", page("ABCDEFGHIJ", said), wound)
by = {e["label"]: e for e in body["entries"]}
check("a light round runs on into the next turn", cells(by["H"]) == [(4, 0), (0, 1)], cells(by["H"]))

# A pack dealt into magic squares (Listener 3187): a clue for a line of the big one, or for two lines of the small ones.
said = ("Each rank is represented by a different letter. All clues lead to four-letter words, hence the couplings of the rows, columns, and diagonals of the "
        "smaller squares. No clue is given to Column f. Diagonals read in the direction of the arrows. The diagram should show the ranks and suits of the 52 cards.")
row = {"magic": {"squares": [{"below": "\u03b2", "at": [0, 0], "across": ["C", None, "E", "F"], "down": [*"cdef"], "arrows": ["D3", "D4"]},
                             {"below": "\u03b1", "at": [-1, 6], "across": ["A", "B"], "down": [*"ab"], "arrows": ["D1", "D2"]},
                             {"below": "\u03b3", "at": [3, 6], "across": ["G", "H"], "down": [*"gh"], "arrows": ["D5", "D6"]}]}}
dealt = ["A + D\u00b9-across", "B + G-across", "C-across", "D-across", "E-across", "F-across", "G + H-across", "a + b-down", "b + g-down", "c-down", "d-down", "e-down",
         "h + D\u2076-down", "D\u00b3", "D\u2074"]
body = passes("a pack dealt into magic squares", page(dealt, said), row)
by, lines = {e["label"]: e for e in body["entries"]}, {o["label"]: o for o in body["offGrid"]}
check("a clue for two lines names both, in order", lines["A + D\u00b9"]["lights"] == [[groups.entry_id(by["A"]), groups.entry_id(by["D\u00b9"])]], lines["A + D\u00b9"])
check("a line in two clues is shared by them", lines["B + G"]["shared"] == [groups.entry_id(by["G"])] and len(by["G"]["clue"]["lines"]) == 2, lines["B + G"])
check("a diagonal runs the way of its arrow", cells(by["D\u2074"]) == [(0, 3), (1, 2), (2, 1), (3, 0)], cells(by["D\u2074"]))
check("a row whose letter the page leaves out has the clues'", cells(by["D"]) == [(x, 1) for x in range(4)] and not any(d.get("words") == "D" for d in body["drawn"]), by["D"])
check("the line no clue is for stays without one", by["f"]["clue"] == {"lines": []}, by["f"])
held("a line with no clue that the preamble does not name", page(dealt, said.replace("Column f", "Column e")), row, "gives no clue to")
held("a clue for no line of the squares", page([k.replace("D-across", "Z-across") for k in dealt], said), row, "are not the same")
held("a clue for one line of a small square", page([k.replace("G + H", "G") for k in dealt], said), row, "nor two that make it")
def checked(body):
    """What the checks of a filed puzzle's lights, grid and drawing say of a page."""
    whole, found = {"id": "listener-9001", "title": "", **body}, []
    pi.check_paths(whole, found)
    pi.check_grid(whole, found)
    return [why for _, _, why in found] + pi.drawn_art.faults(whole, {at for e in body["entries"] for at in cells(e)})


# A hexagon of cells named from its middle column: each clue is headed by the cells of its answer.
said = ("The diagram represents a 15-cell 'brain'. The cells in the central column are numbered 0 to 6 from Input; cells in the successive branches at "
        "60° left (=L) and right (=R) are numbered outwards from the appropriate cell of the central column. Answers must be entered in cells listed.")
row = {"brain": {"column": 6, "branches": 1, "letters": "ABC"}}
LISTS = {"a": "0, 1-1L, 2, 3-1R, 6", "b": "1, 2-1L, 3, 4-1R, 4, 2-1R", "c": "5, 1-1R, 3-1L, 4-1L, 2"}
COUNTS = {"a": "5", "b": "6, hyphen", "c": "2,3"}


def brainy(**change):
    lists = {**LISTS, **change}
    return {"clues": {k: {"clue": f"{v}: Clue {k}", "enum": COUNTS[k]} for k, v in lists.items()}, "labels": {}, "preamble": said}


body = passes("cells named from a middle column", brainy(), row)
check("its lights, grid and drawing pass a filed puzzle's checks", checked(body) == [], checked(body))
check("a clue has the cells it lists, by their names", body["entries"][0]["route"] == LISTS["a"] and cells(body["entries"][0]) == [(1, 6), (0, 4), (1, 4), (2, 2), (1, 0)],
      cells(body["entries"][0]))
check("a count with a word in it stays in the clue", body["entries"][1]["clue"] == {"text": "Clue b (6, hyphen)"}, body["entries"][1]["clue"])
check("no name is printed in a cell", not any(name for line in body["squareLabels"] for name in line) and body["squareNames"][4] == ["1-1L", "2", "1-1R"])
moved = copy.deepcopy(body)
moved["squareNames"][4][0] = "1-1X"
check("a list that is not of the squares' names is a fault", checked(moved) != [])
moved = copy.deepcopy(body)
moved["entries"][0]["cells"][1:3] = moved["entries"][0]["cells"][2:0:-1]
check("cells in another order than the list names are a fault, though no two need touch", any("is not its cells" in f for f in checked(moved)), checked(moved))
check("names beside printed ones are a fault", checked({**body, "squareLabels": body["squareNames"]}) != [])
check("names on lights that are not listed are a fault", checked({**body, "lightPaths": "line"}) != [])
held("a cell the board has not", brainy(a="0, 1-1L, 2, 3-2R, 6"), row, "'3-2R'")
held("a list shorter than its count", brainy(a="0, 1-1L, 2, 6"), row, "counts 5 letters")
held("a cell in no list", brainy(a="0, 1-1L, 2, 3, 6"), row, "no clue lists the cells ['3-1R']")
held("a hexagon of another size than the preamble's", brainy(), {"brain": {**row["brain"], "column": 7}}, "how many cells")

# The four hands of a deal: a light to each suit of each hand, with clues to two of them.
said = ("The fifty-two cards in a pack are given letter values. The letters of the cards in the suits held by North, South, East, and West form words.")
DEAL = {"North": [3, 3, 2, 5], "West": [4, 3, 4, 2], "East": [4, 3, 3, 3], "South": [2, 4, 4, 3]}
NAMED = {f"unnumbered-{k}": f"{hand}. {suit}" for k, (hand, suit) in enumerate(((h, s) for h in "NS" for s in "♠♥♦♣"), 1)}


def bridge(labels=NAMED, **counts):
    enums = dict(zip(labels, ("3", "3", "2", "5", "2", "4", "2 abbrevs., 2, 2", "3"))) | counts
    return {"clues": {k: {"clue": f"Clue {k}", "enum": enums[k]} for k in labels}, "labels": labels, "preamble": said}


body = passes("four hands of cards", bridge(), {"hands": DEAL})
check("its lights, grid and drawing pass a filed puzzle's checks too", checked(body) == [], checked(body))
check("each clue is for its suit of its hand", [(e["label"], e["length"]) for e in body["entries"]]
      == list(zip(NAMED.values(), (3, 3, 2, 5, 2, 4, 4, 3))) and len(body["unclued"]) == 8, body["entries"])
check("a count of abbreviations stays in the clue", body["entries"][6]["clue"] == {"text": "Clue unnumbered-7 (2 abbrevs., 2,2)"}, body["entries"][6]["clue"])
check("a label not printed beside the board is a fault", checked({**body, "entries": [{**body["entries"][0], "label": "X. ♠"}, *body["entries"][1:]]}) != [])
check("hands that are not the diagram's are a fault", "not the suits" in str(tiles.hands_fault({**body, "cardHands": {**DEAL, "North": DEAL["South"], "South": DEAL["North"]}})))
check("without the hands, lights that cross nothing are a fault", any("crossing nothing" in f for f in checked({k: v for k, v in body.items() if k != "cardHands"})))
held("a hand of twelve cards", bridge(), {"hands": {**DEAL, "West": [4, 3, 4, 1]}}, "thirteen")
held("a count that is not its suit's", bridge(**{"unnumbered-4": "4"}), {"hands": DEAL}, "has 5 squares")
held("a clue named for no hand", bridge({**NAMED, "unnumbered-1": "N."}), {"hands": DEAL}, "not named by a hand")

# Lights that follow the M\u00f6bius path of the page's example from a square the solver finds (Listener 3033), and lettered ones entered plainly.
said = ("The two across and two down clues are entered normally. All other clues are to be entered following the \u2018M\u00f6bius\u2019 path as \u2018Listener\u2019 in the "
        "example shown; the starting position must be determined by other words cross-checking.")
looped = page([*map(str, range(1, 6)), "a-across", "b-down", "c-down", "d-across"], said)
for k, clue in looped["clues"].items():
    clue["enum"] = "8" if k == "3" else "4"
row = {"loops": {"size": [4, 4], "numbers": {"1": [1, 1], "2": [3, 1], "3": [2, 2], "4": [1, 3], "5": [3, 3]}, "letters": {"a": [0, 0], "b": [1, 0], "c": [3, 0], "d": [0, 3]}}}
body = passes("lights along a M\u00f6bius path", looped, row)
by = {e["number"]: e for e in body["entries"]}
check("a light goes along the path, which crosses itself, from the topmost square", cells(by[3]) == [(0, 0), (1, 1), (2, 2), (3, 3), (3, 0), (2, 1), (1, 2), (0, 3)], cells(by[3]))
check("one by the edge has the four squares about its number", cells(by[1]) == [(1, 0), (0, 1), (0, 0), (1, 1)] or cells(by[1]) == [(0, 0), (1, 1), (1, 0), (0, 1)], cells(by[1]))
check("the lettered lights alone start where they are told", body["startHidden"] == {"squares": "light", "way": "path", "told": ["6-across", "7-down", "8-down", "9-across"]}, body["startHidden"])
held("a preamble that does not say so", {**looped, "preamble": said.replace("following the", "near the")}, row, "follow the path of the example")
off = {**body, "preamble": said, "entries": [{**e, "cells": [*e["cells"][:1], e["cells"][2], e["cells"][1], e["cells"][3]]} if e["number"] == 4 else e for e in body["entries"]]}
check("a light that leaves the path is a fault", ring_lights.path_faults({**body, "preamble": said}) == [] and "do not follow one path" in str(ring_lights.path_faults(off)), ring_lights.path_faults(off))
check("so is the rule on a page that does not say it", "goes with a preamble" in str(ring_lights.path_faults({**body, "preamble": "Solve."})))

sys.exit(1 if fails else 0)
