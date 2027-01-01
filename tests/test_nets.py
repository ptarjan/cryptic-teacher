#!/usr/bin/env python3
# The figures a `tiles` board may be (tools/nets.py): diamonds in squares, a solid, a shield, a dome, joined circles and a globe in two maps. They
# tile with no gap or overlap, the app draws them where the checks have them, the filer reads each page's lights off them
# (tools/tiled_pages.py), and wrong copies are refused. Lights that go round from a start nobody tells, and a page with no clue.
#
#     python3 tests/test_nets.py
import copy
import datetime
import itertools
import json
import subprocess
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import apply_solution
import groups
import nets
import puzzle_integrity as pi
import puzzle_io
import puzzle_schema
import ring_lights
import solve_packet
import tiles
import typed_boards

ROOT = Path(__file__).resolve().parent.parent
RIM = list("abcd") * 2
BOARDS = {   # name: (columns, rows, the board, its area or None where its cells stand apart)
    "diamonds": (6, 9, {"net": "diamonds"}, 24),
    "solid": (4, 9, {"net": "isometric", "heights": [[1, 2, 2, 2], [0, 1, 2, 2], [0, 1, 1, 2]]}, None),
    "shield": (7, 8, {"net": "shield", "straight": 2, "tips": [6, 4, 2, 1]}, None),
    "split shield": (7, 8, {"net": "shield", "straight": 2, "tips": [6, 4, 2, 0], "split": 1}, None),
    "dome": (10, 6, {"net": "dome", "layers": 2, "spaces": 2, "sectors": RIM, "radius": [4, 2], "heights": [1, 1, 1.5]}, None),
    "triangle of circles": (9, 4, {"net": "circles", "sides": 3, "corners": ["A", "B", "C"]}, None),
    "square of circles": (12, 4, {"net": "circles", "sides": 4, "corners": ["A", "B", "C", "D"], "joins": "edges"}, None),
    "globe": (5, 5, {"net": "globe", "hemispheres": [2, 1], "turn": [8, 20]}, None)}
cells = {name: tiles.corners({"shape": "tiles", **board}, cols, rows) for name, (cols, rows, board, _) in BOARDS.items()}
for name, (cols, rows, board, area) in BOARDS.items():
    has = cells[name]
    check(f"{name}: its sizes fit", tiles.size_fault(board, cols, rows) is None)
    check(f"{name}: every cell goes clockwise, and none lies on another", all(tiles.area(q) > .02 for q in has.values())
          and not any(tiles.overlap(a, b) for a, b in itertools.combinations(has.values(), 2)))
    if area:
        check(f"{name}: no gap", abs(sum(map(tiles.area, has.values())) - area) < 1e-6)
check("a solid shows as many faces as its piles have each way", len(cells["solid"]) == 7 + 6 + 10)
outline = sum(tiles.area(q) for (x, y), q in cells["shield"].items() if y >= 2)
strips = sum((7 - 2 * nets._bend(0, j / 40 + 1 / 80, 7, [6, 4, 2, 1])) / 40 for j in range(240))
check("a shield has no gap inside its outline", abs(outline - strips) < .15, (outline, strips))
check("the middle line of a shield may part the first cells under the squares in two",
      [x for x, y in sorted(cells["split shield"]) if y == 2] == [0, 1, 2, 4, 5, 6] and (3, 3) in cells["split shield"])
check("circles count 1, 3, 6, 9", [sum(y == k for _, y in cells["triangle of circles"]) for k in range(4)] == [1, 3, 6, 9])

