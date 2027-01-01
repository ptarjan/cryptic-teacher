#!/usr/bin/env python3
# tools/drawn_art.py: what is wrong with a page's artwork (`drawn`), how two readings of it agree, and that the app
# (web/app/art.js) puts it where the checks do; and
# the drawing laid beside the page (tools/draw_art.py).
import contextlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from _art import examples, puzzle, white
from _check import plain as check, fails

import draw_art
import drawn_art
import puzzle_integrity
import puzzle_schema
import typed_forms

ROOT = Path(__file__).resolve().parent.parent
MADE = examples()
for name, p in MADE.items():
    check(f"{name}: passes", drawn_art.faults(p, white(p)) == []
          and not [why for why in puzzle_schema.validate(puzzle_schema.order(p)) if "drawn" in why])

# ---- the app and the checks work out the same places
OUT = """
import { readFileSync } from "fs";
globalThis.window = globalThis;
const { artOf } = await import(process.argv[1] + "/web/app/art.js"), { boardOf } = await import(process.argv[1] + "/web/app/board.js");
const out = {};
for (const [name, p, white] of JSON.parse(readFileSync(0, "utf8"))) {
  const on = new Set(white.map(String));
  out[name] = artOf(p, { white: (x, y) => on.has(x + "," + y), board: boardOf(p) }).out;
}
console.log(JSON.stringify(out));
"""
ROUND = {**MADE["spider"], "drawn": [{"points": [[0, -1], [6, 1]]}]}
asked = {**MADE, "a plain line on a round board": ROUND,
         "a numeral past the edge": puzzle({"grid": ["...."] * 4, "drawn": [{"words": "III", "at": [4, 2], "size": 1.1}]}),
         "an arc of each kind": puzzle({"grid": ["...."] * 4, "drawn": [
             {"path": "M0 0 A5 3 20 1 0 -1 -2 A1 1 0 0 1 5 5 Q8 0 5 -1 C9 -2 3 -4 4 0 Z", "mirror": {"y": 2}},
             {"shapes": [{"ellipse": [1, 0, 2, 1, 30]}], "at": [4, 4], "turn": 70, "size": 1.5, "repeat": {"times": 3, "turn": 40, "about": [1, 1]}}]})}
# Listener 4176: words over a layer of squares, in the gap below another or beyond the first row.
GAP = ["....", "....", "####", "...."]
def heading(words, y, size, **more):
    return puzzle({"grid": GAP, "drawn": [{"words": words, "at": [2, y], "size": size, **more}]})
HEADINGS = {"over the grid": heading("Layer", -0.4, 0.6), "under the grid": heading("Up", 4.3, 0.7), "in a gap": heading("Layer", 2.6, 0.6),
            "too large for the gap": heading("Layer", 2.5, 1.2), "capitals that fit": heading("TOP", 2.5, 0.6), "on the squares": heading("Layer", 0.6, 0.6),
            "turned": heading("Layer", -0.2, 0.6, turn=90)}
asked |= {f"a heading {k}": p for k, p in HEADINGS.items()}
BOARDS = {"straight rings": ({"shape": "round", "rings": [24, 24, 12], "sides": 12}, 24, 3), "a small centre": ({"shape": "round", "rings": [24, 24, 12], "centre": {"deep": 0.4}}, 24, 3),
          "a number ring": ({"shape": "round", "rings": [24, 24], "numberRing": True}, 24, 2), "an arrow": ({"shape": "round", "arrow": True}, 24, 2),
          "a diamond": ({"shape": "diamond"}, 5, 4), "hexagons": ({"shape": "hex"}, 5, 4), "hexagons in columns": ({"shape": "hex", "columns": True}, 5, 4),
          "triangles": ({"shape": "triangle"}, 5, 4), "octagons": ({"shape": "octagon"}, 5, 4), "a web": ({"shape": "tiles", "net": "web", "sides": 6}, 18, 3),
          "a leaning grid": ({"shape": "tiles", "net": "skew", "lean": [0.09, 0.08]}, 5, 4), "bricks": ({"shape": "tiles", "net": "bricks", "offsets": [0.5, 0, 0.5, 0]}, 5, 4),
          "cells between curves": ({"shape": "tiles", "curves": [{"circle": [4, 1, 2]}, {"circle": [6, 1, 2]}], "cells": [{"at": [0, 0], "in": [3, 1]}, {"at": [1, 0], "in": [5, 1]}]}, 2, 1),
          "cells between points": ({"shape": "tiles", "points": [[2, 3], [5, 3], [8, 3], [2, 5], [5, 5], [8, 5]],
                                    "cells": [{"at": [0, 0], "corners": [0, 1, 4, 3]}, {"at": [1, 0], "corners": [1, 2, 5, 4]}]}, 2, 1)}
