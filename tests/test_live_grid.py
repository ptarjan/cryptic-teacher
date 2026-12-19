#!/usr/bin/env python3
# Does live_lattice pick the day's grid, left of its title, over the previous solution grid the page's grid search took
# (LIVE_GRID, file_archive_org_puzzles.live_lattice), and nothing else?
#
#     python3 tests/test_live_grid.py
#
# Pure function on the lattice blocks measured on two TLS pages (lattice_blocks of a strip round the title); no image is read.
import os
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as f

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: wanted {want!r}, got {got!r}")


# 2003-05-30 No 508 (layout A): the live grid 720 wide left of the title, the solution 409 wide under it
a_title, a_live, a_solution = (1921, 1747, 2431, 1791), (1150, 1755, 1870, 2466), (1982, 2056, 2391, 2466)
check("A: the solution grid read, the live grid left of the title is taken", a_live,
      f.live_lattice([a_live, a_solution], a_title, a_solution))
# 2008-09-05 No 754 (layout B): the title heads two clue columns between the live grid and the solution grid
b_title, b_live, b_solution = (1113, 1639, 1417, 1679), (180, 1646, 900, 2357), (1628, 1645, 1935, 1951)
check("B: the same", b_live, f.live_lattice([b_solution, b_live], b_title, b_solution))
check("the live grid already located is nothing to change", None, f.live_lattice([a_live, a_solution], a_title, a_live))
check("a grid left of the title less than LIVE_OVER_SOLUTION times the located one is no live grid", None,
      f.live_lattice([(1620, 1755, 1870, 2466)], a_title, a_solution))
check("a block right of the title's middle is not left of it", None,
      f.live_lattice([(2500, 1755, 3220, 2466)], a_title, a_solution))
check("a block that does not stand at the title's line is another print's", None,
      f.live_lattice([(1150, 2600, 1870, 3300)], a_title, a_solution))
check("no located grid: nothing to compare with", None, f.live_lattice([a_live], a_title, None))
check("no title: nothing to compare with", None, f.live_lattice([a_live], None, a_solution))
check("the widest of two qualifying blocks", (100, 1755, 1100, 2700),
      f.live_lattice([a_live, (100, 1755, 1100, 2700)], a_title, a_solution))
check("the live grid keeps the title's line over the grid's top, as the scans print it", True,
      a_live[1] <= a_title[3] and a_live[3] >= a_title[1])

if fails:
    print(f"{fails} failed")
    sys.exit(1)
print("all ok")
