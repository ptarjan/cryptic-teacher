#!/usr/bin/env python3
# Does a Nation barred grid (fetch_nation.BARRED_GRIDS) number as its clue list?
#
#     python3 tests/test_nation_barred.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import fetch_nation as fn

fails = []
across, down = fn.barred_lights(fn.BARRED_GRIDS["nation-3450"])
want_across = [1, 5, 10, 11, 12, 13, 14, 16, 18, 20, 21, 23, 27, 29, 30, 31, 32, 33, 34]
want_down = {1: 5, 2: 6, 3: 4, 4: 6, 5: 6, 6: 4, 7: 5, 8: 6, 9: 4, 15: 6, 17: 5, 19: 6,
             20: 5, 22: 5, 24: 4, 25: 4, 26: 4, 28: 4}
if sorted(across) != want_across:
    fails.append(f"3450 across lights {sorted(across)}, want {want_across}")
if {n: v[2] for n, v in down.items()} != want_down:
    fails.append(f"3450 down lengths {({n: v[2] for n, v in down.items()})}")
# every light fits the 11x10 grid, and a 2x2 grid with bar right of its first cell numbers 1, 2 down and 3 across.
a, d = fn.barred_lights(["r.", ".."])
if a != {3: (0, 1, 2)} or d != {1: (0, 0, 2), 2: (1, 0, 2)}:
    fails.append(f"tiny barred grid read as {a} {d}")
if fails:
    print("FAIL test_nation_barred:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("ok test_nation_barred")
