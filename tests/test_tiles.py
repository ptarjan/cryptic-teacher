#!/usr/bin/env python3
# Boards whose cells are any polygon (`board` of the shape `tiles`), a round board's `centre` and `sides`, and `unruled`:
# the checks pass a right one and refuse each wrong copy, the filer lays them, and tools/tiles.py draws as the app does.
#
#     python3 tests/test_tiles.py
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import apply_solution
import file_typed_pages as typed
import puzzle_integrity as pi
import puzzle_schema
import drawn_art
import groups
import line_squares
import nets
import open_grid
import tiled_pages
import tiles

ROOT = Path(__file__).resolve().parent.parent


def light(number, *cells, direction="across"):
    """A light through `cells`, which are said where they are not the plain run of its direction."""
    (x, y), across = cells[0], direction == "across"
    run = all(at == (x + i * across, y + i * (not across)) for i, at in enumerate(cells))
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": len(cells),
            **({} if run else {"cells": [{"x": u, "y": v} for u, v in cells]}), "clue": {"text": "A clue"}, "solution": None}


def board(cols, rows, lights, labels=None, **keys):
    labels = {**{(e["position"]["x"], e["position"]["y"]): str(e["number"]) for e in lights}, **(labels or {})}
    names = [[labels.get((x, y), "") for x in range(cols)] for y in range(rows)]
    return {"id": "tiles-1", "dimensions": {"cols": cols, "rows": rows}, "lightPaths": "line", "squareLabels": names,
            "board": {"shape": "tiles", **keys}, "entries": lights}


BASKET = {"net": "halves", "cut": ["down", "across"]}
#: Two triangles that make a square, the square repeated along a row.
TYPED = {"points": [[0, 0], [1, 0], [1, 1], [0, 1]], "cells": [
    {"at": [0, 0], "corners": [0, 1, 3], "repeat": [{"times": 2, "at": [2, 0], "by": [1, 0]}]},
    {"at": [1, 0], "corners": [1, 2, 3], "repeat": [{"times": 2, "at": [2, 0], "by": [1, 0]}]}]}
CROSSED = board(3, 3, [light(1, (1, 0), (2, 1), (1, 2), (0, 1))], {(1, 1): "7"}, net="crossed", bars=[[1, 0, 2, 1]])
BRICKS = board(3, 2, [light(1, (0, 0), (1, 0)), light(2, (0, 1), (1, 1), (2, 1))], net="bricks", offsets=[.5, 0], bars=[[0, 0, 1, 1]])
RIGHT = {
    "crossed": CROSSED, "bricks": BRICKS,
    "web": board(6, 2, [light(1, (0, 0), (0, 1), direction="down"), light(2, (5, 0), (0, 0))], net="web", sides=3),
    "skew": board(2, 2, [light(1, (0, 0), (1, 0))], net="skew", lean=[.1, -.1]),
    "pentagon": board(4, 2, [light(1, (0, 0), (1, 0), (2, 0), (3, 0))], net="pentagon"),
    "halves": board(4, 1, [light(1, (0, 0), (1, 0), (2, 0), (3, 0))], net="halves"),
    "a basket": board(4, 2, [light(1, (0, 0), (1, 0))], **BASKET),
    "typed": board(4, 1, [light(1, (0, 0), (1, 0), (2, 0), (3, 0))], **TYPED)}


def faults(puzzle):
    flags = []
    pi.check_paths(puzzle, flags)
    return [why for _, _, why in flags]


def shape_faults(puzzle):
    return [why for why in puzzle_schema.validate(puzzle_schema.order(copy.deepcopy(puzzle))) if "board" in why or "unruled" in why]


for name, puzzle in RIGHT.items():
    check(f"a board of {name} passes", faults(puzzle) == [] and shape_faults(puzzle) == [])


def refuses(what, puzzle, needle, mutate):
    p = copy.deepcopy(puzzle)
    mutate(p)
    said = faults(p)
    check(f"refuses {what}", any(needle in why for why in said))
    if not any(needle in why for why in said):
        print(f"    said {said}", file=sys.stderr)


def keys(**new):
    return lambda p: p["board"].update(new)


