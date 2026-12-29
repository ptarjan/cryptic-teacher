#!/usr/bin/env python3
# Does tools/listener_grid.py read a drawn grid's size, blocks and bars back,
# and number it as reconstruct_grid.light_cells does?
#
#     python3 tests/test_listener_grid.py
#
# A page is drawn: prose lines, a column rule and a boxed advertisement (no
# grid), and a 7 x 9 grid (not square, not symmetric) with thin rules, thick
# bars, a block and a number in each cell's corner, turned a fraction of a
# degree. The reader must find exactly one grid and give back the rows drawn.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools")

import sys
import numpy as np
from PIL import Image, ImageDraw
import listener_grid as lg
from _check import want_got_expected_str as check, fails

ROWS = ("..r..b..#",
        "b...+....",
        "...r..r..",
        "#b.......",
        "..b..r.b.",
        "....r....",
        ".r.......")
P, X0, Y0 = 90, 300, 900
img = Image.new("L", (1800, 2400), 235)
d = ImageDraw.Draw(img)
for y in range(150, 750, 40):                      # prose
    for x in range(100, 1600, 70):
        d.text((x, y), "word", fill=30)
d.line((900, 1700, 900, 2300), fill=20, width=3)    # a column rule
d.rectangle((1000, 1800, 1700, 2250), outline=20, width=4)  # an advert's box
nr, nc = len(ROWS), len(ROWS[0])
for i in range(nr + 1):
    d.line((X0, Y0 + i * P, X0 + nc * P, Y0 + i * P), fill=25, width=3)
for j in range(nc + 1):
    d.line((X0 + j * P, Y0, X0 + j * P, Y0 + nr * P), fill=25, width=3)
d.rectangle((X0 - 3, Y0 - 3, X0 + nc * P + 3, Y0 + nr * P + 3), outline=25, width=6)
for r, row in enumerate(ROWS):
    for c, ch in enumerate(row):
        x, y = X0 + c * P, Y0 + r * P
        if ch == "#":
            d.rectangle((x, y, x + P, y + P), fill=20)
        if ch in "r+":
            d.rectangle((x + P - 5, y, x + P + 5, y + P), fill=25)
        if ch in "b+":
            d.rectangle((x, y + P - 5, x + P, y + P + 5), fill=25)
for (n, _), cells in sorted(lg.rg.light_cells(ROWS).items()):
    y, x = cells[0]
    d.text((X0 + x * P + 6, Y0 + y * P + 5), str(n), fill=20)
img = img.rotate(0.3, fillcolor=235)

grids = [g for g in lg.find_grids(np.asarray(img, dtype=np.uint8)) if g["rows"]]

check("one grid on the page", 1, len(grids))
if grids:
    check("rows, blocks and bars read back", list(ROWS), grids[0]["rows"])
    check("an empty grid is not a report's filled one", True, grids[0]["filled"] < 0.5)
    check("numbers are light_cells'", lg.numbers(list(ROWS)), lg.numbers(grids[0]["rows"]))
    check("a grid of numbers alone has no figured reading", None, grids[0].get("figured"))

# A faint bar (a third wider than a rule, under BAR_RATIO) reads as a rule;
# one whose far cell starts no other light shows in the numbering, so
# the printed numbers put it back.
FAINT = (5, 4, "r")
img = Image.new("L", (1800, 2400), 235)
d = ImageDraw.Draw(img)
d.rectangle((X0 - 3, 297, X0 + nc * P + 3, 303 + nr * P), outline=25, width=6)
for y in range(1200, 1800, 40):                    # prose, so the page has its ink levels
    for x in range(100, 1600, 70):
        d.text((x, y), "word", fill=30)
for i in range(nr + 1):
    d.line((X0, 300 + i * P, X0 + nc * P, 300 + i * P), fill=25, width=3)
for j in range(nc + 1):
    d.line((X0 + j * P, 300, X0 + j * P, 300 + nr * P), fill=25, width=3)
