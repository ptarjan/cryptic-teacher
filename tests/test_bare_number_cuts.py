#!/usr/bin/env python3
"""fa.opening_cut with clue numbers boxed alone (OPEN_NUMBERS in the quarters' gutters): a sub-column whose numbers are
boxes of their own ("22", then its words) opens where those boxes align, so the cut lies left of them. Pure words, no
page. Plain script.

    python3 tests/test_bare_number_cuts.py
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


grid = (2042, 2500, 2805, 3265)
# 1932-10-24 shape: the right sub-column's numbers are boxes of their own at x 2230-2233, their words from 2257.
rows = []
for k, (n, y) in enumerate(zip((22, 24, 26, 29), (3364, 3380, 3398, 3420))):
    rows.append([(2230 + k % 2 * 3, y, 2250, y + 16, str(n)), (2257, y, 2400, y + 17, "Specimen of words")])
    rows.append([(2070, y, 2200, y + 17, "Kind of sickness")])
check("cut moved left of boxed numbers", fa.opening_cut(rows, grid, 2254), 2229)
# Numbers glued to their words (one box): the old rule stands, the cut is the same either way.
glued = [[(2230, y, 2400, y + 17, f"{n} Specimen of words")] for n, y in zip((22, 24, 26, 29), (3364, 3380, 3398, 3420))]
check("glued numbers", fa.opening_cut(glued, grid, 2254), 2229)
# No numbers near the cut: unchanged.
check("no openings", fa.opening_cut([[(2070, 3364, 2200, 3380, "Kind of sickness")]], grid, 2254), 2254)
# A cut already left of the numbers stays.
check("cut left stays", fa.opening_cut(rows, grid, 2200), 2200)
sys.exit(1 if BAD else 0)
