#!/usr/bin/env python3
"""A solution grid wider than its heading's window is found whole off the
page's ink, and a grid with no letters in its white squares (a puzzle's own,
its numbers in the corners) is no solution's picture.
"""
import _path  # puts tools/ on sys.path

from PIL import Image, ImageDraw

import file_archive_org_puzzles as fa

GRID = ["." * 5, ".#.#.", "." * 5, ".#.#.", "." * 5]


def draw(img, x, y, pitch, filled):
    d = ImageDraw.Draw(img)
    for r, row in enumerate(GRID):
        for c, ch in enumerate(row):
            a, b = x + c * pitch, y + r * pitch
            d.rectangle((a, b, a + pitch, b + pitch), outline=0, width=4, fill=0 if ch == "#" else 255)
            if ch != "#":
                # a letter in the middle, or a clue number's mark in the corner
                lo, hi = (0.35, 0.65) if filled else (0.05, 0.14)
                d.rectangle((a + lo * pitch, b + lo * pitch, a + hi * pitch, b + hi * pitch), fill=0)


page = Image.new("L", (1600, 1600), 255)
draw(page, 500, 260, 72, True)
heading = (500, 200, 680, 230)  # half the grid's width
window = (420, 230, 640, 540)  # the cut measured off it stops inside the grid

found = fa.whole_grids(page, heading)
assert found, found
x0, y0, x1, y1 = found[0]
assert abs(x0 - 500) <= 6 and abs(y0 - 260) <= 6 and abs(x1 - 864) <= 6 and abs(y1 - 624) <= 6, found[0]
assert fa.runs_past(found[0], window)
assert not fa.runs_past(found[0], (420, 230, 900, 700))
# under the heading only, or over it for a paper that prints the solution there
assert not fa.whole_grids(page, heading, above=True)
assert fa.whole_grids(page, (500, 660, 680, 690), above=True) == found

# a cut through the grid clips it; one holding it, or clear of it, does not
assert fa.clips(window, found[0])
assert not fa.clips((420, 230, 900, 700), found[0]) and not fa.clips((0, 0, 200, 200), found[0])

# white squares whose middles are blank are a puzzle's own grid's; a solution's each hold a letter
assert fa.unlettered([1.0, 1.0, 0.8, 0.8])
assert not fa.unlettered([1.0, 0.95, 0.8, 0.8])
assert not fa.unlettered([])
big = Image.new("L", (600, 600), 255)
full = ["." * 7] * 7


def squares(filled):
    img = big.copy()
    d = ImageDraw.Draw(img)
    for r in range(7):
        for c in range(7):
            a, b = 20 + c * 80, 20 + r * 80
            d.rectangle((a, b, a + 80, b + 80), outline=0, width=6)
            lo, hi = (30, 50) if filled else (10, 18)
            d.rectangle((a + lo, b + lo, a + hi, b + hi), fill=0)
    return img


assert fa.lettered(squares(True))
assert not fa.lettered(squares(False))

assert fa.whole_cut_stale({"stats": {"refused": fa.BLOCKS_REFUSED}})
assert not fa.whole_cut_stale({"stats": {"refused": fa.BLOCKS_REFUSED}, "wholeCut": True})
assert not fa.whole_cut_stale({"stats": {}})