refuses("another net's key", CROSSED, "has no offsets", keys(offsets=[0, 0, 0]))
refuses("bricks with no offsets", BRICKS, "says its offsets", lambda p: p["board"].pop("offsets"))
refuses("crossed lines in an even grid", CROSSED, "odd number", lambda p: p["dimensions"].update(cols=4))
refuses("an offset too few", BRICKS, "1 offsets for 2 rows", keys(offsets=[0]))
refuses("a web of other columns", RIGHT["web"], "has 8 columns", keys(sides=4))
refuses("a lean of nothing", RIGHT["skew"], "does not lean", keys(lean=[0, 0]))
refuses("half a hexagon", RIGHT["pentagon"], "two rows by two columns", lambda p: p["dimensions"].update(cols=3))
refuses("half a square", RIGHT["halves"], "two columns to a square", lambda p: p["dimensions"].update(cols=3))
refuses("the bars of a square grid", BRICKS, "has its bars in `board`", lambda p: p.update(bars=["r..", "..."]))
refuses("a light where there is no cell", CROSSED, "has no cell (0, 0)", lambda p: p["entries"].append(light(2, (0, 0))))
refuses("a mark where there is none", CROSSED, "a mark: the board has no cell", lambda p: p.update(marked=[{"x": 2, "y": 2}]))
refuses("a number where there is none", CROSSED, "label '9'", lambda p: p["squareLabels"][0].__setitem__(0, "9"))
refuses("a blank cell it has not", CROSSED, "none of the board's", lambda p: p.update(blank=["o..", "...", "..."]))
refuses("a light in a blank cell", BRICKS, "has no cell (2, 1)", lambda p: p.update(blank=["...", "..o"]))
refuses("a step between cells apart", BRICKS, "share no side", lambda p: p["entries"].append(light(3, (0, 0), (2, 1))))
refuses("a bar between cells apart", BRICKS, "is not between two cells", keys(bars=[[0, 0, 2, 1]]))
refuses("a bar given twice", BRICKS, "given twice", keys(bars=[[0, 0, 1, 1], [1, 1, 0, 0]]))

# What the numbered squares read is no path (the word square of Listener 1353): numbers 1 and 2 share no side.
APART = board(3, 2, [light(1, (0, 0), (1, 0)), light(2, (0, 1), (1, 1), (2, 1))], net="bricks", offsets=[.5, 0])
APART["squareLabels"] = [["1", "", ""], ["", "", "2"]]
APART["unclued"] = [{"cells": [{"x": 0, "y": 0}, {"x": 2, "y": 1}]}]
check("an unclued light over the numbered squares in order need not be a path", faults(APART) == [])
refuses("the numbered squares out of order", APART, "share no side", lambda p: p["unclued"][0]["cells"].reverse())
refuses("only some of the numbered squares", APART, "share no side",
        lambda p: p["squareLabels"][0].__setitem__(1, "3"))
refuses("a clued light over the numbered squares", APART, "share no side",
        lambda p: p["entries"].append(light(3, (0, 0), (2, 1))))

# Shaded areas the preamble has read downwards, clockwise round the grid (Listener 2766), lie apart.
AREAS = [(2, 3), (2, 4), (0, 3), (0, 4), (0, 0), (0, 1), (2, 0), (2, 1)]
SHADED = board(3, 5, [light(1, (0, 2), (1, 2), (2, 2))], net="bricks", offsets=[0, 0, 0, 0, 0])
SHADED.update(preamble="The shaded areas in the grid, read downwards, taking them in clockwise order round the grid, reveal the title.",
              marked=[{"x": x, "y": y, "shaded": True} for x, y in AREAS], unclued=[{"cells": [{"x": x, "y": y} for x, y in AREAS]}])


def reads(*order):
    return lambda p: p["unclued"][0].update(cells=[{"x": AREAS[n][0], "y": AREAS[n][1]} for n in order])


check("shaded areas read down and clockwise need not be a path", faults(SHADED) == [])
refuses("shaded areas taken anticlockwise", SHADED, "share no side", reads(6, 7, 4, 5, 2, 3, 0, 1))
refuses("two shaded areas out of turn", SHADED, "share no side", reads(2, 3, 0, 1, 4, 5, 6, 7))
refuses("a shaded area read upwards", SHADED, "share no side", reads(1, 0, 2, 3, 4, 5, 6, 7))
refuses("a shaded area in two parts", SHADED, "share no side", reads(0, 2, 3, 1, 4, 5, 6, 7))
refuses("a shaded square left out", SHADED, "share no side", reads(0, 1, 2, 3, 4, 5, 6))
refuses("areas apart on a page that does not say so", SHADED, "share no side", lambda p: p.update(preamble="Two squares are shaded."))
refuses("areas apart that are not shaded", SHADED, "share no side", lambda p: p["marked"].pop())

# One whole side of the board, on a page whose preamble speaks of its perimeter lines (Listener 3186): its points meet only at corners.
SIDED = board(5, 3, [light(1, (1, 0), (2, 1), (1, 2), (0, 1))], net="crossed")
SIDED.update(preamble="A quotation is begun in two of the perimeter lines.", unclued=[{"cells": [{"x": x, "y": 0} for x in (1, 3)]}])
check("a whole side of the board need not be a path", faults(SIDED) == [], faults(SIDED))
refuses("a side read backwards", SIDED, "share no side", lambda p: p["unclued"][0]["cells"].reverse())
refuses("a row inside the board", SIDED, "share no side", lambda p: p["unclued"][0].update(cells=[{"x": x, "y": 1} for x in (0, 2, 4)]))
refuses("a side on a page that does not say so", SIDED, "share no side", lambda p: p.update(preamble="A quotation is begun."))


def cell(n, **new):
    return lambda p: p["board"]["cells"][n].update(new)


