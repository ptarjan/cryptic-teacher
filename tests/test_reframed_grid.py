"""fa.partial_lattice / fa.reframed: a solution grid whose crop lost its right columns and foot (independent-8338: 13.7 of 15
columns) is found by the puzzle's own blocks and read whole; a stranger's grid is not; the reason file's due takes rows
refused for their blocks whose puzzle is filed without every answer."""
import importlib.util
import os
import random
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import _solved
import file_archive_org_puzzles as fa
import _held
_held.keep(fa)

# Fitting the lattices is 40 of this script's 52 seconds, the same pictures and answers every push.
for _name in ("partial_lattice", "own_lattice"):
    setattr(fa, _name, _solved.keeping(fa, _name))

fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


def pattern(seed, n=15):
    """A half-turn symmetric n x n block pattern: rows of "#" and "."."""
    rnd = random.Random(seed)
    cells = [[False] * n for _ in range(n)]
    for i in range(n * n // 2):
        if rnd.random() < 0.28:
            r, c = divmod(i, n)
            cells[r][c] = cells[n - 1 - r][n - 1 - c] = True
    return ["".join("#" if c else "." for c in row) for row in cells]


def draw(grid, pitch, size, at, letters=True):
    """A page-grey picture `size` (w, h) with `grid` printed at `at` (x, y): blocks black, light cells white with a
    thin rule and a letter's worth of ink."""
    img = Image.new("L", size, 255)
    d = ImageDraw.Draw(img)
    x0, y0 = at
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            box = (x0 + c * pitch, y0 + r * pitch, x0 + (c + 1) * pitch - 1, y0 + (r + 1) * pitch - 1)
            if ch == "#":
                d.rectangle(box, fill=0)
            else:
                d.rectangle(box, outline=0, width=1)
                if letters:
                    d.text((box[0] + pitch // 3, box[1] + pitch // 4), "E", fill=0)
    return img


GRID, STRANGER = pattern(1), pattern(2)
PITCH = 24
# The grid prints at (60, 40); the window ends 330 px right of its left edge and 330 down: 13.7 of 15 cells each way.
page = draw(GRID, PITCH, (700, 600), (60, 40))
window = np.asarray(page.crop((40, 20, 40 + 330 + 20, 20 + 330 + 20)), dtype=np.uint8)
got = fa.partial_lattice(window, GRID)
same("the clipped grid is found", True, got is not None and got[1] >= fa.SOLUTION_BLOCKS)
if got:
    want = (60 - 40, 40 - 20, 60 - 40 + 15 * PITCH, 40 - 20 + 15 * PITCH)
    same("its whole lattice is placed, past the window", True, all(abs(a - b) <= 3 for a, b in zip(got[3], want)))
    same("it compares the cells the window holds", True, 0.5 * 225 <= got[2] < 225)
stranger = fa.partial_lattice(window, STRANGER)
same("another puzzle's blocks do not fit the same picture", True, stranger is None or stranger[1] < fa.SOLUTION_BLOCKS)
same("a blank window fits nothing", True, (lambda g: g is None or g[1] < fa.SOLUTION_BLOCKS)(
    fa.partial_lattice(np.full((300, 300), 255, np.uint8), GRID)))

# reframed(): the page is cut where the lattice is and read; a read under the bar leaves the refusal.
tmp = Path(tempfile.mkdtemp())
fa.CROPS = tmp
edition = tmp / "GaleIndependent2012UKEnglish" / "2012-08-30"
edition.mkdir(parents=True)
sol = {"dir": edition, "box": (60, 20, 170, 36), "number": 8073, "leaf": 0}
refused = {"refused": fa.BLOCKS_REFUSED, "blocks": 0.7}
seen = []


def fake_read(path, grid, tight=False, bounded=False, classify=False, lean=False, enums=None, framing=None, named=False):
    with Image.open(path) as im:
        seen.append(im.size)
    return {(1, "across"): "ENTER"}, {"blocks": 1.0, "accepted": 1, "lights": 1}


real = fa.trove_solution_ocr.read_answers
fa.trove_solution_ocr.read_answers = fake_read
try:
    answers, stats = fa.reframed(page, sol, GRID, False, False, None, {}, dict(refused))
    same("a refused grid is read on its found lattice", ({"1-across": "ENTER"}, True),
         (answers, stats.get("reframed", 0) >= fa.SOLUTION_BLOCKS))
    same("the cut is the whole grid and a margin, read at three times", True,
         bool(seen) and abs(seen[0][0] / 3 - (15 * PITCH + PITCH / 2)) <= 8 and abs(seen[0][1] / 3 - (15 * PITCH + PITCH / 2)) <= 8)
    same("a reading not refused for its blocks is left alone", ({"2-down": "X"}, {"blocks": 0.9}),
         fa.reframed(page, sol, GRID, False, False, None, {"2-down": "X"}, {"blocks": 0.9}))
    other = dict(refused)
    same("a picture that is not the puzzle's grid stays refused", ({}, other),
         fa.reframed(page, sol, STRANGER, False, False, None, {}, other))
    fa.trove_solution_ocr.read_answers = lambda *a, **k: ({(1, "across"): "ENTER"}, {"blocks": 0.5})
    same("a lattice that still reads under the bar stays refused", ({}, other),
         fa.reframed(page, sol, GRID, False, False, None, {}, other))
    # The heading's column: a grid wholly to its right is a neighbour's.
    far = {**sol, "box": (500, 20, 600, 36)}
    fa.trove_solution_ocr.read_answers = fake_read
    same("a grid outside the heading's column is not taken", ({}, other),
         fa.reframed(page, far, GRID, False, False, None, {}, other))
finally:
    fa.trove_solution_ocr.read_answers = real

same("a kept reading refused for its blocks is stale until reframed", (True, False, False),
     (fa.reframe_stale({"stats": refused}), fa.reframe_stale({"stats": refused, "reframed": True}),
      fa.reframe_stale({"stats": {"blocks": 0.9}})))

spec = importlib.util.spec_from_file_location("reframed_grid", os.path.join(ROOT, "tools", "reasons", "20261231_2359_reframed_grid.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
row = {"inputs": "x", "edition": "GaleIndependent2012UKEnglish/2012-08-29", "readAt": "2026-11-01T00:00:00+00:00",
       "verdicts": [{"id": "independent-8073", "number": 8073, "solutionFrom": "2012-08-30 leaf 0", "solution": dict(refused)}]}
real_state, real_fix = fa.filed_state, fa.specific_fix_reason
try:
    fa.specific_fix_reason = lambda r: None
    fa.filed_state = lambda series, n: (False, True)
    same("a refused grid of a puzzle held without answers is due", True, bool(mod.due(row)))
    fa.filed_state = lambda series, n: (True, True)
    same("a puzzle held with every answer is not", False, bool(mod.due(row)))
    fa.filed_state = lambda series, n: (False, True)
    same("a row read after the push is not", False, bool(mod.due({**row, "readAt": "2999-01-01T00:00:00+00:00"})))
    same("a grid refused for another cause is not", False, bool(mod.due(
        {**row, "verdicts": [{**row["verdicts"][0], "solution": {"refused": "no ink under the heading"}}]})))
finally:
    fa.filed_state, fa.specific_fix_reason = real_state, real_fix

print("reframed grid: all checks passed" if not fails else f"reframed grid: {fails} FAILED")
sys.exit(1 if fails else 0)
