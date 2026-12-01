"""FT_LATTICE: lattice_blocks finds a ruled crossword block joined to the print round it, lattice_near_title picks it, and the reason's
rescan / due (plain script, no pytest)."""
import importlib.util
import os
import random

import _path
import file_archive_org_puzzles as fa
from PIL import Image, ImageDraw

random.seed(5)
W, H, P, N = 3296, 3000, 48, 15
img = Image.new("L", (W, H), 255)
dr = ImageDraw.Draw(img)
gx, gy = 200, 1500
for k in range(N + 1):
    dr.line([(gx, gy + k * P), (gx + N * P, gy + k * P)], fill=0, width=3)
    dr.line([(gx + k * P, gy), (gx + k * P, gy + N * P)], fill=0, width=3)
for r in range(N):
    for c in range(N):
        if random.random() < 0.17:
            dr.rectangle([gx + c * P + 2, gy + r * P + 2, gx + (c + 1) * P - 2, gy + (r + 1) * P - 2], fill=0)
# print joined to the grid: lines of text-like short strokes under and beside it (no rule a cell long among them)
for y in range(gy + N * P + 4, gy + N * P + 400, 22):
    for x in range(gx, gx + 900, 14):
        dr.rectangle([x, y, x + 8, y + 9], fill=0)
for y in range(gy - 300, gy + N * P, 22):
    for x in range(gx + N * P + 3, gx + N * P + 600, 14):
        dr.rectangle([x, y, x + 8, y + 9], fill=0)
blocks = fa.lattice_blocks(img)
assert len(blocks) == 1, blocks
b = blocks[0]
assert abs(b[0] - gx) <= 4 and abs(b[1] - gy) <= 4 and abs(b[2] - gx - N * P) <= 4 and abs(b[3] - gy - N * P) <= 4, b
# a title line over it: the grid is under the title
title = (gx - 100, gy - 60, gx - 100 + 960, gy - 25)
assert fa.lattice_near_title(img, title) == (b, "below"), fa.lattice_near_title(img, title)
# a title far from it finds none
assert fa.lattice_near_title(img, (2400, 100, 3300, 140)) is None
# a page of print and no ruled block has none
blank = Image.new("L", (W, 800), 255)
d2 = ImageDraw.Draw(blank)
for y in range(50, 750, 22):
    for x in range(100, 3000, 14):
        d2.rectangle([x, y, x + 8, y + 9], fill=0)
assert fa.lattice_blocks(blank) == []

spec = importlib.util.spec_from_file_location(
    "ft_lattice", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261203_2359_ft_lattice.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
key = sorted(fa.current_keys(fa.GALE_FT))[0]
row = {"edition": "GaleFT1984UKEnglish/1984-09-08", "inputs": "x", "scanKey": key, "verdicts": [], "readAt": "2999-01-01T00:00:00+00:00",
       "scan": {"date": "1984-09-08", "item": "GaleFT1984UKEnglish", "puzzles": [], "solutions": [], "wholeUntitled": True}}
assert not mod.rescan(row) and not mod.due(row)  # read after the push (placeholder cutoff)
row["readAt"] = "2026-11-01T00:00:00+00:00"
assert mod.rescan(row)
assert not mod.rescan({**row, "scan": {**row["scan"], fa.FT_LATTICE_READ: True}})
refused = {"edition": "GaleFT1974UKEnglish/1974-02-27", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00",
           "verdicts": [{"cause": "not-a-grid", "refused": "the ink under the title is 522x414, not a grid"}]}
assert not mod.rescan(refused)
assert mod.REASON.due(refused) or fa.specific_fix_reason(refused)
print("ok")
