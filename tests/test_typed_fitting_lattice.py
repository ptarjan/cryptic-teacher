#!/usr/bin/env python3
"""read_fitting passes over a lattice whose bars read but that the caller's counts refuse, to the grid's own."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_mephisto_read as gm

barred = ["r" * 12] * 3 + ["." * 12] * 9  # 36 barred cells
other = ["." * 12] * 9 + ["r" * 12] * 3
crowded = ["r" * 12] * 12  # a lattice on text: more barred cells than a Mephisto's
grids = {1: None, 2: crowded, 3: barred, 4: other}
real = gm.every_lattice, gm.read_lattice
try:
    gm.every_lattice = lambda ink: ((ink, k, k) for k in grids)
    gm.read_lattice = lambda gray, ink, ys, xs, wanted=None: (grids[ys], None, None)
    gray = np.zeros((40, 40), np.uint8)
    assert gm.read_fitting(gray, lambda rows: True) == barred
    assert gm.read_fitting(gray, lambda rows: rows == other) == other
    assert gm.read_fitting(gray, lambda rows: False) is None
finally:
    gm.every_lattice, gm.read_lattice = real
print("ok")
