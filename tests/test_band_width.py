#!/usr/bin/env python3
# A close-up's band is as wide as the print column: where the first reader's window ended mid-word, the other readers'
# columns of the same print column give the rest; a column beside it adds nothing.
#
#     python3 tests/test_band_width.py
import sys

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

short = [(70, 90, 50, 200, "DOWN"), (100, 120, 50, 650, "3 Not the first time, obvi"), (122, 142, 50, 650, "happening (5)")]
whole = [(70, 90, 48, 200, "DOWN"), (100, 120, 48, 900, "3 Not the first time, obviously"), (122, 142, 48, 700, "happening (5)")]
beside = [(70, 90, 950, 1100, "DOWN"), (100, 120, 950, 1600, "3 Another column's clue (4)")]
fails = 0
for name, want, cols in (
        ("the second reader's column widens the band", (100, 142, 48, 900), {"ch": [short], "en5": [whole]}),
        ("one reader alone gives its own width", (100, 142, 50, 650), {"ch": [short]}),
        ("a column beside it adds nothing", (100, 142, 50, 650), {"ch": [short], "en5": [beside]})):
    got = fa.garbled_band(cols, "3-down")
    ok = got is not None and got[0] == want
    fails += not ok
    print(("  ok: " if ok else f"  FAIL ({got}): ") + name)
sys.exit(bool(fails))