for r, row in enumerate(ROWS):
    for c, ch in enumerate(row):
        x, y = X0 + c * P, 300 + r * P
        if ch == "#":
            d.rectangle((x, y, x + P, y + P), fill=20)
        faint = (r, c, "r") == FAINT
        if ch in "r+":
            d.rectangle((x + P - (2 if faint else 5), y, x + P + (1 if faint else 5), y + P), fill=25)
        if ch in "b+":
            d.rectangle((x, y + P - 5, x + P, y + P + 5), fill=25)
found = lg.find_grids(np.asarray(img, dtype=np.uint8))
grids = [g for g in found if g["rows"]]
check("one grid on the faint page", 1, len(grids))
if grids:
    g = grids[0]
    check("the faint bar reads as a rule", ".", g["rows"][5][4])
    printed = lg.starts(list(ROWS))
    f = lg.fit(g, {"ch": printed, "en5": printed})
    check("the printed numbers put the faint bar back", list(ROWS), f["rows"])
    check("its numbering is exact", (True, []), (f["exact"], f["disagree"]))
    last = max(printed)
    wrong = {**printed, last: printed[last] + 1}
    f = lg.fit(g, {"ch": wrong, "en5": wrong})
    check("a number both readers misread makes it not exact", (False, [last]), (f["exact"], f["disagree"]))
    noisy = {**printed, (6, 8): 1, (5, 8): 99}
    f = lg.fit(g, {"ch": noisy, "en5": noisy})
    check("a stray 1 late in the grid and a number above its lights are dropped", (True, []), (f["exact"], f["disagree"]))
# A bar that ends one light and starts another: no one side helps alone.
truth = [".rb..", ".....", ".....", ".....", "....."]
two = {"rows": ["....."] * 5, "thin": 1.0,
       "sides": {**{(r, c, d): 1.0 for r in range(5) for c in range(5) for d in "rb"
                    if (d == "r" and c < 4) or (d == "b" and r < 4)},
                 (0, 1, "r"): 1.3, (0, 2, "b"): 1.3}}
want = lg.starts(truth)
f = lg.fit(two, {"ch": want, "en5": want})
check("two unsure sides set together when no single flip helps", (truth, True), (f["rows"], f["exact"]))
got = {(0, 0): 23, (0, 3): 24, (0, 5): 75, (1, 0): 26, (1, 2): 27, (2, 0): 2, (2, 4): 28}
check("in_order keeps the run rising in reading order",
      {(0, 0): 23, (0, 3): 24, (1, 0): 26, (1, 2): 27, (2, 4): 28}, lg.in_order(got, 60))
check("in_order drops numbers above the most lights", {(0, 0): 23}, lg.in_order({(0, 0): 23, (0, 1): 61}, 60))
check("in_order keeps neither cell of a number read twice where both fit (No 17's 40 read 41)",
      {(10, 3): 37, (12, 0): 42}, lg.in_order({(10, 3): 37, (11, 0): 41, (11, 6): 41, (12, 0): 42}, 100))
check("but keeps the one that fits when the other is out of order (No 9's 12 read 2)",
      {(0, 1): 1, (0, 3): 2, (1, 10): 11}, lg.in_order({(0, 1): 1, (0, 3): 2, (1, 10): 11, (2, 1): 2}, 100))
# No 447: both readers read 36 as 56 and 38 as 58, two cells and a row on
# from 35; the run cannot rise 21 in two cells, so 39 and 41 are kept.
late = {(8, 2): 34, (8, 5): 35, (8, 7): 56, (9, 2): 58, (9, 9): 39, (10, 8): 41}
check("in_order rises no more than the cells between two reads (No 447's 36 read 56)",
      {(8, 2): 34, (8, 5): 35, (9, 9): 39, (10, 8): 41}, lg.in_order(late, 143, 13))
check("without the width the misread pair ties and is kept (mirror)", True, (8, 7) in lg.in_order(late, 143))

# A row and a column mostly blocks (No 15's last row is 9 blocks of 13):
# the band of blocks covers as much as a rule, and its edges are the rules.
BANDED = (".....#.",
          ".#.#...",
          ".......",
          "#.#.#.#",
          ".......",
          "##.###.")
