#!/usr/bin/env python3
# A solution grid printed in a thick frame and a white gutter, its blocks small, is fitted on its cells (not the frame's outer
# rules) and judged the puzzle's; another grid's blocks are not (trove_solution_ocr.zone_lattice, fitted_lattice, cut_misses).
#
#     python3 tests/test_zone_lattice.py
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import trove_solution_ocr as T

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


N, CELL, FRAME, GUTTER = 15, 36, 10, 24
RANDOM = np.random.RandomState(3)
GRID = ["".join("#" if RANDOM.rand() < 0.3 else "." for c in range(N)) for r in range(N)]
OTHER = ["".join("#" if RANDOM.rand() < 0.3 else "." for c in range(N)) for r in range(N)]


def printed(grid):
    """A zone image: a thick black frame, a white gutter, then the cells with no rules, a block a small black square (half a
    cell), a letter a thin stroke."""
    edge = FRAME + GUTTER
    size = 2 * edge + N * CELL
    img = np.full((size, size), 255, np.uint8)
    img[:FRAME, :] = img[-FRAME:, :] = 0
    img[:, :FRAME] = img[:, -FRAME:] = 0
    for r in range(N):
        for c in range(N):
            y, x = edge + r * CELL, edge + c * CELL
            if grid[r][c] == "#":
                img[y + 9:y + 27, x + 9:x + 27] = 0
            else:
                img[y + 8:y + 28, x + 17:x + 20] = 0
                img[y + 8:y + 11, x + 10:x + 26] = 0
    return img


img = printed(GRID)
lat, agreement, sure = T.zone_lattice(img, GRID)
check("the frame's outer rules do not take the cells", T.lattice(img, N, tight=True)[0] < FRAME + GUTTER - CELL / 4)
check("the fitted lattice starts at the cells", abs(lat[0] - (FRAME + GUTTER)) < CELL / 4 and abs(lat[1] - (FRAME + GUTTER)) < CELL / 4)
check("the grid's own blocks are surely its blocks", sure)
check("another grid's blocks are not", not T.zone_lattice(img, OTHER)[2])
check("cut_misses counts cells over the cut", T.cut_misses(np.array([[0.1, 0.9], [0.8, 0.0]]), ["#.", ".#"]) == 0
      and T.cut_misses(np.array([[0.1, 0.9], [0.8, 0.0]]), ["#.", "#."]) == 1)
sys.exit(1 if fails else 0)