refuses("a corner that is no point", RIGHT["typed"], "no point 9", cell(0, corners=[0, 1, 9]))
refuses("a point of no cell", RIGHT["typed"], "is no cell's corner", lambda p: p["board"]["points"].append([5, 5]))
refuses("a cell off the grid", RIGHT["typed"], "off the 4x1 grid", cell(0, at=[2, 0]))
refuses("two cells at one place", RIGHT["typed"], "two cells are typed", cell(1, at=[0, 0]))
refuses("corners the wrong way round", RIGHT["typed"], "once round it", cell(0, corners=[3, 1, 0]))
refuses("sides that cross", board(1, 1, [light(1, (0, 0))], points=[[0, 0], [3, 0], [1, 2], [1, -1]],
                                  cells=[{"at": [0, 0], "corners": [0, 1, 2, 3]}]), "once round it", lambda p: None)
refuses("cells over each other", RIGHT["typed"], "lie over each other", cell(0, corners=[0, 1, 2]))
refuses("cells typed and a net", RIGHT["typed"], "has no cells", keys(net="halves"))

# What a round page has in its middle, and ring lines straight between spokes.
ROUND = {"id": "round-1", "dimensions": {"cols": 6, "rows": 2}, "lightPaths": "line", "squareLabels": [["1", *[""] * 5], [""] * 6],
         "board": {"shape": "round", "rings": [6, 3], "sides": 3, "centre": {"deep": 1, "fill": "black"}},
         "entries": [light(1, (0, 0), (0, 1), direction="down")]}
check("a round board with a centre and sides passes", faults(ROUND) == [] and shape_faults(ROUND) == [])
refuses("sides that do not share a ring", ROUND, "sides do not share", keys(sides=6))
refuses("a filled centre of no depth", ROUND, "no depth", keys(centre={"deep": 0, "fill": "grey"}))
refuses("a centre on hexagons", ROUND, "has no centre", keys(shape="hex"))
check("a centre with no depth said is refused", shape_faults({**ROUND, "board": {**ROUND["board"], "centre": {"fill": "black"}}}) != [])

# Lines the paper leaves out of a grid of squares.
SQUARES = {"id": "plain-1", "dimensions": {"cols": 3, "rows": 2}, "bars": ["..b", "..."], "entries": [
    light(n, *((x, n - 1) for x in range(3))) for n in (1, 2)]}


def unruled(lines, **more):
    flags, puzzle = [], {**SQUARES, "unruled": lines, **more}
    pi.check_extra_cells(puzzle, flags)
    return str([why for _, _, why in flags]) + str(shape_faults(puzzle))


check("lines left out, or all of them, pass", unruled(["rb.", "..."]) == unruled("crosses") == "[][]")
for what, got, needle in (("rows of another shape", unruled(["r."]), "is not 2 rows of 3"), ("no line", unruled(["...", "..."]), "no line out"),
                          ("the grid's own edge", unruled(["..r", "..."]), "two white squares"), ("a bar", unruled(["..b", "..."]), "is in `bars`"),
                          ("a board", unruled("crosses", board={"shape": "diamond"}), "on a `board`"), ("another word", unruled("none"), "unruled")):
    check(f"unruled is refused for {what}", needle in got)

# The app draws the corners the checks work out.
JS = """import("./web/app/tiles.js").then(({ tiles }) => {
  const puzzles = JSON.parse(require("fs").readFileSync(0)), out = puzzles.map((p) => {
    const b = tiles(p.dimensions, p.board, p), cells = {};
    for (let y = 0; y < p.dimensions.rows; y++) for (let x = 0; x < p.dimensions.cols; x++) if (b.has(x, y)) cells[`${x},${y}`] = b.square(x, y).sides.t.slice(0, -1);
    return cells;
  });
  console.log(JSON.stringify(out));
});"""
ODD = [board(7, 5, [], net="crossed", numberSide=.7), board(5, 3, [], net="bricks", offsets=[-.5, 0, .25], width=4),
       board(24, 4, [], net="web", sides=6), board(4, 4, [], net="pentagon"), board(4, 3, [], net="halves", cut=["\\", "/"])]
drawn = json.loads(subprocess.run(["node", "-e", JS], input=json.dumps([*RIGHT.values(), *ODD]), cwd=ROOT, stdout=subprocess.PIPE,
                                  text=True, check=True).stdout)


def placed(cells):
    """The corners from the figure's own top left, to a thousandth."""
    left, top = (min(q[k] for points in cells.values() for q in points) for k in (0, 1))
    return {at: [(round(x - left, 3) + 0, round(y - top, 3) + 0) for x, y in points] for at, points in cells.items()}


def alike(one, two):
    return set(one) == set(two) and all(len(one[at]) == len(two[at]) and all(
        abs(a - b) < .003 for p, q in zip(one[at], two[at], strict=True) for a, b in zip(p, q, strict=True)) for at in one)


for puzzle, cells in zip([*RIGHT.values(), *ODD], drawn, strict=True):
    size = puzzle["dimensions"]
    ours = {f"{x},{y}": points for (x, y), points in tiles.corners(puzzle["board"], size["cols"], size["rows"]).items()}
    name = puzzle["board"].get("net", "typed")
    check(f"the app draws the cells of {name} where the checks have them", alike(placed(ours), placed(cells)))
    check(f"no two cells of {name} overlap", not any(tiles.overlap(a, b) for i, a in enumerate(ours.values()) for b in [*ours.values()][:i]))

