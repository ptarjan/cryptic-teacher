#!/usr/bin/env python3
# Does tools/barred_page.py see a 12x12 barred grid on a preview-sized page, its cell rules solid or dotted, and
# refuse a page with a blocked 15x15 grid, or with text alone?
#
#     python3 tests/test_barred_page.py
#
# Drawn pages: no Gale, no network, nothing written.
import _path  # puts tools/ on sys.path
import sys

import barred_page
from _check import want_got_expected as check, fails
from PIL import Image, ImageDraw


def page(cells, side, dotted=False, blocked=False, grid=True):
    img = Image.new("L", (840, 1000), 255)
    d = ImageDraw.Draw(img)
    for column in (60, 440, 640):  # columns of type under and beside the grid
        for y in range(80 if column > 400 else 480, 960, 9):
            d.line((column, y, column + 170, y), fill=90, width=3)
    if not grid:
        return img
    left, top, pitch = 60, 90, side / cells
    for k in range(cells + 1):
        at = round(k * pitch)
        for o in range(0, side, 4 if dotted and 0 < k < cells else 1):
            d.point((left + o, top + at), fill=0)
            d.point((left + at, top + o), fill=0)
    for r in range(cells):
        for c in range(cells):
            x, y = left + round(c * pitch), top + round(r * pitch)
            if blocked and r % 2 and c % 3:
                d.rectangle((x, y, x + pitch, y + pitch), fill=0)
            if not blocked and (r * 5 + c * 3) % 7 == 0:
                d.line((x, y, x + pitch, y), fill=0, width=3)
    return img


check("a barred grid", True, barred_page.has_barred(page(12, 290)))
check("a barred grid whose cell rules are dotted", True, barred_page.has_barred(page(12, 290, dotted=True)))
check("a blocked grid", False, barred_page.has_barred(page(15, 290, blocked=True)))
check("no grid", False, barred_page.has_barred(page(12, 290, grid=False)))
# The Sunday Times of 1959-10-04, page 28, and 1972-10-01, page 50: the ordinary blocked crossword, which the lattice test
# refused and the comb then passed. Their scans are the paper's, so the case is drawn: a lattice the comb takes, too solid to
# be barred.
speckled = page(12, 290)
for r in (1, 4, 7, 10):
    for c in (1, 4, 7, 10):
        x, y = 60 + round(c * 290 / 12), 90 + round(r * 290 / 12)
        ImageDraw.Draw(speckled).rectangle((x, y, x + 24, y + 24), fill=0)
score, solid = barred_page.comb(speckled)
check("the comb alone takes a lattice with a few solid squares", True,
      score >= barred_page.COMB_LEAST and solid < barred_page.BLOCKS_MOST)
check("a lattice read as blocked stays refused", False, barred_page.has_barred(speckled))
# The Independent on Sunday's Beelzebub: cells smaller than the Mephisto's beside its clues (2010), larger on the tall
# pages of 2014-16, so previews read with the Mephisto's sizes showed no grid.
for side, years in ((200, "2010"), (390, "2014-16")):
    drawn = page(12, side, dotted=True)
    check(f"the Beelzebub's cell size of {years}, unseen at the Mephisto's", (False, True),
          (barred_page.has_barred(drawn), barred_page.has_beelzebub(drawn)))
sudoku = page(12, 290, grid=False)
for left in (60, 270):
    for k in range(10):
        at = k * 20
        ImageDraw.Draw(sudoku).line((left, 90 + at, left + 180, 90 + at), fill=0, width=1 if k % 3 else 3)
        ImageDraw.Draw(sudoku).line((left + at, 90, left + at, 270), fill=0, width=1 if k % 3 else 3)
check("two sudoku are not the Beelzebub", False, barred_page.has_beelzebub(sudoku))
sys.exit(1 if fails else 0)