JS = """import("./web/app/tiles.js").then(({ tiles }) => {
  const puzzles = JSON.parse(require("fs").readFileSync(0));
  console.log(JSON.stringify(puzzles.map((p) => {
    const b = tiles(p.dimensions, p.board, p), cells = {};
    for (let y = 0; y < p.dimensions.rows; y++) for (let x = 0; x < p.dimensions.cols; x++) if (b.has(x, y)) cells[`${x},${y}`] = b.square(x, y).sides.t.slice(0, -1);
    return { cells, bars: b.bars.map((line) => line.length), lines: b.lines.length, names: b.names.map((n) => n.text), right: b.step(1, 1, 1, 0) };
  })));
});"""
BARS = {"solid": [[1, 0, 2, 0], [1, 1, 2, 1], [2, 6, 2, 7]], "shield": [[0, 3, 1, 3], [0, 0, 1, 0]], "globe": [[1, 2, 1, 3], [4, 1, 0, 1], [0, 0, 3, 1]]}
asked = [{"dimensions": {"cols": cols, "rows": rows}, "board": {"shape": "tiles", **board, "bars": BARS.get(name, [])}} for name, (cols, rows, board, _) in BOARDS.items()]
drawn = dict(zip(BOARDS, json.loads(subprocess.run(["node", "-e", JS], input=json.dumps(asked), cwd=ROOT, stdout=subprocess.PIPE, text=True, check=True).stdout)))


def placed(some):
    left, top = (min(q[k] for points in some.values() for q in points) for k in (0, 1))
    return {at: [(x - left, y - top) for x, y in points] for at, points in some.items()}


for name in BOARDS:
    ours, app = placed({f"{x},{y}": q for (x, y), q in cells[name].items()}), placed(drawn[name]["cells"])
    check(f"the app draws the cells of {name} where the checks have them", set(ours) == set(app) and all(
        len(ours[at]) == len(app[at]) and all(abs(a - b) < .003 for p, q in zip(ours[at], app[at], strict=True) for a, b in zip(p, q, strict=True)) for at in ours))
check("a bar along a curve is all of it, one between squares a line, one over a step of a solid is drawn",
      drawn["shield"]["bars"] == [5, 2] and drawn["solid"]["bars"] == [2, 2, 2], (drawn["shield"]["bars"], drawn["solid"]["bars"]))
check("a bar where two maps of a globe meet is drawn on both, and one on a ring or about a pole once", drawn["globe"]["bars"] == [4, 4, 2, 4], drawn["globe"]["bars"])
check("a column of a globe goes on over the rims, and nothing else does", [nets.steps((1, 2), two, BOARDS["globe"][2]) for two in ((1, 3), (2, 3))] == [True, False])
check("a globe whose preamble names none is refused", "hemispheres of one globe" in " ".join(tiles.faults(
    {"dimensions": {"cols": 5, "rows": 5}, "board": {"shape": "tiles", **BOARDS["globe"][2]}, "preamble": "Two round maps.", "entries": []})))
check("a dome is named round its rim, circles at their corners", drawn["dome"]["names"] == RIM and drawn["square of circles"]["names"] == list("ABCD"))
check("lines join circles: all neighbours, or a layer's and the edges alone", (drawn["triangle of circles"]["lines"], drawn["square of circles"]["lines"]) == (
    18 + 3 + 9 + 15, 24 + 4 * 3), (drawn["triangle of circles"]["lines"], drawn["square of circles"]["lines"]))

for what, name, change, needle in (
        ("half a square", "diamonds", {"cols": 5}, "three rows by three columns"),
        ("a pile that hides a face", "solid", {"heights": [[2, 1]]}, "hides a face"),
        ("a solid of another size", "solid", {"rows": 8}, "with a row between them"),
        ("a shield of even width", "shield", {"cols": 6}, "is odd"),
        ("a line that turns back", "shield", {"tips": [6, 7, 2, 1]}, "less deep than the one before"),
        ("a line too shallow for an arc", "shield", {"tips": [6, 2, 1.6, 1]}, "far from the middle"),
        ("a middle line past the columns it parts", "split shield", {"split": 3}, "end after 2"),
        ("a shield of other rows", "shield", {"straight": 3}, "has 9 rows"),
        ("sectors that share no space", "dome", {"spaces": 3}, "do not fit"),
        ("two radii of one name", "dome", {"sectors": ["a"] * 8}, "one name"),
        ("a height too few", "dome", {"heights": [1]}, "heights for the 3 rows"),
        ("a middle wider than its dome", "dome", {"radius": [2, 4]}, "radius of the dome"),
        ("corners that are not its sides", "triangle of circles", {"corners": ["A", "B", "C", "D"]}, "do not name 3 corners"),
        ("a globe a ring short", "globe", {"rows": 4}, "has 5 rows with its poles"),
        ("a layer too few", "triangle of circles", {"rows": 3}, "have 6 columns")):
    cols, rows, board, _ = BOARDS[name]
    said = tiles.size_fault({**board, **{k: v for k, v in change.items() if k not in ("cols", "rows")}}, change.get("cols", cols), change.get("rows", rows))
    check(f"refuses {what}", needle in (said or ""), said)