# Two agreeing rows of listener_boards_eye.tsv lay a board of tiles on lights typed as those of a grid of squares.
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "boards.tsv"

    def rows(*grids):
        path.write_text("page\tgrid\twho\n" + "".join(f"tiles-1\t{json.dumps(g)}\tsomeone\n" for g in grids), encoding="utf-8")
        return typed.seen_boards(path)
    row = {"doc": "X1", "shape": "tiles", "net": "halves"}
    check("a reading of tiles is taken", rows(row, row)["tiles-1"] == [row, row])
    kept, typed.seen_boards.__defaults__ = typed.seen_boards.__defaults__, (path,)
    seen = typed.seen_shapes()["tiles-1"]
    typed.seen_boards.__defaults__ = kept
    values, why = typed.shape_values(seen)
    check("two alike give the page's board", why is None and values == {"board": {"shape": "tiles", "net": "halves"}})
    check("one, or two that differ, hold the page", all(typed.shape_values({"board": b})[0] is None for b in ([row], [row, {**row, "cut": ["down"]}])))
    try:
        rows({**row, "rings": [4]})
        check("another shape's key is refused", False)
    except ValueError:
        check("another shape's key is refused", True)
laid = {"dimensions": {"cols": 4, "rows": 1}, "entries": [light(1, (0, 0), (1, 0), (2, 0), (3, 0))]}
check("the board is laid on a grid's lights, which then print their own numbers", typed.lay_shapes(laid, values) is None
      and laid["lightPaths"] == "line" and laid["squareLabels"] == [["1", "", "", ""]] and faults({"id": "tiles-2", **laid}) == [])
check("a page of tiles typed as a round one is held", "typed as a grid's" in typed.board_puzzle({"a": {}, "b": {}}, [row, row])[1])

# A triangle cut into triangles, a light round each: a letter mirrored across a side is one cell of both lights.
said = "One letter goes to each side of a triangle, and the word is read clockwise."
reader = {"clues": {k: {"clue": "A clue", "enum": ""} for k in ("1", "2", "3")},
          "labels": {"1": "1-3", "2": "2-3", "3": "3-4"}, "preamble": said}
cut = {"shape": "tiles", "triangles": {"side": 2, "letters": 1, "clued": "heads", "at": "corner"}}
body, why = tiled_pages.tiled_puzzle({"a": reader, "b": reader}, cut)
check("a page of triangles is laid", why is None)
cells = [pi.groups.cells(e) for e in body["entries"]]
check("the four lights of a side of two have three cells each, nine in all, the middle one's shared with the other three",
      [len(c) for c in cells] == [3] * 4 and len({at for c in cells for at in c}) == 9)
check("a line is headed by its two lights, and says which of them another names",
      body["offGrid"][2]["lights"] == [["3-across", "4-across"]] and body["offGrid"][2]["shared"] == ["3-across"]
      and pi.named_faults(body, body["offGrid"]) == [])
unsaid = copy.deepcopy(body["offGrid"])
del unsaid[2]["shared"]
check("a light two lines name is refused unless each says so", "3-across: 3 answers" in str(pi.named_faults({**body, "offGrid": unsaid}, unsaid)))
plain = {**reader, "labels": {}, "clues": {k: {"clue": "A clue", "enum": ""} for k in "abcd"}}
body, why = tiled_pages.tiled_puzzle({"a": plain, "b": plain}, {"shape": "tiles", "triangles": {"side": 2, "letters": 2, "clued": "any"}})
check("lines for no numbered triangle go among all the lights, of six cells where a side has two letters",
      why is None and [e["length"] for e in body["entries"]] == [6] * 4 and all(len(o["among"]) == 4 for o in body["offGrid"]))

# The net of a dodecahedron: a word of five round each face the way its arrow goes, a letter in the middle, and the same letter
# either side of each edge of the solid.
said = ("The clues in group A lead to words of six letters; each contains all the (mixed) letters of a five-letter word, clued in group B, plus one extra letter. "
        "The five-letter words are inscribed round the pentagons (to read in the directions shown by the arrows) so that at each edge of the solid adjacent "
        "letters are the same. The central letters spell out a message.")
page = {"clues": {k: {"clue": f"Clue {k}", "enum": None} for k in [str(n) for n in range(1, 13)] + list("abcdefghjkmn")}, "labels": {}, "preamble": said}
arrows = {str(n): "clockwise" if n % 2 else "anticlockwise" for n in range(1, 13)}
solid = {"shape": "tiles", "dodecahedron": {"ways": arrows}}
body, why = tiled_pages.tiled_puzzle({"a": page, "b": page}, solid)
check("a dodecahedron is laid", why is None, why)
met = [tuple(map(tuple, pair)) for pair in body["edgesMatch"]]
check("thirty edges, each cell on one of them, and no two faces meet twice", len({at for pair in met for at in pair}) == 60
      and len({frozenset(y for _, y in pair) for pair in met}) == 30)
