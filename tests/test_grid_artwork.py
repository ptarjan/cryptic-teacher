#!/usr/bin/env python3
# Does tools/grid_artwork.py tell what a page prints on its grid from what the puzzle holds?
#
#     python3 tests/test_grid_artwork.py
#
# Small grids are drawn here as a scan has them (turned a little, blurred, grainy, darker towards one side), each with one
# thing the puzzle does not hold, and one with nothing: a circle, a curve, a grey, a coloured and a dotted square, a heavy
# frame, a dashed line, an outline filed as black squares, a picture beside the frame. What is filed is not reported.
import _path  # puts tools/ on sys.path
import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import grid_artwork as ga
import puzzle_paths
from _check import got_want_colon as check, fails

SIZE, P, EDGE = 8, 44, 34
PAPER, INK = (236, 233, 226), (30, 30, 30)
BARS = ["..r.....", ".b....r.", "...b....", "........", "r....b..", "........", "..b.....", "........"]


def puzzle(number=1, off=(), **more):
    """A barred 8 x 8 whose squares are all in its across lights, but those of `off`."""
    entries = []
    for y in range(SIZE):
        run = [x for x in range(SIZE) if (x, y) not in off]
        entries.append({"number": y + 1, "direction": "across", "position": {"x": run[0], "y": y}, "length": len(run), "clue": {"text": "A clue"}})
    return {"id": f"listener-{number}", "number": str(number), "date": "1950-01-05", "dimensions": {"cols": SIZE, "rows": SIZE},
            "bars": BARS, "entries": entries, **more}


def at(v):
    return EDGE + v * P


def cell(x, y, inset=0):
    return at(x) + inset, at(y) + inset, at(x + 1) - inset, at(y + 1) - inset


def page(filed, under=None, over=None, paper=(), turn=0.6):
    """The page of `filed`. `under` and `over` draw before and after the grid; the squares of `paper` are not on it."""
    img = Image.new("RGB", (SIZE * P + 2 * EDGE,) * 2, PAPER)
    d = ImageDraw.Draw(img)
    if under:
        under(d)
    has = ga.filed(filed)
    for y in range(SIZE):
        for x in range(SIZE):
            if (x, y) in has["white"]:
                d.rectangle(cell(x, y), outline=INK, width=2)
            elif (x, y) not in paper:
                d.rectangle(cell(x, y), fill=INK)
    for x, y, side in ga.sides_filed(filed, "bars"):
        d.line((at(x + 1), at(y), at(x + 1), at(y + 1)) if side == "r" else (at(x), at(y + 1), at(x + 1), at(y + 1)), fill=INK, width=6)
    for (x, y), text in has["numbers"].items():
        d.text((at(x) + 5, at(y) + 4), text, fill=INK)
    if over:
        over(d)
    img = img.rotate(turn, resample=Image.BICUBIC, fillcolor=PAPER).filter(ImageFilter.GaussianBlur(0.6))
    grain = np.random.default_rng(3).normal(0, 6, (img.height, img.width, 1)) - np.linspace(0, 22, img.width)[None, :, None]
    return Image.fromarray(np.clip(np.asarray(img) + grain, 0, 255).astype(np.uint8))


def found(filed, **drawn):
    return {k: sorted(v) for k, v in ga.look(page(filed, **drawn), filed).items()}


def fill(colour, *squares):
    return lambda d: [d.rectangle(cell(*c), fill=colour) for c in squares]


def circle(d):
    d.ellipse(cell(3, 3, 5), outline=INK, width=2)


def dots(d):
    for x in range(at(4) + 5, at(5) - 3, 7):
        for y in range(at(2) + 5, at(3) - 3, 7):
            d.ellipse((x, y, x + 2.5, y + 2.5), fill=INK)


def frame(d):
    d.rectangle((at(2), at(3), at(6), at(6)), outline=INK, width=7)


def dashed(d):
    d.rectangle((at(5) - 2, at(0) + 4, at(5) + 2, at(8) - 4), fill=PAPER)
    for y in range(at(0), at(8), 12):
        d.line((at(5), y, at(5), y + 6), fill=INK, width=2)


def curve(d):
    d.arc((at(1), at(1), at(7), at(7)), 200, 340, fill=INK, width=2)