for name, (board, cols, rows) in BOARDS.items():
    for what, drawn in (("art", [{"circle": [0, -6, 2], "width": "thin"}]), ("a plain line", [{"points": [[1, -2], [5, 1.5]]}])):
        asked[f"{what} on {name}"] = {**MADE["spider"], "board": board, "dimensions": {"cols": cols, "rows": rows}, "drawn": drawn}
said = json.loads(subprocess.run(["node", "--input-type=module", "-e", OUT, str(ROOT)], text=True, capture_output=True, check=True,
                                 input=json.dumps([[n, p, sorted(white(p))] for n, p in asked.items()])).stdout)
for name, p in asked.items():
    ours, room = drawn_art.runs_out(p, white(p)), 0 if all(map(drawn_art.is_plain, p["drawn"])) else 0.05
    check(f"{name}: the app leaves the room the checks measure", all(
        abs(said[name][side] - (ours[side] + room if side in ours else 0)) < 0.01 for side in ("top", "right", "bottom", "left")))
def ink(p):
    """(top, foot, size) of a page's one heading as it is drawn, from its tall letters to its tails."""
    s = drawn_art.settled(p["drawn"][0], p, white(p))
    line, font = s["at"][1] + s["size"] / 2, s["size"] / drawn_art.CAPITAL
    return line - 0.74 * font, line + 0.24 * font, s["size"]
check("a heading over the grid keeps its size and clears the first row", ink(HEADINGS["over the grid"])[1] < 0 and abs(ink(HEADINGS["over the grid"])[2] - 0.6) < 1e-9)
check("one under the grid clears the last row", ink(HEADINGS["under the grid"])[0] > 4)
for what in ("in a gap", "too large for the gap"):
    check(f"a heading {what} stands within it", 2 < ink(HEADINGS[what])[0] and ink(HEADINGS[what])[1] < 3)
check("as it is written it would run into the squares below", 2.6 + 0.3 + 0.24 * 0.6 / drawn_art.CAPITAL > 3)
check("and only one too large is made smaller", ink(HEADINGS["in a gap"])[2] > 0.599 and ink(HEADINGS["too large for the gap"])[2] < 0.7)
for what in ("capitals that fit", "on the squares", "turned"):
    p = HEADINGS[what]
    check(f"words {what} stay as written", drawn_art.settled(p["drawn"][0], p, white(p)) is p["drawn"][0])
check("words written too large for their gap are refused still", "over the letter" in " ".join(
    drawn_art.faults(heading("Layer", 2.5, 2.4), white(HEADINGS["in a gap"]))))
signs = (ROOT / "web/app/signs.js").read_text(encoding="utf-8")
names = puzzle_schema.SCHEMA["$defs"]["drawnShape"]["properties"]["sign"]["enum"]
check("the schema's twelve signs are the ones the app draws", len(names) == 12 and all(f"    {n}: [" in signs or f'    "{n}": [' in signs for n in names))

# ---- a path is a few letters and plain numbers, and nothing else
for good in ("M0 0L1 1", "M0,0 1,1 2 .5", "M-1 -.5 C1 1 2 2 3 3 Z M4 4 L5 5"):
    check(f"a path: {good}", drawn_art.parse_path(good))
for bad in ("L0 0 1 1", "M0 0", "M0 0 l1 1", "M0 0 L1", "M0 0 L1 1e3", "M0 0 L1 1 url(x)", "M0 0 A0 1 0 0 0 1 1", "M0 0 A1 1 0 2 0 1 1",
            'M0 0 L1 1"/><script>', "M0 0 Z 3 3", "M0 0 L\u0661 1", ""):
    check(f"no path: {bad!r}", drawn_art.parse_path(bad) is None)

# ---- every way a shape can be wrong. A 6x4 grid with no squares in its top right corner.
GRID = ["....##", "....##", "......", "......"]


def wrong(*drawn, grid=GRID, **more):
    p = {**puzzle({"grid": grid, "drawn": list(drawn)}), **more}
    return " / ".join(drawn_art.faults(p, white(p)))


