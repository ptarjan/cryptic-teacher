#!/usr/bin/env python3
"""fa.widen_right: a window cut through a clue column is widened to the column the evenly pitched number columns imply
(WIDEN_WINDOW). Pure words (1944-06-27's narrow window, x 3172-4044). Plain script.

    python3 tests/test_widen_right.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

BAD = 0


def check(name, got, want):
    global BAD
    if got != want:
        BAD += 1
        print(f"FAIL {name}: got {got!r}, want {want!r}", file=sys.stderr)


words = []
for col, x in enumerate((3245, 3495, 3746)):
    for k in range(6):
        y = 4160 + 45 * k
        words += [(x, y, x + 200, y + 22, f"{k + 1 + 6 * col} Clue words"), (x, y + 22, x + 150, y + 42, "(5)")]
# the fourth column's slivers on the edge at 4044
words += [(4005 + k % 2 * 12, 4158 + 21 * k, 4043, 4178 + 21 * k, "SO") for k in range(8)]
check("widened to the fourth column", fa.widen_right(words, 4044, 4147, 4502), 4244)
check("no slivers, no widening", fa.widen_right(words[:-8], 4044, 4147, 4502), None)
check("one number column only", fa.widen_right([w for w in words if w[0] != 3245 and w[0] != 3495], 4044, 4147, 4502), None)
sys.exit(1 if BAD else 0)