plain = puzzle()
check("a page with nothing more than is filed", found(plain), {})
check("a circle in a square", found(plain, over=circle), {"ink": [(3, 3)]})
check("...is not reported once filed", found(puzzle(marked=[{"x": 3, "y": 3, "circle": True}]), over=circle), {})
got = found(plain, over=curve)
check("a curve over the squares", (set(got), len(got.get("ink", [])) >= 4), ({"ink"}, True))
check("a grey square", found(plain, under=fill((198, 196, 190), (3, 3), (6, 1))), {"tint": [(3, 3), (6, 1)]})
check("a coloured square as light as paper", found(plain, under=fill((250, 238, 150), (3, 3))), {"tint": [(3, 3)]})
check("a square tinted with dots", found(plain, over=dots), {"tint": [(4, 2)]})
shaded = puzzle(marked=[{"x": 3, "y": 3, "shaded": True}])
check("a shaded square that is filed", found(shaded, under=fill((198, 196, 190), (3, 3))), {})
check("a square filed shaded that is plain", found(shaded), {"untinted": [(3, 3)]})
unsure = puzzle(marked=[{"x": 3, "y": 3, "shaded": "unsure"}])
check("one filed as unsure is neither", (found(unsure), found(unsure, under=fill((198, 196, 190), (3, 3)))), ({}, {}))

got = found(plain, over=frame)
check("a heavy frame round some squares", (set(got), len(got.get("thick", [])) >= 11), ({"thick"}, True))
got = found(plain, over=dashed)
check("a dashed line along a rule", (set(got), {k[::2] for k in got.get("broken", [])}, len(got.get("broken", [])) >= 6), ({"broken"}, {(4, "r")}, True))
dotted = puzzle(dotted=["....r..."] * SIZE)
check("...is not reported once filed", found(dotted, over=dashed), {})

CORNERS = [(0, 0), (1, 0), (0, 1), (7, 7), (6, 7), (7, 6)]
shape = puzzle(off=CORNERS)
check("black squares on the page", found(shape), {})
check("an outline filed as black squares", found(shape, paper=CORNERS), {"white": sorted(CORNERS)})
blank = ["".join("o" if (x, y) in CORNERS else "." for x in range(SIZE)) for y in range(SIZE)]
check("...and filed as blank", found(puzzle(off=CORNERS, blank=blank), paper=CORNERS), {})
check("a black square filed white", found(plain, over=fill(INK, (4, 4))), {"solid": [(4, 4)]})

line = [{"points": [[1, 1.5], [7, 6.5]]}]
check("a drawn line that is filed", found(puzzle(drawn=line), over=lambda d: d.line((at(1), at(1.5), at(7), at(6.5)), fill=INK, width=2)), {})
check("a picture beside the frame", found(plain, over=lambda d: d.ellipse((at(8) + 12, at(2), at(8) + 30, at(5)), fill=INK)), {"round": ["right"]})
check("a picture with no margin", {k: sorted(v) for k, v in ga.look(page(plain, turn=0).crop((EDGE, EDGE, at(8) + 1, at(8) + 1)), plain).items()}, {})


def why(picture, filed):
    try:
        return ga.look(picture, filed)
    except ga.Unjudged as e:
        return str(e)


def letters(d):
    for y in range(SIZE):
        for x in range(SIZE):
            d.text((at(x) + 15, at(y) + 14), "W", fill=INK, font_size=22)


check("a solution's grid", why(page(plain, over=letters), plain), "letters in nearly every square: a solution's grid")
check("a round grid", why(page(plain), puzzle(board={"shape": "round"})), "a round grid: look at it")
check("a picture of no grid", why(Image.effect_noise((300, 300), 60).convert("RGB"), plain), "no lattice of 8 x 8 on it")

# A folder: one line for each picture, the most to look at first, those not judged last.
with tempfile.TemporaryDirectory() as folder:
    puzzle_paths.PUZZLE_DIR = Path(folder) / "puzzles"
    pictures = Path(folder) / "cut"
    pictures.mkdir()
    drawings = {1: {}, 2: {"over": circle}, 3: {"over": frame}}
    for number, drawn in drawings.items():
        held = puzzle(number)
        path = puzzle_paths.file_for(held)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(held))
        page(held, **drawn).save(pictures / f"listener-{number}-grid.png")
    page(plain).save(pictures / "listener-99.png")
    (pictures / "notes.txt").write_text("no picture")
    out = io.StringIO()
    with redirect_stdout(out):
        status = ga.main([str(pictures)])
    lines = out.getvalue().splitlines()
    check("one line a picture, worst first", (status, [line.split()[1] for line in lines]), (0, ["listener-3", "listener-2", "listener-1", "listener-99"]))
    check("the line says what", lines[1].split(None, 3)[3:], ["ink in 1 squares"])
    check("nothing to add scores 0", lines[2].split()[0], "0")
    check("a picture of no filed puzzle", "its name holds no filed puzzle's id" in lines[3], True)

sys.exit(1 if fails else 0)
