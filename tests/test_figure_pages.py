#!/usr/bin/env python3
# Pages of one figure of their own (tools/figure_pages.py): each form lays a made-up page of its kind, the board's checks
# pass it, and a page whose words, clues or row do not fit the figure is held.
#
#     python3 tests/test_figure_pages.py
import copy
import sys

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import figure_pages
import puzzle_integrity as pi
import ring_lights
import tiled_pages
import tiles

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
body = passes("a clock", page(names, said, ": a light"), row)
check("each double clue goes among the twelve rings of eleven", [e["length"] for e in body["entries"]] == [11] * 12
      and [len(line["among"]) for line in body["offGrid"]] == [12] * 12)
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
check("a light whose start is told is read one way, and one whose start is not any way round",
      len(list(ring_lights.ways(cells(seven), ring_lights.rule_for(body["startHidden"], pi.entry_id(seven))))) == 1
      and len(list(ring_lights.ways(cells(seven), {"squares": "light", "way": "clockwise"}))) > 1)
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
body = passes("a pyramid", typed, row)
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

sys.exit(1 if fails else 0)