img = Image.new("L", (1400, 1400), 235)
d = ImageDraw.Draw(img)
for y in range(1000, 1300, 40):                    # prose, so the page has its ink levels
    for x in range(100, 1200, 70):
        d.text((x, y), "word", fill=30)
nr, nc = len(BANDED), len(BANDED[0])
for i in range(nr + 1):
    d.line((X0, 200 + i * P, X0 + nc * P, 200 + i * P), fill=25, width=3)
for j in range(nc + 1):
    d.line((X0 + j * P, 200, X0 + j * P, 200 + nr * P), fill=25, width=3)
for r, row in enumerate(BANDED):
    for c, ch in enumerate(row):
        if ch == "#":
            d.rectangle((X0 + c * P, 200 + r * P, X0 + (c + 1) * P, 200 + (r + 1) * P), fill=20)
grids = [g for g in lg.find_grids(np.asarray(img, dtype=np.uint8)) if g["rows"]]
check("a grid with a row of blocks is found", 1, len(grids))
if grids:
    check("its rows, the band of blocks one row", list(BANDED), grids[0]["rows"])

# A map-shaped grid (No 3's India, No 4's England): cells inside a stepped
# outline, paper around it. Few rules cross the whole box, so they are
# measured against the outline's own width; the cells off it are blocks.
MAP = ("##...###",
       "#.r...##",
       "........",
       "...b....",
       "##.....#",
       "###..###",
       "###r.###")
img = Image.new("L", (1400, 1400), 235)
d = ImageDraw.Draw(img)
for y in range(1050, 1300, 40):                    # prose, so the page has its ink levels
    for x in range(100, 1200, 70):
        d.text((x, y), "word", fill=30)
for r, row in enumerate(MAP):
    for c, ch in enumerate(row):
        if ch == "#":
            continue
        x, y = X0 + c * P, 200 + r * P
        d.rectangle((x, y, x + P, y + P), outline=25, width=3)
        if ch in "r+":
            d.rectangle((x + P - 5, y, x + P + 5, y + P), fill=25)
        if ch in "b+":
            d.rectangle((x, y + P - 5, x + P, y + P + 5), fill=25)
# The outline's left stroke beside r6c3 breaks for 2 px halfway down (No 4's
# 40 cell), leaving two runs each under RULE_RUN.
d.rectangle((X0 + 3 * P - 3, 200 + 6 * P + 44, X0 + 3 * P + 3, 200 + 6 * P + 45), fill=235)
img = img.rotate(0.3, fillcolor=235)
grids = [g for g in lg.find_grids(np.asarray(img, dtype=np.uint8)) if g["rows"]]
check("a map-shaped grid is found", 1, len(grids))
if grids:
    check("its cells read back, those off the outline blocks, the cell beside a broken stroke a cell",
          list(MAP), grids[0]["rows"])
    check("its numbers are light_cells'", lg.numbers(list(MAP)), lg.numbers(grids[0]["rows"]))
# No 471 draws footballers for its blocks: a figure in a cell's middle,
# far under BLOCK_INK, is a block of a puzzle's grid; a numbered cell is not.
FIGS = ("..#..",
        ".....",
        "#...#",
        ".....",
        "..#..")
img = Image.new("L", (1400, 1400), 235)
d = ImageDraw.Draw(img)
for y in range(1050, 1300, 40):                    # prose, so the page has its ink levels
    for x in range(100, 1200, 70):
        d.text((x, y), "word", fill=30)
for i in range(6):
    d.line((X0, 200 + i * P, X0 + 5 * P, 200 + i * P), fill=25, width=3)
    d.line((X0 + i * P, 200, X0 + i * P, 200 + 5 * P), fill=25, width=3)
for r, row in enumerate(FIGS):
    for c, ch in enumerate(row):
        x, y = X0 + c * P, 200 + r * P
        if ch == "#":                              # a stick figure: head, body, legs
            d.ellipse((x + 38, y + 12, x + 52, y + 26), outline=20, width=3)
            d.line((x + 45, y + 26, x + 45, y + 58), fill=20, width=5)
            d.line((x + 45, y + 58, x + 35, y + 82), fill=20, width=4)
            d.line((x + 45, y + 58, x + 55, y + 82), fill=20, width=4)
            d.line((x + 30, y + 38, x + 60, y + 38), fill=20, width=4)
