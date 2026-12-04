#!/usr/bin/env python3
# file_archive_org_puzzles.merge_rows: a tall box on a row's band edge no longer draws the line above into the row.
# 1985-11-12 FT (No 5,871): "(8)" ends the clue above, and "perhaps, put into" is a box as tall as two rows, so the
# row of "10 Pancake," was filed "10 Pancake, (8) perhaps, put into". A row holding two pieces that share a column
# is split into the printed rows (pieces: y0, y1, x0, x1, text).
#
#     python3 tests/test_merge_rows_bridged.py
import sys

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: want {want!r}, got {got!r}")


col = [
    (3661, 3704, 352, 600, "advocate of women's rights"),
    (3703, 3726, 356, 390, "(8)"),
    (3703, 3744, 459, 665, "perhaps, put into"),
    (3721, 3750, 316, 449, "10 Pancake,"),
    (3733, 3773, 349, 495, "shape (4, 2)"),
]
got = [r[4] for r in fa.merge_rows(col)]
check("the count of the clue above stays on its own row", True, "(8)" in got)
check("the row of 10 Pancake holds no count", True, "10 Pancake, perhaps, put into" in got)

# A row of one line with a number read apart is left alone.
plain = [(100, 120, 10, 30, "5"), (98, 124, 40, 200, "Clue words here")]
check("number and words stay one row", ["5 Clue words here"], [r[4] for r in fa.merge_rows(plain)])

sys.exit(1 if fails else 0)