check("the checks of a tiled board, its edges and its lines pass it", faults({"id": "listener-9001", "title": "", **body}) == []
      and pi.grid_parts.faults(body, {}) == [] and pi.named_faults(body, body["offGrid"]) == [])
apart = {**body, "edgesMatch": body["edgesMatch"][:1]}
check("a word whose letters meet another's over an edge is crossed there, and one that meets none is not", apply_solution.check_geometry(body) == []
      and sum("crossing nothing" in why for why in apply_solution.check_geometry(apart)) == 10)
for what, wrong in {"is in two pairs": [*body["edgesMatch"], body["edgesMatch"][0]], "no cell of a light": [[[5, 0], [5, 1]]]}.items():
    check(f"edges that match wrongly are refused: {what}", what in str(pi.grid_parts.faults({**body, "edgesMatch": wrong}, {})))
check("nor without the preamble's word", "does not say" in str(pi.grid_parts.faults({**body, "preamble": "Fold it."}, {})))
solved, twin = copy.deepcopy(body), {a: b for pair in met for a, b in (pair, pair[::-1])}
letter = {at: chr(65 + k % 26) for k, pair in enumerate(met) for at in pair}
fill = {}
for e in solved["entries"]:
    ring = pi.groups.cells(e)
    ring = ring[::-1] if e["number"] % 2 == 0 else ring
    fill[f"{e['number']}-across"] = "".join(letter[at] for at in ring[2:] + ring[:2])
check("each word's start is found from the letters over the edges alone", pi.ring_lights.turn(solved, fill) == []
      and all(letter[at] == ch for e in solved["entries"] for at, ch in zip(pi.groups.cells(e), fill[f"{e['number']}-across"])))
wrong = {**fill, "2-across": fill["2-across"][::-1]}
check("a word read against its arrow does not fit", pi.ring_lights.turn(copy.deepcopy(body), wrong) != [])
check("a word's way needs the page's arrows", "anticlockwise" in str(pi.ring_lights.spell_faults({**body, "preamble": "Words go round."})))
lines = pi.loose_faults
astray = copy.deepcopy(body)
astray["offGrid"][0]["cells"][0]["y"] = 1
check("a numbered clue's squares are its face's", lines(body) == [] and "not one run" in str(lines(astray)))
middled = copy.deepcopy(body)
middled["unclued"][0]["solution"] = "ABCDEFGHIJKL"
for e in middled["entries"]:
    e["solution"] = "STONE"
middled["offGrid"][0]["solution"] = "ZNOTES"
check("its answer holds the middle letter", "squares hold" in str(lines(middled)) and "line 1 " in str(lines(middled)) and "clue line 2 " not in str(lines(middled)))
check("and the preamble says they are mixed", "does not say so" in str(lines({**body, "preamble": "Jumbled."})))
typo = {"shape": "tiles", "dodecahedron": {"ways": {**arrows, "3": "left"}}}
check("a way that is none is held", "way of the arrow" in tiled_pages.tiled_puzzle({"a": page, "b": page}, typo)[1])
check("the keys are in the schema", [w for w in puzzle_schema.validate(puzzle_schema.order({"id": "listener-9001", **body})) if "edgesMatch" in w or "anticlockwise" in w] == [])

# Words round the numbered squares of a crossed net: the clues of a heading are for its squares, in no order.
said = "Each word is entered clockwise at the four points of the compass round its numeral."
words = {k: {"clue": "A clue", "enum": None} for k in ("a", "b", "a-2")}
with_labels = {"clues": words, "labels": {"a": "GROUP 1-2 (a)", "a-2": "GROUP 4 (a)"}, "preamble": said}
in_preamble = {"clues": words, "labels": {}, "preamble": said + "\nGROUP 1-2\nGROUP 4"}
about = {"shape": "tiles", "net": "crossed", "size": [5, 5], "rounds": {"GROUP 1-2": [1, 2], "GROUP 4": [4]}}
body, why = tiled_pages.tiled_puzzle({"a": with_labels, "b": in_preamble}, about)
check("words round numbered squares are laid, whichever way a reader types the headings", why is None and body["preamble"] == said, why)
if body:
    check("each square's word has the four cells about it, and a square under no heading has no clue",
          [e["length"] for e in body["entries"]] == [4] * 4 and [e["clue"].get("missing") for e in body["entries"]] == [None, None, True, None])
    check("a heading's clues are among its own squares", [(o.get("heading"), o["label"], o["among"]) for o in body["offGrid"]] == [
        ("GROUP 1-2", "a", ["1-across", "2-across"]), (None, "b", ["1-across", "2-across"]), ("GROUP 4", "a", ["4-across"])])
odd = {**with_labels, "labels": {"a": "GROUP 4 (a)"}}
check("a clue typed under another heading is refused", "is typed under" in tiled_pages.tiled_puzzle({"a": odd, "b": odd}, about)[1])
check("a clue too few is refused", "3 clues for the 4 squares" in tiled_pages.tiled_puzzle(
    {"a": with_labels, "b": with_labels}, {**about, "rounds": {"GROUP 1-2": [1, 2], "GROUP 4": [3, 4]}})[1])

