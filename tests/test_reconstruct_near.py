#!/usr/bin/env python3
"""reconstruct_near / rebuild_near: the grid the clue list allows that a noisy picture disagrees with least.

Run directly: python3 tests/test_reconstruct_near.py
"""
import _path  # puts tools/ on sys.path
import sys

import file_trove_puzzles as ftp
import reconstruct_grid as R
from fetch_puzzle import read_puzzle_file, resolve_puzzle

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (f" {detail}" if detail and not ok else ""))
    if not ok:
        fails.append(name)


puz = read_puzzle_file(resolve_puzzle("cyclops-278"))
want = R.grid_of(puz)
side = len(want)
spec = R.lights_of(puz)
flipped = [list(r) for r in want]
for y, x in ((0, 0), (3, 5), (7, 7), (9, 2)):
    flipped[y][x] = "#" if flipped[y][x] == "." else "."
picture = tuple("".join(r) for r in flipped)
cost = ftp.near_cost([picture])

found, info = R.reconstruct_near(spec, cost, 0, cols=side, rows=side, max_nodes=400_000)
check("a cap of nothing keeps only grids that are the picture", all(g == picture for g in found), f"{len(found)}")
found, info = R.reconstruct_near(spec, cost, ftp.NEAR_UNIT * 8, cols=side, rows=side, max_nodes=400_000)
check("a noisy picture's cap finds the grid", want in [tuple(g) for g in found] and not info["truncated"], f"{len(found)}")
check("grid_cost counts the picture's cells it disagrees on",
      R.grid_cost(want, cost) <= ftp.NEAR_UNIT * 4, str(R.grid_cost(want, cost)))

parsed = {"across": [], "down": []}
for e in sorted(puz["entries"], key=lambda e: e["number"]):
    parsed[e["direction"]].append({"tokens": [{e["number"]}], "text": "", "see": None,
                                   "enums": {str(e["length"])}})
grid, why = ftp.rebuild_near(parsed, {side: cost})
check("rebuild_near gives the grid under a noisy picture", grid is not None and tuple(grid) == want, str(why))

sys.exit(1 if fails else 0)