for (n, _), cells in sorted(lg.rg.light_cells(list(FIGS)).items()):
    y, x = cells[0]
    d.text((X0 + x * P + 6, 200 + y * P + 5), str(n), fill=20)
grids = [g for g in lg.find_grids(np.asarray(img, dtype=np.uint8)) if g["rows"]]
check("a grid with figures for blocks is found", 1, len(grids))
if grids:
    check("it is a puzzle's grid, not a report's", True, grids[0]["filled"] < 0.5)
    check("read plain, its figures are cells (letters given would be)", ["....."] * 5, grids[0]["rows"])
    check("figured, its figures are blocks, its numbered cells cells", (list(FIGS), 0.0),
          ((grids[0].get("figured") or {}).get("rows"), (grids[0].get("figured") or {}).get("filled")))
# No 419 strikes its blocks through and prints a letter Q in an open cell: only the struck cells are blocks.
for r, row in enumerate(FIGS):
    for c, ch in enumerate(row):
        x, y = X0 + c * P, 200 + r * P
        if ch == "#":
            d.rectangle((x + 4, y + 4, x + P - 4, y + P - 4), fill=235)
            d.line((x, y, x + P, y + P) if (r + c) % 4 else (x + P, y, x, y + P), fill=20, width=8)
d.ellipse((X0 + P + 25, 200 + 3 * P + 25, X0 + 2 * P - 25, 200 + 4 * P - 25), outline=20, width=4)
d.line((X0 + 2 * P - 40, 200 + 4 * P - 40, X0 + 2 * P - 24, 200 + 4 * P - 22), fill=20, width=5)
grids = [g for g in lg.find_grids(np.asarray(img, dtype=np.uint8)) if g["rows"]]
check("struck cells are blocks, a letter's cell is open", list(FIGS), (grids[0].get("figured") or {}).get("rows"))
# A rule on grey paper is as heavy as a bar and spans no more lines than a rule (No 562); a bar pale inside is one bar.
grey, hollow = np.full((40, 41), 0.25), np.zeros((40, 41))
grey[:, 19:22], hollow[:, 16:18], hollow[:, 18:21], hollow[:, 21:23] = 0.9, 1.0, 0.4, 1.0
check("span: a rule on grey paper, a hollow bar", (3, 7),
      (lg.span(grey, 20, 0, 40, 9, 1), lg.span(hollow, 20, 0, 40, 9, 1)))
# A side is a bar on ink of its own alone: out of the page's rules that way, not merely their widest.
rules = {(r, c, s): 3.0 + 0.1 * ((r + c) % 3) for r in range(6) for c in range(6) for s in "rb"}
rules.update({(0, 0, "r"): 9.0, (1, 1, "r"): 4.4, (2, 2, "b"): 3.5})
check("inked: a bar and a faint one, not a rule a little wide", {(0, 0, "r"), (1, 1, "r")},
      lg.inked({"sides": rules, "thin": 3.1}))
# Two strokes RULE_GAP + 1 apart stay two runs (mirror): text's stacked
# letters are no rule.
def joined(gap):
    col = np.zeros((200, 1), bool)
    col[10:40] = col[40 + gap:70 + gap] = True
    return bool(lg.runs_at_least(lg.bridged(col, 0), 45, 0).any())
check("a break of RULE_GAP joins two strokes, one wider splits them (mirror)", (True, False),
      (joined(lg.RULE_GAP), joined(lg.RULE_GAP + 1)))