BOX = {"points": [[-1, -1], [7, -1], [7, 5], [-1, 5]], "closed": True}
SMALL = [[1, 1], [2, 1], [2, 2]]
for what, shape, why in (
        ("two shapes in one", {"points": SMALL, "circle": [1, 1, 1]}, "is one of"),
        ("no shape", {"fill": "black"}, "none"),
        ("a key of another kind", {"circle": [1, 1, 1], "closed": True}, "has no closed"),
        ("a path that is none", {"path": "M0 0 H3"}, "its path is not"),
        ("a dashed dot", {"points": [[1, 1]], "dashed": True}, "a drawn dot"),
        ("a circle of no size", {"circle": [1, 1, 0]}, "no size"),
        ("an ellipse of no height", {"ellipse": [1, 1, 1, 0]}, "no size"),
        ("words with no place", {"words": "A", "size": 1}, "need the place"),
        ("a sign with no height", {"sign": "Goat", "at": [1, -2]}, "need the place"),
        ("a group of no size", {"shapes": [{"circle": [0, 0, 1]}], "size": 0}, "drawn at no size"),
        ("hatched words", {"words": "A", "at": [1, -1], "size": 1, "fill": "hatch"}, "black or paper"),
        ("an angle and no hatch", {**BOX, "fill": "grey", "angle": 30}, "a hatch's"),
        ("a width in words", {"points": SMALL, "width": "fat"}, "`width`"),
        ("neither line nor fill", {**BOX, "line": False}, "no line"),
        ("a repeat both ways", {"points": SMALL, "repeat": {"times": 2, "step": [1, 0], "turn": 3}}, "a `repeat`"),
        ("a turn about nothing", {"points": SMALL, "repeat": {"times": 2, "turn": 3}}, "a `repeat`"),
        ("a layer inside a group", {"shapes": [{**BOX, "layer": "behind"}]}, "of the whole"),
        ("words in a mirror", {"shapes": [{"words": "A", "at": [0, -1], "size": 1}], "mirror": {"x": 3}}, "in a mirror"),
        ("a group four deep", {"shapes": [{"shapes": [{"shapes": [{"shapes": [BOX]}]}]}]}, "within shapes"),
        ("art without end", {"shapes": [{"circle": [0, -1, 1], "repeat": {"times": 200, "step": [0, 0]}}], "repeat": {"times": 200, "step": [0, 0]}}, "past all measure"),
        ("a shape far off", {"circle": [3, -10, 1]}, "more than 10 squares"),
        ("a fill over a letter", {**BOX, "fill": "grey"}, "over the letter"),
        ("a small fill in a square", {"circle": [1.5, 1.5, 0.1], "fill": "black"}, "over the letter of square (1, 1)"),
        ("words over a letter", {"words": "A", "at": [1.5, 1.5], "size": 0.5}, "over the letter"),
        ("a sign over a letter", {"sign": "Goat", "at": [1.5, 1.5], "size": 1}, "over the letter"),
        ("a heavy line over the squares", {"points": [[0, 1], [4, 1.5]], "width": 0.3}, "heavier than a bar"),
        ("a shape hidden whole", {"circle": [2, 2, 0.5], "fill": "black", "layer": "behind"}, "hide all of it"),
        ("an edge in front and no fill", {**BOX, "layer": "both"}, "`both` is a filled shape"),
        ("an edge in front through a letter", {"circle": [1, 1.5, 0.5], "fill": "black", "layer": "both"}, "through the letter")):
    check(f"{what} is refused", why in wrong(shape))
    if why not in wrong(shape):
        print("   ", wrong(shape))
#: Listener 1508: a numeral printed across the blank corner four squares meet at is as wide as its letters, of which I is narrow.
ROOM = ["......", ".oo...", ".oo...", "......"]
for what, numeral, size, why in (("III within four blank squares passes", "III", 1.1, ""), ("IV within them passes", "IV", 1.1, ""),
                                 ("III running over the squares beside them is refused", "III", 1.6, "over the letter"),
                                 ("VIII, of wider letters, is refused", "VIII", 1.1, "over the letter")):
    said_of = drawn_art.faults({**puzzle({"grid": [r.replace("o", "#") for r in ROOM], "drawn": [{"words": numeral, "at": [2, 2], "size": size}]}), "blank": ROOM},
                               {(x, y) for y, r in enumerate(ROOM) for x, c in enumerate(r) if c == "."})
    check(what, said_of == [] if not why else why in " ".join(said_of))
check("art over the names along an edge is refused", "labels along the top" in wrong(
    {"circle": [3, -0.6, 0.4]}, edgeLabels={"top": {"labels": list("ABCDEF")}}))
check("a fill over a round board's squares is refused, and one in its middle is not",
      ["over the letter" in " ".join(drawn_art.faults({**MADE["spider"], "drawn": [{"circle": [0, y, 0.3], "fill": "black"}]}, set())) for y in (0, -2.5)] == [False, True])
