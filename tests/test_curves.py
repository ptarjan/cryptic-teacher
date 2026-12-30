#!/usr/bin/env python3
# Cells between typed curves (`board` of the shape `tiles` with `curves`): the checks pass a right board and refuse each wrong
# copy, the app draws the cells the checks have, and a light that goes round is ordered by where its cells lie.
#
#     python3 tests/test_curves.py
import copy
import json
import subprocess
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import detailed_below as check
from _check import fails

import curves
import puzzle_integrity as pi
import puzzle_schema
import ring_lights
import tiles

ROOT = Path(__file__).resolve().parent.parent


def light(number, *cells, **more):
    return {"number": number, "direction": "across", "position": {"x": cells[0][0], "y": cells[0][1]}, "length": len(cells),
            "cells": [{"x": x, "y": y} for x, y in cells], "clue": {"text": "A clue"}, "solution": None, **more}


HALF = [{"times": 2, "turn": 180, "about": [0, 0]}]
#: Two ring-bands that overlap. Each has a short line outwards and one inside the other's hole, so six cells; the two where the bands
#: cross are cells of both. The second band is the first turned half round.
BANDS = {"id": "curves-1", "dimensions": {"cols": 5, "rows": 2}, "lightPaths": "line", "startHidden": {"squares": "light", "way": "clockwise"},
         "squareLabels": [["1", "", "", "", ""], ["2", "", "", "", ""]],
         "board": {"shape": "tiles", "curves": [
             {"circle": [-1.6, 0, 3], "repeat": HALF}, {"circle": [-1.6, 0, 2], "repeat": HALF},
             {"points": [[-4.6, 0], [-3.6, 0]], "repeat": HALF}, {"points": [[0.4, 0], [1.4, 0]], "repeat": HALF}],
             "cells": [{"at": [x, 0], "in": at, "repeat": [{**HALF[0], "at": [0, 1]}]} for x, at in enumerate(
                 ([-3.4, -1.8], [0, -1.9], [0.7, -1.1], [0.7, 1.1], [-3.4, 1.8]))]},
         "entries": []}
RING = {1: [(0, 0), (1, 0), (2, 0), (3, 0), (1, 1), (4, 0)], 2: [(4, 1), (1, 0), (3, 1), (2, 1), (1, 1), (0, 1)]}
BANDS["entries"] = [light(n, *cells) for n, cells in RING.items()]


def grid(cols, rows, on):
    """Two steps of a `repeat`, across the page and down it; `on`, whether the cells of the grid step too."""
    return [{"times": n, **({"at": at} if on else {}), "by": at} for n, at in ((cols, [2, 0]), (rows, [0, 2])) if n > 1]


#: Two pin-wheels side by side: circles through the corners of the squares they stand on, each a centre and four lenses, one of
#: them the other's too.
WHEELS = {"id": "curves-2", "dimensions": {"cols": 5, "rows": 3}, "lightPaths": "line", "startHidden": {"squares": "compass", "centre": "end"},
          "squareLabels": [["", "", "", "", ""], ["", "1", "", "2", ""], ["", "", "", "", ""]],
          "board": {"shape": "tiles", "curves": [{"circle": [-1, -1, 1.4142], "repeat": grid(4, 3, False)}],
                    "cells": [{"at": [1, 1], "in": [1, 1], "repeat": grid(2, 1, True)}, {"at": [1, 0], "in": [1, 0], "repeat": grid(2, 2, True)},
                              {"at": [0, 1], "in": [0, 1], "repeat": grid(3, 1, True)}]},
          "entries": [light(n, (x, 0), (x + 1, 1), (x, 2), (x - 1, 1), (x, 1)) for n, x in ((1, 1), (2, 3))]}