# A rectangle whose frame breaks (No 1's report on No 3's page, its right
# frame faded beside row 1 for a third of a cell; No 30's and No 13's faded
# along a whole cell side): the paper outside does not leak in through the
# break, so every cell stays a cell.
for what, gap in (("for a third of a cell", (6 * P - 3, P + 30, 6 * P + 3, P + 60)),
                  ("along a whole cell side", (-3, 3 * P - 2, 3, 4 * P + 2))):
    img = Image.new("L", (1400, 1400), 235)
    d = ImageDraw.Draw(img)
    for y in range(1050, 1300, 40):                # prose, so the page has its ink levels
        for x in range(100, 1200, 70):
            d.text((x, y), "word", fill=30)
    for i in range(7):
        d.line((X0, 200 + i * P, X0 + 6 * P, 200 + i * P), fill=25, width=3)
        d.line((X0 + i * P, 200, X0 + i * P, 200 + 6 * P), fill=25, width=3)
    for r in range(6):
        for c in range(6):
            d.text((X0 + c * P + 40, 200 + r * P + 40), "E", fill=20)
    d.rectangle((X0 + gap[0], 200 + gap[1], X0 + gap[2], 200 + gap[3]), fill=235)  # the break
    img = img.rotate(0.3, fillcolor=235)
    grids = [g for g in lg.find_grids(np.asarray(img, dtype=np.uint8)) if g["rows"]]
    check(f"a rectangle whose frame breaks {what} is found", 1, len(grids))
    if grids:
        check("every cell of it stays a cell", ["......"] * 6, grids[0]["rows"])

# A small scan's two-digit number fills most of its corner: only the rules
# along the corner's edges are painted out, never a stroke of the number.
tile = np.full((40, 60), 235, np.uint8)
tile[0:3, :] = 20                                  # the rule above
tile[:, 0:3] = 20                                  # the rule left
tile[12, 8:48] = 20                                # the tops of "75", 2/3 of the width
tile[12:30, 30] = 20
got = lg.corner(tile, [0, 80], [0, 97], 0, 0, 128)
check("the rules are painted out", (False, False), (bool((got[0:3, 10:] < 128).any()), bool((got[10:, 0:3] < 128).any())))
check("the number's stroke is kept", True, bool((got[12, 8:48] < 128).all()))

# A grid whose two-letter runs go unnumbered (No 15, "no clues are given for
# words of two letters"): the fit bars them shut, so light_cells numbers
# the rows it gives as the page does.
SHORT = ["#...#",
         "..#..",
         "....."]
grid = {"rows": SHORT, "thin": 1.0,
        "sides": {(r, c, d): 1.0 for r in range(3) for c in range(5) for d in "rb"
                  if SHORT[r][c] != "#" and ((d == "r" and c < 4 and SHORT[r][c + 1] != "#")
                                             or (d == "b" and r < 2 and SHORT[r + 1][c] != "#"))}}
printed = lg.starts(SHORT, 3)
f = lg.fit(grid, {"ch": printed, "en5": printed})
check("unnumbered two-letter runs fit exactly", (3, True), (f["shortest"], f["exact"]))
check("and are barred shut, so light_cells numbers as printed", printed, lg.starts(f["rows"]))
check("no light of two is left", [], [k for k, cells in lg.rg.light_cells(f["rows"]).items() if len(cells) < 3])
# A grid that leaves one 2-cell run unnumbered but clues another (No 103:
# "10. Last two letters of above"): the run read with the next number at
# its start stays a light; the other is barred shut. Sides are all certain
# rules here, so only the numbering can move.
MIX = [".....",
       ".#..#",
       ".....",
       "#..#.",
       "....."]


def certain(rows):
    """Every side a certain rule, so only the numbering can move."""
    h, w = len(rows), len(rows[0])
    return {"rows": rows, "thin": 1.0,
            "sides": {(r, c, d): 0.5 for r in range(h) for c in range(w) for d in "rb"
                      if rows[r][c] != "#" and ((d == "r" and c < w - 1 and rows[r][c + 1] != "#")
                                                or (d == "b" and r < h - 1 and rows[r + 1][c] != "#"))}}


