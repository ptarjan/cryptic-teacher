#!/usr/bin/env python3
# Does tools/listener_grid.py read the bars of a grid scanned askew, and no bar
# where a circle drawn in a cell runs along its side?
#
#     python3 tests/test_listener_grid_askew.py
import _path  # puts tools/ on sys.path
import sys

import numpy as np
from PIL import Image, ImageDraw
import listener_grid as lg
from _check import want_got_expected_str as check, fails

N, P, X0, Y0 = 13, 60, 200, 200


def page(bars, circles=(), turn=0.0):
    """A drawn N x N grid: `bars` {(row, column, "r" or "b")}, a circle in each of `circles`, turned `turn` degrees."""
    img = Image.new("L", (1200, 1600), 235)
    d = ImageDraw.Draw(img)
    for y in range(1100, 1500, 40):                    # prose, so the page has its ink levels
        for x in range(100, 1100, 70):
            d.text((x, y), "word", fill=30)
    for i in range(N + 1):
        d.line((X0, Y0 + i * P, X0 + N * P, Y0 + i * P), fill=25, width=3)
        d.line((X0 + i * P, Y0, X0 + i * P, Y0 + N * P), fill=25, width=3)
    d.rectangle((X0 - 3, Y0 - 3, X0 + N * P + 3, Y0 + N * P + 3), outline=25, width=6)
    for r, c, side in bars:
        x, y = X0 + c * P, Y0 + r * P
        d.rectangle((x + P - 4, y, x + P + 4, y + P) if side == "r" else (x, y + P - 4, x + P, y + P + 4), fill=25)
    for r, c in circles:
        x, y = X0 + c * P, Y0 + r * P
        d.ellipse((x + 4, y + 4, x + P - 4, y + P - 4), outline=25, width=3)
    return np.asarray(img.rotate(turn, center=(X0 + N * P / 2, Y0 + N * P / 2), fillcolor=235), dtype=np.uint8)


def read(gray):
    """{(row, column, side)} read as bars on the page's one grid."""
    rows = [g for g in lg.find_grids(gray) if g["rows"]][0]["rows"]
    return {(r, c, side) for r, row in enumerate(rows) for c, ch in enumerate(row) for side in "rb" if ch in (side, "+")}


# Bars at the grid's far ends, where a turned scan carries them furthest from the whole rule's middle.
BARS = {(0, 3, "r"), (0, 9, "r"), (12, 3, "r"), (12, 7, "r"), (3, 0, "b"), (9, 0, "b"), (3, 12, "b"), (9, 12, "b"),
        (6, 6, "r")}
check("bars of a straight grid", sorted(BARS), sorted(read(page(BARS))))
for turn in (0.8, -0.8):
    check(f"bars of a grid turned {turn} degrees", sorted(BARS), sorted(read(page(BARS, turn=turn))))

# Circles along the sides, one of them beside a true bar.
CIRCLES = {(0, 0), (0, 2), (0, 4), (4, 0), (4, 12), (6, 5), (6, 6), (12, 0), (12, 6), (12, 12)}
check("no bar where a circle runs along a side", sorted(BARS), sorted(read(page(BARS, CIRCLES))))

sys.exit(1 if fails else 0)