#: A line of many points, as a page's own rules: two cells, one of them shaped as an L.
RULED = {"id": "curves-3", "dimensions": {"cols": 2, "rows": 1}, "lightPaths": "line", "squareLabels": [["1", ""]],
         "board": {"shape": "tiles", "curves": [{"points": [[0, 0], [2, 0], [2, 1], [0, 1], [0, 0]]}, {"points": [[1, 0], [1, 0.5], [0.5, 0.5], [0.5, 1]]}],
                   "cells": [{"at": [0, 0], "in": [0.3, 0.3]}, {"at": [1, 0], "in": [1.5, 0.5]}]},
         "entries": [{k: v for k, v in light(1, (0, 0), (1, 0)).items() if k != "cells"}]}
RIGHT = {"overlapping bands": BANDS, "pin-wheels": WHEELS, "ruled lines": RULED}


def faults(puzzle):
    flags = []
    pi.check_paths(puzzle, flags)
    return [why for _, _, why in flags]


def shape_faults(puzzle):
    return [why for why in puzzle_schema.validate(puzzle_schema.order(copy.deepcopy(puzzle))) if "board" in why]


for e in BANDS["entries"]:
    ring_lights.set_cells(e, ring_lights.unlaid(BANDS, e))
for name, puzzle in RIGHT.items():
    check(f"a board of {name} passes", (faults(puzzle), shape_faults(puzzle)) == ([], []), (faults(puzzle), shape_faults(puzzle)))


def refuses(what, puzzle, needle, mutate):
    p = copy.deepcopy(puzzle)
    mutate(p)
    said = faults(p)
    check(f"refuses {what}", any(needle in why for why in said), said)


def curve(n, **new):
    return lambda p: p["board"]["curves"].__setitem__(n, new)


def cell(n, **new):
    return lambda p: p["board"]["cells"][n].update(new)


refuses("a line that ends on nothing", BANDS, "on no other", curve(2, points=[[-4.6, 0], [-4, 0]], repeat=HALF))
refuses("a curve no cell lies along", BANDS, "curve 4 is no cell's side", lambda p: p["board"]["curves"].append({"circle": [9, 9, 1]}))
refuses("a point where nothing closes", BANDS, "close round no cell", cell(0, **{"in": [-8, 0]}))
refuses("a point on a line", RULED, "is on a line", cell(0, **{"in": [0.01, 0.3]}))
refuses("two cells that are one", RULED, "are one piece", cell(1, **{"in": [0.2, 0.2]}))
refuses("a cell with a circle loose in it", RULED, "loose inside it", lambda p: p["board"]["curves"].append({"circle": [1.5, 0.5, 0.2]}))
refuses("lengths in other units", RULED, "type the curves in squares", lambda p: p["board"].update(
    curves=[{"points": [[100 * x, 100 * y] for x, y in c["points"]]} for c in p["board"]["curves"]],
    cells=[{**c, "in": [100 * v for v in c["in"]]} for c in p["board"]["cells"]]))
refuses("a cell with no point in it", RULED, "typed by a point", lambda p: p["board"]["cells"][0].pop("in"))
refuses("a curve that is two", RULED, "a `circle` or the `points`", curve(0, circle=[0, 0, 1], points=[[0, 0], [1, 0]]))
refuses("a line that stands still", RULED, "two points in one place", curve(0, points=[[0, 0], [0, 0]]))
refuses("a repeat that says no place", BANDS, "a repeat says", curve(0, circle=[0, 0, 1], repeat=[{"times": 2}]))
refuses("a turn about nothing", BANDS, "a repeat says", curve(0, circle=[0, 0, 1], repeat=[{"times": 2, "turn": 90}]))
refuses("a cell off the grid", BANDS, "off the 5x2 grid", cell(0, at=[5, 0]))
refuses("two cells at one place", BANDS, "two cells are typed", cell(0, at=[1, 0]))
refuses("curves and a net", RULED, "has no curves", lambda p: p["board"].update(net="halves"))
refuses("cells typed by corners beside curves", RULED, "has no points", lambda p: p["board"].update(points=[[0, 0], [1, 0], [1, 1]]))
refuses("a light whose cells do not touch", BANDS, "share no side", lambda p: ring_lights.set_cells(p["entries"][0], [(0, 0), (1, 0), (2, 0), (1, 1), (4, 0)]))
refuses("an unsolved ring begun elsewhere", BANDS, "clockwise from the top left", lambda p: ring_lights.set_cells(
    p["entries"][0], [*ring_lights.unlaid(p, p["entries"][0])[1:], ring_lights.unlaid(p, p["entries"][0])[0]]))