# ---------- the filer: two readers, two rows

def clue(count=None):
    return {"clue": "Some words here", "enum": count and str(count)}


def page(clues, preamble, labels=None, **grid):
    typed = {"clues": clues, "labels": labels or {}, "preamble": preamble}
    return {"a": typed, "b": copy.deepcopy(typed)}, [grid, copy.deepcopy(grid)]


def solid(count=3):
    return {f"{k}-{'across' if k < 4 else 'down'}{tail}": clue(count) for tail in ("", "-2", "-3") for k in range(1, 7)}


T = {"shape": "tiles"}
SHIELD = {**T, "net": "shield", "straight": 2, "tips": [3, 1], "size": [3, 5], "numbers": {"1": [0, 0], "2": [1, 0], "3": [2, 0], "4": [0, 1], "5": [0, 2]}}
SHIELD_CLUES = {"1-across": clue(3), "4-across": clue(3), "5-across": clue(3), "1-down": clue(5), "2-down": clue(3), "3-down": clue(5)}
DOME = {**T, "net": "dome", "layers": 2, "spaces": 2, "sectors": list("abab"), "radius": [2, 1], "size": [4, 5],
        "numbers": {"1": [0, 3], "2": [1, 3], "3": [2, 3], "4": [3, 3], "5": [0, 4]}}
PAGES = {
    "pentagon": page({**{str(n): clue() for n in range(1, 5)}, "1-2": clue(), **{f"{n}-3": clue() for n in range(1, 5)}},
                     "Each hexagon is read clockwise from any side.", **T, net="pentagon", size=[4, 4], headings=["LEVEL", "UPRIGHT", "EDGES"]),
    "diamonds": page({**{f"{n}-across": clue() for n in range(1, 5)}, "a": clue(), "b": clue()}, "The rest go round in either direction.",
                     **T, net="diamonds", size=[6, 6]),
    "isometric": page(solid(), "Three grids on a solid.", **T, net="isometric", heights=[[3, 3, 3]] * 3, headings=["SOUTH", "WEST", "PLAN"]),
    "circles": page({}, "A digit goes in each circle.", **T, net="circles", sides=3, corners=["A", "B", "C"], size=[6, 3]),
    "shield": page(SHIELD_CLUES, "Fill the shield.", {"5-across": "5R"}, **SHIELD),
    "dome": page({**{f"{k}{name}": clue(2) for k in (1, 2) for name in "ab"}, "1-across": clue(4), "5-across": clue(4), **{f"{n}-down": clue(2) for n in range(1, 5)}},
                 "Radii are jumbled.", **DOME),
    "one ring": page({}, "Read round from either.", rings=[6], noClueList=True, starts={"A": 2, "B": 5})}
SOURCE = {"id": "listener-9999", "number": 9999, "date": "1950-01-01"}


def faults(puzzle):
    flags = []
    for one in (pi.check_paths, pi.check_loose, pi.check_clue_groups, pi.check_extra_cells):
        one(puzzle, flags)
    pi.check_shape(puzzle, datetime.date(2026, 1, 1), flags)
    return [why for _, _, why in flags] + apply_solution.check_geometry(puzzle)


def schema(puzzle):
    bare = {**puzzle, "entries": [{k: v for k, v in e.items() if v is not None} for e in puzzle["entries"]]}
    return [why for why in puzzle_schema.validate(puzzle_schema.order(bare)) if "source" not in why and "solutions" not in why]


filed = {}
for name, (typed, rows) in PAGES.items():
    body, why = typed_boards.board_puzzle(typed, rows)
    check(f"{name}: files", why is None, why)
    if body:
        filed[name] = {**SOURCE, **body}
        check(f"{name}: and passes every check", faults(filed[name]) == [] and schema(filed[name]) == [], (faults(filed[name]), schema(filed[name])))


