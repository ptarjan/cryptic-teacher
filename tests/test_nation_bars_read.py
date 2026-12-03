#!/usr/bin/env python3
# nation_images.bars reads a barred grid's heavy bars off its picture, and
# printed_bars accepts a reading only if it numbers as the clue list does.
#
#     python3 tests/test_nation_bars_read.py
import io
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import fetch_nation as fn
import nation_images as ni
from PIL import Image, ImageDraw

fails = []
CELL, COLS, ROWS = 30, 4, 3
# 4x3, 3px thin rules, a 7px bar right of (1,0) and a 7px bar below (2,1).
WANT = (".r..", "..b.", "....")


def picture(want):
    img = Image.new("L", (CELL * COLS + 7, CELL * ROWS + 7), 255)
    d = ImageDraw.Draw(img)
    for i in range(COLS + 1):
        d.rectangle([3 + i * CELL - 1, 3, 3 + i * CELL + 1, 3 + ROWS * CELL], fill=0)
    for j in range(ROWS + 1):
        d.rectangle([3, 3 + j * CELL - 1, 3 + COLS * CELL, 3 + j * CELL + 1], fill=0)
    for y, row in enumerate(want):
        for x, c in enumerate(row):
            if c in "r+":
                d.rectangle([3 + (x + 1) * CELL - 3, 3 + y * CELL, 3 + (x + 1) * CELL + 3,
                             3 + (y + 1) * CELL], fill=0)
            if c in "b+":
                d.rectangle([3 + x * CELL, 3 + (y + 1) * CELL - 3, 3 + (x + 1) * CELL,
                             3 + (y + 1) * CELL + 3], fill=0)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


data = picture(WANT)
got = ni.bars(data, COLS, ROWS)
if got != WANT:
    fails.append(f"bars read {got}, want {WANT}")
# The reading numbers as itself (what printed_bars asks of a clue list).
across, down = fn.barred_lights(WANT)
listed_across = [[n, v[2], "plain", {}] for n, v in sorted(across.items())]
listed_down = [[n, v[2], "plain", {}] for n, v in sorted(down.items())]
if not listed_across or not listed_down:
    fails.append("the control grid has no lights")
if fails:
    print("FAIL test_nation_bars_read:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("ok test_nation_bars_read")