board, _, drawn = tiled_pages.triangle_board({"side": 5, "letters": 2, "clued": "own", "at": "middle"})
low, high = (tuple(f(q[k] for q in board["points"]) for k in (0, 1)) for f in (min, max))


def inside_board(shape):
    off = (0, 0) if drawn_art.is_plain(shape) else tuple((a + b) / 2 for a, b in zip(low, high, strict=True))
    return all(low[k] - 1 <= q[k] + off[k] <= high[k] + 1 for q in shape.get("points") or [shape["at"]] for k in (0, 1))


check("a triangle board's plain lines are in the net's units and the rest of its art is measured from the middle",
      all(inside_board(shape) for shape in drawn))

# A table of lettered boxes whose clues are sums at no box, and a board whose lights go one way with counts the preamble alters.
def ruled_board(cols, rows, **more):
    lines = [{"points": [[x, 0], [x, rows]]} for x in range(cols + 1)] + [{"points": [[0, y], [cols, y]]} for y in range(rows + 1)]
    return {"shape": "tiles", "curves": lines, "cells": [{"at": [x, y], "in": [x + .5, y + .5]} for y in range(rows) for x in range(cols)], "size": [cols, rows], **more}


def tiled(clues, preamble, grid, pid=None):
    page = {"clues": {k: {"clue": text, "enum": count} for k, (text, count) in clues.items()}, "preamble": preamble, "labels": {}}
    return tiled_pages.tiled_puzzle({"a": page, "b": page}, grid, pid)


sums, two = {"1": ("3A = 7C", None)}, "A, B, C, D are different two digit numbers."
body, why = tiled(sums, two, ruled_board(2, 2, boxes={"names": list("ABCD")}))
check("a table of lettered boxes files a light of one square for each and its sums as lines", not why and [e["label"] for e in body["entries"]] == list("ABCD")
      and body["offGrid"] == [{"label": "1", "noAnswer": True, "clue": {"text": "3A = 7C"}}] and body["oneSquareLights"])
check("a box too few is refused", "boxes are named" in (tiled(sums, two, ruled_board(2, 2, boxes={"names": list("ABC")}))[1] or ""))
check("a preamble that says no two digits is refused", "two digits" in (tiled(sums, "Numbers are entered.", ruled_board(2, 2, boxes={"names": list("ABCD")}))[1] or ""))
check("a clue that is no sum of the boxes is refused", "no sum" in (tiled({"1": ("A word", "4")}, two, ruled_board(2, 2, boxes={"names": list("ABCD")}))[1] or ""))

radial, cut = {f"{n}-down": ("A clue", "7") for n in (1, 2, 3)}, "The letters are deleted, leaving four letters in each case."
spokes = ruled_board(3, 4, numbers={"1": [0, 0], "2": [1, 0], "3": [2, 0]}, ways=["down"])
check("a count the preamble alters is measured by its source row", tiled(radial, cut, spokes, "listener-1204")[1] is None)
check("and is refused where the page has no such row", "its count is" in (tiled(radial, cut, spokes, "listener-1")[1] or ""))
check("or where the preamble does not say it", "its count is" in (tiled(radial, "Enter the answers.", spokes, "listener-1204")[1] or ""))
check("a count shorter than its light is refused under the row", "its count is" in (tiled({**radial, "2-down": ("A clue", "3")}, cut, spokes, "listener-1204")[1] or ""))
fours = {name: ("A clue", "4") for name in radial}
check("rounds of cells are lights that owe a clue where the row names no ways", "1-across" in (tiled(fours, cut, {k: v for k, v in spokes.items() if k != "ways"})[1] or "")
      and tiled(fours, cut, spokes)[1] is None)

# The boxes of a table are lights of one square each: they may lie apart or have a bar between them, and not meet.
met = ruled_board(2, 1, boxes={"names": ["A", "B"]})
apart = {**met, "curves": [{"points": [[x + a, b] for a, b in ((.1, .1), (.9, .1), (.9, .9), (.1, .9), (.1, .1))]} for x in (0, 1)]}
for what, grid, long in (("boxes that lie apart are lights of one square", apart, 0), ("boxes with a bar between them are too", {**met, "bars": [[0, 0, 1, 0]]}, 0),
                         ("boxes that share a side are one longer run", met, 2)):
    body, why = tiled(sums, two, grid)
    said = [] if why else pi.lone_faults(body)
    check(what, not why and len([f for f in said if "part of a longer run" in f]) == long and len(said) == long, (why, said))

# Numbers printed past the first cell of their lights, and words round the rings clued with no word of where each begins.
inner = ruled_board(3, 3, numbers={"1": [0, 1], "2": [1, 0], "3": [2, 2]}, ways=["down"], headings=["Radials"], circles={"Circle 1": ["w-1", "w-2"], "Circle 2": ["w-3"], "Circle 3": ["w-4"]},
                    lights={f"{n}-down": [[n - 1, y] for y in range(3)] for n in (1, 2, 3)})