def squares(name, n, way):
    return next(groups.cells(e) for e in filed[name]["entries"] if (e["number"], e["direction"]) == (n, way))


p = filed["pentagon"]
check("hexagons level by level, one between them, and an edge for each last clue", squares("pentagon", 1, "across") == [(0, 0), (1, 0), (1, 1), (0, 1)]
      and squares("pentagon", 2, "across")[0] == (0, 2) and squares("pentagon", 1, "down")[0] == (1, 1) and len(p["offGrid"][0]["among"]) == 4)
check("the start is not told, but of the edges", p["startHidden"] == {"squares": "light", "way": "clockwise"} and squares("pentagon", 6, "across") == [(3, 3), (2, 3), (1, 3), (0, 3)])
p = filed["diamonds"]
check("a number in each diamond, a clue for a corner's four triangles and one for two sides", p["squareLabels"][1][1] == "1" and p["startHidden"] == {
    "squares": "light", "centre": "any"} and [(line["label"], line.get("answers", 1)) for line in p["offGrid"]] == [("A", 1), ("B", 2)] and len(p["drawn"]) == 2)
p = filed["isometric"]
ids = {e["label"]: f"{e['number']}-{e['direction']}" for e in p["entries"]}
check("a solid's first and last clues are its own side's, the others another side's", p["offGrid"][0]["among"] == [ids["south 1"]]
      and p["offGrid"][5]["among"] == [ids["south 6"]] and p["offGrid"][7]["among"] == [ids["south 2"], ids["plan 2"]] and p["offGrid"][6]["heading"] == "WEST")
check("a shield's column bends to the middle, and R turns a light", squares("shield", 1, "down") == [(0, 0), (0, 1), (0, 2), (1, 3), (1, 4)]
      and squares("shield", 5, "across") == [(2, 2), (1, 2), (0, 2)])
check("a dome's radii take their names, its spaces are unclued", {e.get("label") for e in filed["dome"]["entries"]} == {None, "1a", "1b", "2a", "2b"}
      and filed["dome"]["unclued"][0]["cells"] == [{"x": 0, "y": 2}, {"x": 2, "y": 2}])
for name in ("circles", "one ring"):
    p = filed[name]
    check(f"{name}: a page with no clue counts as whole, all digits", p["noClueList"] and p["numeric"] and puzzle_io.clue_coverage(p)["present"] == len(p["entries"]))
check("a ring begins at its first letter", groups.cells(filed["one ring"]["entries"][0])[0] == (1, 0) and filed["one ring"]["squareLabels"][0][4] == "B")

NO_LIGHTS = "Each hexagon holds a word of four letters."
for what, name, change, needle in (
        ("a clue too few", "pentagon", lambda t, g: t["clues"].pop("4"), "not the same"),
        ("words that tell no way round", "pentagon", lambda t, g: t.update(preamble=NO_LIGHTS), "which way a light goes round"),
        ("headings that are not the page's", "pentagon", lambda t, g: g.update(headings=["LEVEL"]), "`headings`"),
        ("a letter with no line", "diamonds", lambda t, g: t["clues"].update(c=clue()), "not the same"),
        ("a bar on one side of a solid alone", "isometric", lambda t, g: g.update(bars=[[0, 0, 1, 0], [1, 0, 2, 0]]), "as many lights each way"),
        ("a count no light of the other sides has", "isometric", lambda t, g: t["clues"].update({"2-across": clue(4)}), "no light it may be for"),
        ("a count that is not the light's", "shield", lambda t, g: t["clues"].update({"1-down": clue(4)}), "has 5 cells"),
        ("a light with no clue", "shield", lambda t, g: t["clues"].pop("3-down"), "3-down"),
        ("a light at no number", "shield", lambda t, g: g["numbers"].pop("4"), "4-across"),
        ("a radius with no clue", "dome", lambda t, g: t["clues"].pop("2b"), "no clue is typed for"),
        ("a clue where there are none", "circles", lambda t, g: t["clues"].update({"1-across": clue()}), "not the same"),
        ("no words at all", "circles", lambda t, g: t.update(preamble=None), "preambles"),
        ("a grid of no size", "shield", lambda t, g: g.pop("size"), "`size`"),
        ("a net without its numbers", "shield", lambda t, g: g.pop("tips"), "its tips"),
        ("a ring with no letter", "one ring", lambda t, g: g.pop("starts"), "`starts`")):
    typed, rows = copy.deepcopy(PAGES[name])
    for t, g in zip(typed.values(), rows, strict=True):
        change(t, g)
    why = typed_boards.board_puzzle(typed, rows)[1] or ""
    check(f"holds a page with {what}", needle in why, why)