printed = lg.starts(lg.closed(MIX, 3, {(1, 2)}))     # the run at r1c2 numbered, r3c1's not
f = lg.fit(certain(MIX), {"ch": printed, "en5": printed})
runs = {cells[0]: len(cells) for (_, d), cells in lg.rg.light_cells(f["rows"]).items() if d == "across"}
check("a 2-cell run printed with the next number stays a light", (True, 2), (f["exact"], runs.get((1, 2))))
check("and the unnumbered one is barred shut", (None, printed), (runs.get((3, 1)), lg.starts(f["rows"])))
base = lg.starts(MIX, 3)
stray = {**base, (3, 1): 1}
check("a 2-cell run read with a number out of turn stays shut (mirror)", base,
      lg.starts(MIX, 3, {c: {n} for c, n in stray.items()}))

# The printer set a number a cell off its light's start (No 9's 8, left of
# 8-down): the start reads blank and the cell starts nothing.
OPEN3 = ["#..", "...", "..."]
assert lg.starts(OPEN3) == {(0, 1): 1, (0, 2): 2, (1, 0): 3, (2, 0): 4}
off = {(0, 1): 1, (0, 2): 2, (1, 1): 3, (2, 0): 4}
f = lg.fit(certain(OPEN3), {"ch": off, "en5": off})
check("a number printed a cell off its start is moved, not a disagreement", (True, [], [(1, 1)]),
      (f["exact"], f["disagree"], f["moved"]))
far = {(0, 1): 1, (0, 2): 2, (1, 2): 3, (2, 0): 4}
f = lg.fit(certain(OPEN3), {"ch": far, "en5": far})
check("one two cells off stays a disagreement (mirror)", ([(1, 2)], []), (f["disagree"], f["moved"]))

# No 0's 9x9 numbers every square by its place (width * row + col + 1),
# not its lights' starts: an exact fit of that kind is taken.
place = {(r, c): 3 * r + c + 1 for r in range(3) for c in range(3) if OPEN3[r][c] != "#"}
f = lg.fit(certain(OPEN3), {"ch": place, "en5": {**place, (2, 2): 1}})
check("squares numbered by their place fit as such", (True, "position", 7),
      (f["exact"], f.get("numbering"), f["agreed"]))
check("one read off its place is no positional fit (mirror)", 0,
      lg.positional(OPEN3, {"ch": {**place, (2, 2): 8}, "en5": {**place, (2, 2): 8}}, 4))
OPEN = ["...", "...", "..."]
starts_only = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4}
check("light-start numbers that equal their places are no positional fit (mirror)", 0,
      lg.positional(OPEN, {"ch": starts_only, "en5": starts_only}, 5))
# No 3 prints a number in a cell inside a light, so its tail runs one ahead
# of its lights: no bar mends that, but the count with that cell put in does.
STRAY = ["....", "....", "#..#"]
page = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (0, 3): 4, (1, 0): 5, (1, 2): 6, (2, 1): 7}
f = lg.fit(certain(STRAY), {"ch": page, "en5": page})
check("a number in a cell starting no light, the rest one ahead, is a stray", (True, [1, 2], STRAY),
      (f["exact"], f.get("stray"), f["rows"]))
odd = {**page, (2, 1): 8}
f = lg.fit(certain(STRAY), {"ch": odd, "en5": odd})
check("a stray that leaves another number off is no fit (mirror)", (False, None), (f["exact"], f.get("stray")))
# No 4 prints 4 left of 3 and skips 32: the page numbers its lights as printed.
OPEN = ["...", "...", "..."]
page = {(0, 0): 1, (0, 1): 3, (0, 2): 2, (1, 0): 4, (2, 0): 5}
f = lg.fit(certain(OPEN), {"ch": page, "en5": page})
check("two numbers printed each in the other's start are the page's numbering", (True, "printed", []),
      (f["exact"], f.get("numbering"), f["disagree"]))
check("its numbers are the page's", page, lg.as_printed(OPEN, {tuple(x[:2]): x[2] for x in f["printed"]}))
skip = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 5, (2, 0): 6}
check("a number skipped is the page's numbering", skip, lg.as_printed(OPEN, skip))
f = lg.fit(certain(OPEN), {"ch": skip, "en5": skip})
check("but no fit, as one misread is the same (mirror)", (False, None), (f["exact"], f.get("numbering")))
check("an unread start past a skipped number takes the next above, not the one skipped",
      {(0, 0): 1, (0, 1): 2, (0, 2): 4, (1, 0): 5, (2, 0): 6}, lg.as_printed(OPEN, {(0, 0): 1, (0, 1): 2, (0, 2): 4, (2, 0): 6}))