wheel = {f"{n}-down": ("A clue", "3") for n in (1, 2, 3)} | {f"w-{n}": (f"Word {n}", "2") for n in range(1, 5)}
numbered = "The first letter of each is entered in the appropriate numbered space, but the rest must be jumbled before entry."
body, why = tiled(wheel, numbered, inner)
check("a ring's clues are lines under its heading, and the ring one open chain", not why and [line.get("heading") for line in body["offGrid"]] == ["Circle 1", None, "Circle 2", "Circle 3"]
      and [e["length"] for e in body["entries"] if e.get("chain") == "open"] == [3, 3, 3], why)
check("a number past its light's first cell is said", not why and body.get("numbersInside") and pi.inside_fault(body) is None, why)
check("but not where the preamble does not say so", not why and "numbered cell" in (pi.inside_fault({**body, "preamble": "Jumbled."}) or ""))
plain = tiled(wheel, numbered, {**inner, "numbers": {"1": [0, 0], "2": [1, 0], "3": [2, 0]}})
check("numbers in the first cells say nothing of it", plain[1] is None and "numbersInside" not in plain[0], plain[1])
check("a circle's clue that is not typed is refused", "`circles`" in (tiled({k: c for k, c in wheel.items() if k != "w-4"}, numbered, inner)[1] or ""))

# Cubes laid side by side and drawn as nets, each sharing its side faces with the next ones (Listeners 2419, 2524).
block = {"shape": "tiles", "size": [5, 5], "points": [[u + i, v + j] for u, v in ((1, 1), (1, 0), (0, 1)) for i, j in ((0, 0), (1, 0), (1, 1), (0, 1))],
         "cells": [{"at": at, "corners": [4 * k + i for i in range(4)], "repeat": [{"times": w, "by": [2, 0], "at": [2, 0]}, {"times": h, "by": [0, 2], "at": [0, 2]}]}
                   for k, (at, w, h) in enumerate((([1, 1], 2, 2), ([1, 0], 2, 3), ([0, 1], 3, 2)))],
         "cubes": {"across": [["a", "b"], ["g", "h"]], "down": [["c", "e"], ["d", "f"]]}, "headings": ["Edge words", "Top face words", "Cube words"]}
netted = "The diagram shows the 'nets' of the four cubes overlapping at the common faces with the 'bottom' faces omitted."
words = {k: (f"Clue {k}", None) for k in ("a", "c", "d", "g", "1", "3", "1-2", "2", "3-2", "4")}
body, why = tiled(words, netted, block)
check("a block of cubes files its edge words, its rows of tops and a line to each cube", not why and [e["label"] for e in body["entries"]] == ["a-b", "c-e", "d-f", "g-h", "1-2", "3-4"]
      and [line["label"] for line in body["offGrid"]] == list("1234") and groups.cells(body["entries"][0]) == [(1, 0), (3, 0)], why)
check("a light goes from cube to cube only where the preamble has their nets", not why and not tiles.faults(body)
      and any("share no side" in f for f in tiles.faults({**body, "preamble": "Cubes."})))
white, cube = set(tiles.corners(body["board"], 5, 5)), lambda **more: [{**body["offGrid"][0], **more}]
said = lambda item, held={}: line_squares.faults(body, item, white, held)
check("a cube's word is its top, the four faces about it and one unseen", not said(cube()) and not said(cube(solution="CASTLE")), (said(cube()), said(cube(solution="CASTLE"))))
check("a word of five letters is no cube's", any("a face unseen for 5 letters" in f for f in said(cube(solution="CASTE"))))
faces = dict(zip([(1, 1), (1, 0), (2, 1), (1, 2), (0, 1)], "TLSAC"))
check("the faces hold five of its six letters in any order", not said(cube(solution="CASTLE"), faces) and said(cube(solution="CASTLE"), {**faces, (1, 1): "S"}))
check("a face unseen is a cube's alone", any("are no cube" in f for f in said([{**body["offGrid"][0], "cells": body["offGrid"][0]["cells"][:3]}])))
check("a page that says nothing of nets is refused", "nets of cubes" in (tiled(words, "The cubes are stacked.", block)[1] or ""))
check("a cube with no clue is refused", "not the same" in (tiled({k: c for k, c in words.items() if k != "4"}, netted, block)[1] or ""))

# Three words to a clue round a triangle whose place the page does not say (Listener 1777).
triangular = ("Each clue contains definitions of three words which are to represent the base and two sides of an isosceles triangle. These are to be entered "
              "in the form of an isosceles triangle standing on its base or inverted. The base words are to be entered reading from left to right, the sides of the "
              "triangle must run from apex to base, and the clue number appears at the apex.")
def triangles_page(words=(), names=("1", "2"), **more):
    grid = ("SOG", "NOT")
    return {"preamble": triangular, "dimensions": {"cols": 3, "rows": 2}, "openGrid": {"way": "isosceles"}, "looseClues": True,
            "squareLabels": [["", names[0], ""], ["", names[1], ""]],
            "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []}, "solution": grid[y] if words else None} for y in (0, 1)],
            "offGrid": [{"label": n, "clue": {"text": "x"}, "answers": 3, **({"solution": words[int(n) - 1]} if words else {})} for n in "12"], **more}