def linked(typed, rows, label="4 & 1R", ends="6-7", count=6):
    """The shield with one clue for two of its lights, and a light up its middle line named by the numbers at its two ends."""
    for t, g in zip(typed.values(), rows, strict=True):
        t["clues"].update({"4-across": clue(count), "1-across": clue(), "6-down": clue(3)})
        t["labels"] = {"4-across": label, "6-down": ends}
        g["numbers"] = {**g["numbers"], "6": [1, 4], "7": [1, 2]}
        g["lights"] = {"6-down": [[1, 4], [1, 3], [1, 2]]}
    return typed_boards.board_puzzle(typed, rows)


body, why = linked(*copy.deepcopy(PAGES["shield"]))
by = {f"{e['number']}-{e['direction']}": e for e in (body or {}).get("entries", ())}
check("one clue for two lights joins them, and the R of one turns that one", why is None and by["4-across"].get("group") == ["4-across", "1-across"]
      and by["1-across"].get("label") == "1R" and by["1-across"]["cells"][0] == {"x": 2, "y": 0} and "label" not in by["4-across"], why)
check("a light named by the numbers at its two ends goes up the middle line", why is None and by["6-down"].get("label") == "6-7" and faults({**SOURCE, **body}) == [], why)
for what, asked, needle in (("a linked count that is not of both lights", {"count": 3}, "has 6 cells"), ("a linked light the grid has not", {"label": "4 & 9"}, "no two lights"),
                            ("a light named by numbers not at its ends", {"ends": "6-5"}, "two ends")):
    why = linked(*copy.deepcopy(PAGES["shield"]), **asked)[1] or ""
    check(f"holds a page with {what}", needle in why, why)
check("a light goes up the middle line and no light down it", nets.steps((1, 4), (1, 3), SHIELD) and nets.steps((1, 3), (1, 4), SHIELD) is None)
typed, rows = copy.deepcopy(PAGES["shield"])
rows[1]["tips"] = [3, 2]
check("holds a page whose two rows differ", "no two readings" in typed_boards.board_puzzle(typed, rows)[1])
typed, rows = copy.deepcopy(PAGES["shield"])
for t, g in zip(typed.values(), rows, strict=True):
    t["clues"].pop("3-down")
    g["unclued"] = ["3-down"]
body, why = typed_boards.board_puzzle(typed, rows)
check("a light typed as unclued is one", why is None and len(body["unclued"]) == 1 and faults({**SOURCE, **body}) == [], why)
# a board typed by its corners, its lights by their cells
typed, rows = page({"1-across": clue(2)}, "A square is cut in two halves.", **T, points=[[0, 0], [1, 0], [1, 1], [0, 1]], cells=[{"at": [0, 0], "corners": [0, 1, 3]}, {"at": [1, 1], "corners": [1, 2, 3]}],
                   size=[2, 2], lights={"1-across": [[0, 0], [1, 1]]}, numbers={"1": [0, 0]})
body, why = typed_boards.board_puzzle(typed, rows)
check("lights may be typed cell by cell", why is None and faults({**SOURCE, **body}) == [], why or faults({**SOURCE, **body}))


# ---------- wrong copies

def refuses(what, name, needle, mutate):
    puzzle = copy.deepcopy(filed[name])
    mutate(puzzle)
    said = faults(puzzle)
    check(f"refuses {what}", any(needle in why for why in said), said)


def entry(puzzle, n, way="across"):
    return next(e for e in puzzle["entries"] if (e["number"], e["direction"]) == (n, way))