check("an unread start takes no number a later start prints", {(0, 0): 1, (0, 1): 3, (0, 2): 2, (1, 0): 4, (2, 0): 5},
      lg.as_printed(OPEN, {(0, 0): 1, (0, 2): 2, (1, 0): 4}))
odd = {**page, (1, 0): 5, (2, 0): 4}
f = lg.fit(certain(OPEN), {"ch": odd, "en5": odd})
check("two pairs swapped are no fit (mirror)", (False, None), (f["exact"], f.get("numbering")))
check("a number in its place in a cell starting no light is a stray no light takes, and 5 is skipped",
      {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 7},
      lg.as_printed(OPEN, {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (1, 1): 6, (2, 0): 7}))
check("a stray out of reading order contradicts the lights (mirror)", None,
      lg.as_printed(OPEN, {(0, 0): 1, (1, 1): 2}))
check("one number printed twice is no numbering (mirror)", None, lg.as_printed(OPEN, {(0, 0): 1, (0, 1): 1}))
# A lattice line laid 15 px above the 11 px bar's middle (gale_mephisto_read tries many): the side's window ends inside it.
dark = np.zeros((420, 420))
for at in (10, 110, 210, 310):
    dark[at - 1:at + 2, 10:311] = dark[10:311, at - 1:at + 2] = 1
dark[205:216, 110:210] = 1
ys, xs = [10, 110, 195, 310], [10, 110, 210, 310]
wide = lg.read_box(dark > 0.5, dark, ys, xs)[1][(1, 1, "b")]
near = lg.read_box(dark > 0.5, dark, ys, xs, ruled=False)[1][(1, 1, "b")]
check("a rule is followed out of its window", 11.0, wide)
check("but not for a caller judging trial lattices (mirror)", 6.0, near)

# grids_apart.in_strips gives the runs the whole mask gives, across the strips' edges and along either axis.
import grids_apart
speckled = np.random.default_rng(7).random((53, 71)) < 0.85
stripped = grids_apart.in_strips(lg.runs_at_least, 16)
for shape in ((53, 71), (16, 71), (5, 71), (53, 4)):
    part = speckled[:shape[0], :shape[1]]
    for axis in (0, 1):
        check(f"the runs of {shape} along {axis}, in strips", lg.runs_at_least(part, 6, axis).tolist(),
              stripped(part, 6, axis).tolist())
check("some run is long enough and some is not (mirror)", {True, False}, set(stripped(speckled, 6, 1).ravel().tolist()))
check("a single line's runs", [False, True, True, True, False, True],
      stripped(np.array([0, 1, 1, 1, 0, 1], bool), 1, 0).tolist())

# grids_apart: the search is made and cached by a child, this process never making it; a page it cannot read is an error.
import subprocess
import tempfile
from pathlib import Path
import file_gale_listener as fgl
os.environ["OCR_REMOTE"] = ""
def not_here(*a, **k):
    raise AssertionError("searched in this process")
fgl.grids_here = not_here
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    Image.new("L", (400, 500), 255).save(tmp / "blank.png")
    check("a page's grids come from the child", [], grids_apart.page_grids(tmp / "blank.png", "a-sha", tmp / "grids"))
    check("... which cached them", [], fgl.cached_grids("a-sha", tmp / "grids"))
    (tmp / "blank.png").unlink()
    check("... so they are not searched for again", [], grids_apart.page_grids(tmp / "blank.png", "a-sha", tmp / "grids"))
    (tmp / "bad.png").write_bytes(b"no picture")
    try:
        grids_apart.page_grids(tmp / "bad.png", "b-sha", tmp / "grids")
        failed = "no error"
    except subprocess.CalledProcessError:
        failed = "error"
    check("a search that fails is an error, never a page with no grid", "error", failed)
sys.exit(1 if fails else 0)