iso = open_grid.isosceles_faults
if (unsolved := triangles_page()):
    for e in unsolved["entries"]:
        del e["solution"]
check("an unsolved page of triangles states no place for them", iso(unsolved) == [], iso(unsolved))
check("nor need the diagram print every number", iso({**unsolved, "squareLabels": [["", "1", ""], ["", "", ""]]}) == [])
solved = iso(triangles_page(("NOTONOT", "SOGOSOG")))
check("a base and two sides read from the apex, either way up, though two of them agree too little to prove a fill", all("too few to prove a fill" in f for f in solved), solved)
for what, page, held in (("words that go round no triangle", triangles_page(("NOTOTON", "SOGOSOG")), "does not read round a triangle from its number"),
                         ("a solution of a length no triangle has", triangles_page(("NOTON", "SOGOSOG")), "are no triangle"),
                         ("a page that does not say so", {**unsolved, "preamble": "Three words."}, "does not say that three words"),
                         ("a printed number with no clue", {**unsolved, "squareLabels": [["", "9", ""], ["", "", ""]]}, "printed numbers with no clue"),
                         ("a clue not said to have three answers", {**unsolved, "offGrid": [{"label": "1", "clue": {"text": "x"}}]}, "`answers` 3")):
    check(f"{what} is refused", any(held in f for f in iso(page)), iso(page))

def twice_page(*names):
    rows = ((1, 0, "S"), (3, 0, "S"), (0, 1, "OGOGO"))
    return {**triangles_page(), "dimensions": {"cols": 5, "rows": 2}, "squareLabels": [[""] * 5, [""] * 5],
            "entries": [{"number": i, "direction": "across", "position": {"x": x, "y": y}, "length": len(word), "clue": {"lines": []}, "solution": word}
                        for i, (x, y, word) in enumerate(rows, 1)],
            "offGrid": [{"label": n, "clue": {"text": "x"}, "answers": 3, "solution": "OGOSOSO"} for n in names]}
bare = "squares on no triangle"
check("words that read round two triangles are laid where they cover every square", not any(bare in f for f in iso(twice_page("1", "2"))), iso(twice_page("1", "2")))
check("and are refused where no choice of them covers", any(bare in f for f in iso(twice_page("1"))), iso(twice_page("1")))

# An icosahedron's surface laid flat, two spirals of words round it (Listener 2443).
solid = nets.Icosahedron()
check("each side of the folded triangles is two triangles'", len(solid.cells) == 180 and {len(two) for two in solid.sides.values()} == {2} and len(solid.sides) == 270)
dark = {(16, 4), (17, 4)}
spiral = solid.spiral((6, 0), (6, 0), True, dark)
check("a clockwise spiral goes round the top to the left, over the edges of the page, and down through a base",
      spiral[:7] == [(6, 0), (30, 0), (24, 0), (18, 0), (12, 0), (12, 1), (11, 1)] and len(set(spiral)) == 178 and not dark & set(spiral), spiral[:7])
flat = ("The puzzle is constructed on the surface of an icosahedron, flattened in the diagram. Answers to the X & Y clues follow continuous spiral paths, respectively "
        "clockwise and anti-clockwise, round the axes XX and YY, dropping from level to level through the appropriate bases of triangles. Numbers in the diagram refer, "
        "in the upper part of a triangle to the X clues and in the lower part of a triangle to the Y.")
folds = {"shape": "tiles", "headings": ["X", "Y"], "icosahedron": {"black": [[16, 4], [17, 4]], "X": {"1": [6, 0], "2": [11, 1]}, "Y": {"1": [8, 2], "2": [6, 2]}}}
spun = {"1": ("Clue X", "6"), "2": ("Clue Xx", "172"), "1-2": ("Clue Y", "9"), "2-2": ("Clue Yy", "169")}
body, why = tiled(spun, flat, folds)
check("each word runs on down its spiral from its number", not why and [(e["label"], groups.cells(e)[0], e["length"]) for e in body["entries"]]
      == [("1", (6, 0), 6), ("2", (11, 1), 172), ("1", (8, 2), 9), ("2", (6, 2), 169)], why)
check("the second list counts from 1 again", not why and [g.get("renumbered") for g in body["clueGroups"]] == [None, True])
check("a light goes on over a side of the solid only where the preamble says the page is one", not why and not tiles.faults(body)
      and any("share no side" in f for f in tiles.faults({**body, "preamble": "Triangles."})))
check("a number that is not where the counts put it is refused", "X 2 is printed at (11, 1)" in (tiled({**spun, "1": ("Clue X", "5"), "2": ("Clue Xx", "173")}, flat, folds)[1] or ""))
check("a spiral with triangles left over is refused", "count 177 letters" in (tiled({**spun, "2": ("Clue Xx", "171")}, flat, folds)[1] or ""))
check("a page that does not say which way the spirals go is refused", "which way each spiral goes" in (tiled(spun, flat.replace("clockwise", "round"), folds)[1] or ""))

sys.exit(1 if fails else 0)