check("a curve of no shape is refused", shape_faults({**RULED, "board": {**RULED["board"], "curves": [{"arc": [0, 0, 1]}]}}) != [])

# The cell where two bands cross is one, and both lights go through it.
has = tiles.corners(BANDS["board"], 5, 2)
check("two bands of six cells have ten between them", len(has) == 10)
check("each light goes once round its own band", all(ring_lights.unlaid(BANDS, e) in ring_lights.ways(RING[e["number"]], ring_lights.rule_of(BANDS))
                                                     for e in BANDS["entries"]))
order = ring_lights.unlaid(BANDS, BANDS["entries"][0])
check("in the order they lie on the page", any(RING[1][i:] + RING[1][:i] == order for i in range(6)), order)
rule = ring_lights.rule_of(BANDS)
found = ring_lights.placings({"1": order, "2": ring_lights.unlaid(BANDS, BANDS["entries"][1])}, {"1": "ABCDEF", "2": "BKLEMN"}, rule, {(0, 0): "A"})
check("a fill finds where each begins", found == [{"1": RING[1], "2": [(1, 0), (4, 1), (0, 1), (1, 1), (2, 1), (3, 1)]}], found)

# The app draws the corners the checks work out, and walks a light the same way round.
JS = """Promise.all(["curves", "entry", "state"].map((m) => import(`./web/app/${m}.js`))).then(([{ curvedNet }, { walkOf }, { S }]) => {
  const out = JSON.parse(require("fs").readFileSync(0)).map((p) => {
    S.P = p;
    return { put: curvedNet(p.dimensions, p.board).put, walks: p.entries.map((e) => walkOf(e).map(({ x, y }) => [x, y])) };
  });
  console.log(JSON.stringify(out));
});"""
#: As close as a page has them: twelve bands about a clock, and a line that meets a curve a hair short.
SPOKES = {"times": 12, "turn": 30, "about": [0, 0]}
CLOCK = {"id": "curves-4", "dimensions": {"cols": 1, "rows": 12}, "board": {"shape": "tiles", "curves": [
    {"circle": [0, -6.318, 3.03], "repeat": [SPOKES]}, {"circle": [0, -6.318, 2.03], "repeat": [SPOKES]},
    {"points": [[0, -9.338], [0, -8.358]], "repeat": [SPOKES]}], "cells": [{"at": [0, 0], "in": [0.9, -8.7], "repeat": [{**SPOKES, "at": [0, 1]}]}]},
    "entries": []}
drawn = json.loads(subprocess.run(["node", "-e", JS], input=json.dumps([*RIGHT.values(), CLOCK]), cwd=ROOT, stdout=subprocess.PIPE, text=True,
                                  check=True).stdout)
for puzzle, app in zip([*RIGHT.values(), CLOCK], drawn, strict=True):
    ours = {f"{x},{y}": points for (x, y), points in curves.cells(puzzle["board"]).items()}
    check(f"the app has the cells of {puzzle['id']} where the checks have them", set(ours) == set(app["put"]) and all(
        len(points) == len(app["put"][at]) and all(abs(a - b) < 1e-6 for p, q in zip(points, app["put"][at], strict=True) for a, b in zip(p, q, strict=True))
        for at, points in ours.items()))
    walks = [[(c["x"], c["y"]) for c in e.get("cells") or ()] or [(0, 0), (1, 0)] for e in puzzle["entries"]]
    check(f"and walks its lights as they are filed: {puzzle['id']}", [[tuple(at) for at in walk] for walk in app["walks"]] == walks, app["walks"])

sys.exit(1 if fails else 0)