for what, shape in (("a fill where there is no square", {**BOX, "points": [[4, 0], [6, 0], [6, 2], [4, 2]], "fill": "black"}),
                    ("a fill behind the squares", {**BOX, "fill": "black", "layer": "behind"}),
                    ("a heavy line outside", {"points": [[-1, -1], [7, -1]], "width": 0.5}),
                    ("a bar over the squares", {"points": [[0, 1.5], [4, 1.5]], "width": "bar"})):
    check(f"{what} passes", wrong(shape) == "")
check("a tint may lie over letters, alone or in a group", wrong({"circle": [1.5, 1.5, 1.5], "fill": "tint"}) == ""
      and wrong({"shapes": [{"circle": [1.5, 1.5, 1.5], "fill": "tint"}], "at": [0, 0]}) == "")
flags = []
puzzle_integrity.check_extra_cells({**puzzle({"grid": GRID, "drawn": [{**BOX, "fill": "grey"}]})}, flags)
check("the puzzle checks ask", any("over the letter" in why for _, _, why in flags))

# ---- squares hanging below the rectangle, two of them half a square out of line (Listener 3300)
HUNG = [{"points": [[x, y], [x + 1, y], [x + 1, y + 1], [x, y + 1]], "closed": True} for x, y in ((1, 4), (2, 4), (3, 4), (1.5, 5), (2.5, 5))]
check("squares hanging below the grid pass", wrong(*HUNG, grid=["......"] * 4) == "")
check("two readings of them that agree settle them, and one short of a square does not",
      [drawn_art.agreed([HUNG, other])[0] for other in (HUNG, HUNG[:4])] == [HUNG, None])

# ---- two readings
STRAIGHT, CURVED, OTHER = [{"points": [[0, 0], [4, 4.5]]}], [{"circle": [1, 1, 0.4]}], [{"circle": [1, 1.1, 0.4]}]
for what, readings, value in (
        ("lattice lines typed alike", [STRAIGHT, STRAIGHT], STRAIGHT), ("lattice lines and a \"same\"", [STRAIGHT, "same"], None),
        ("a curve found right", [CURVED, "same"], CURVED), ("a curve put right, and not looked at", [CURVED, OTHER], None),
        ("a curve put right and found right", [CURVED, OTHER, "same"], OTHER), ("a \"same\" before the last shapes", [CURVED, "same", OTHER], None),
        ("one reading", [CURVED], None), ("a \"same\" of nothing", ["same", "same"], None)):
    got, why = drawn_art.agreed(readings)
    check(f"{what}: {'settled' if value else 'held'}", got == value and bool(why) != bool(value))

# ---- typed beside a page
found, why = typed_forms.read_figures('# art\n{"circle": [1, 1, 0.4]}\n# diagram [to fill] D\n13d:. #\nbars: b.\n')
check("art, and a number with its way, are read", not why and found[0]["said"] == CURVED and found[1]["numbers"] == [["13d", ""]])
check("a shape that is no JSON is refused", "JSON" in typed_forms.read_figures("# art\n{circle}\n")[1])
check("two sets of art are refused", "second" in typed_forms.read_figures("# art\nsame\n# art\nsame\n")[1])
with tempfile.TemporaryDirectory() as tmp:
    readers = {}
    for who, text in (("a", "same"), ("b", json.dumps(CURVED[0]))):
        readers[who] = Path(tmp, who)
        readers[who].mkdir()
        (readers[who] / "p.figures").write_text(f"# art\n{text}\n")
    _, forms, why = typed_forms.taken(readers, "p", Path(tmp, "out"))
    check("a reader's shapes and another's \"same\" are the page's art", not why and forms["drawn"] == CURVED)

# ---- the drawing laid beside the page
svg = draw_art.drawing(MADE["glass"])
check("a drawing has its squares, its rules and its art", svg.startswith("<svg") and svg.count('class="rule"') > 20 and "<pattern" in svg and "NaN" not in svg)
tinted = draw_art.drawing({**puzzle({"grid": ["....", ".#..", "....", "...."], "drawn": [{"circle": [1.5, 1.5, 1.5], "fill": "tint"}]}), "blank": ["....", ".s..", "....", "...."]})
check("a tint is drawn see-through and kept off the blank cells", 'class="f-tint"' in tinted and "clip-path=\"url(#art-white)" in tinted and 'H199V199H-99ZM1 1h1v1h-1Z"' in tinted)
check("a board is drawn too", "board-lines" in draw_art.drawing(MADE["spider"]))
with contextlib.redirect_stdout(io.StringIO()):
    try:
        draw_art.main(["listener-1", str(ROOT / "art.svg")])
        check("no drawing goes in the repository", False)
    except SystemExit as e:
        check("no drawing goes in the repository", "outside it" in str(e))

sys.exit(1 if fails else 0)