refuses("an unsolved ring begun elsewhere", "pentagon", "clockwise from the top left", lambda p: ring_lights.set_cells(entry(p, 1), [(1, 0), (1, 1), (0, 1), (0, 0)]))
refuses("a ring whose cells do not touch", "pentagon", "share no side", lambda p: ring_lights.set_cells(entry(p, 1), [(0, 0), (3, 0), (3, 3), (0, 3)]))
refuses("a middle letter no rule speaks of", "diamonds", "has no `centre`", lambda p: p.update(startHidden={"squares": "light"}))
refuses("a number printed in another light", "pentagon", "in none of its squares", lambda p: p["squareLabels"][3].__setitem__(3, "1"))
refuses("a radius of other cells", "dome", "the board's own light 1a", lambda p: ring_lights.set_cells(next(e for e in p["entries"] if e.get("label") == "1a"), [(1, 0), (1, 1)]))
refuses("circles no line joins", "circles", "share no side", lambda p: ring_lights.set_cells(entry(p, 2, "down"), [(0, 0), (1, 1), (0, 2)]))
refuses("a line with fewer answers than lights", "diamonds", "not one for each", lambda p: p["offGrid"][1].pop("answers"))
refuses("a side of a solid with a line too few", "isometric", "not one for each", lambda p: p["offGrid"][7].pop("among"))
refuses("lines that share some lights, off a solid", "pentagon", "not one for each", lambda p: p["offGrid"][0]["among"].pop())
refuses("a clue on a page with none", "circles", "has a clue", lambda p: p["entries"][0].update(clue={"text": "Words"}))
refuses("no clue and no preamble", "circles", "no preamble says", lambda p: p.pop("preamble"))
refuses("lines on a page with none", "circles", "clue lines", lambda p: p.update(offGrid=[{"clue": {"text": "Words"}}]))
refuses("a page of blank clues that does not say so", "circles", "clues are blank", lambda p: p.pop("noClueList"))

# ---------- what a solver is told
said = {name: "\n".join(solve_packet.board_lines(p)) for name, p in filed.items()}
said["globe"] = "\n".join(solve_packet.figure_board_lines({"board": BOARDS["globe"][2]}))    # no page of this file is a globe
check("the packet says what the rows of each figure are", all(solve_packet.BOARD_FIGURES[name] in said[name] for name in solve_packet.BOARD_FIGURES))
check("and which way a light goes round, and that a page has no clue", "clockwise, from a square" in said["pentagon"] and "or anticlockwise" in said["diamonds"]
      and "in the middle" in said["diamonds"] and all("PRINTS NO CLUE" in said[name] for name in ("circles", "one ring")))
check("and that a line has an answer for each of its lights", "goes in each of" in "\n".join(solve_packet.line_lines(filed["diamonds"])))

# ---------- the fill turns the rings
puzzle = copy.deepcopy(filed["pentagon"])
letters = dict(zip(((x, y) for y in range(4) for x in range(4)), "ABCDEFGHIJKLMNOP", strict=True))
fill = {groups.entry_id(e): "".join(letters[at] for at in groups.cells(e)) for e in puzzle["entries"]}
turned = {k: v[2:] + v[:2] if len(groups.cells(entry(puzzle, int(k.split("-")[0]), k.split("-")[1]))) == 4 and int(k.split("-")[0]) < 5 else v for k, v in fill.items()}
check("the fill finds where each ring starts, and leaves the edges", ring_lights.turn(puzzle, turned) == []
      and all("".join(letters[at] for at in groups.cells(e)) == turned[groups.entry_id(e)] for e in puzzle["entries"]))
check("a plain run gets no cells by it", "cells" not in entry(puzzle, 5))
check("read the other way it does not fit where the page says clockwise", ring_lights.turn(copy.deepcopy(filed["pentagon"]), {**fill, "1-across": fill["1-across"][::-1]}) != [])
rule = {"squares": "light", "centre": "any"}
check("a light with a cell in the middle takes its letter anywhere, one without only round", len(ring_lights.ways([(0, 0), (2, 0), (2, 2), (0, 2), (1, 1)], rule)) == 40
      and len(ring_lights.ways([(2, 2), (3, 2), (3, 3), (2, 3)], rule)) == 8)

sys.exit(1 if fails else 0)
