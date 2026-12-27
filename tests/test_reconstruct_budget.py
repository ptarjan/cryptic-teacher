#!/usr/bin/env python3
"""reconstruct_grid's node budget covers every path, and its pruning is sound.

Run directly: python3 tests/test_reconstruct_budget.py
"""
import _path  # puts tools/ on sys.path
import random
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

import reconstruct_grid as R
import twin_search
from fetch_puzzle import resolve_puzzle
from puzzle_io import read_puzzle_file
from _check import detailed_tail as check, fails


# 1. A list with many unknown lengths used to nest in_run/branch_down far past
#    the cap, because only column() counted. The cap now bounds every path.
spec = [(None, "across", None)] * 16 + [(None, "down", None)] * 16
t = time.time()
found, info = R.reconstruct(spec, cols=15, rows=15, max_nodes=30_000, min_light=3)
check("budget stops an all-unknown search", info["truncated"] and not found
      and info["steps"] <= 4 * 30_000 + 100
      and info["nodes"] <= 30_001 and time.time() - t < 60,
      f"nodes={info['nodes']} {time.time() - t:.0f}s")

# 2. Linked groups squeeze their unknown members' lengths.
def bounds(across, members, total):
    s = R._Solver(across, [3, 6], None, None, 15, 15, 2, True, 100,
                  groups=[(members, total)], min_light=3)
    return [(s.lmin[i], s.lmax[i]) for i in range(len(across))]


check("a group with one unknown pins it",
      bounds([4, None, 5], [("across", 0), ("across", 1)], 9)[1] == (5, 5))
check("a group of two unknowns is bounded by its total",
      bounds([4, None, None], [("across", 0), ("across", 1), ("across", 2)], 15)[1:] == [(3, 8), (3, 8)])

# 3. The pruning (tail numbering, per-run tail check, length bounds, the
#    Cyclops caps) never throws out the grid a filed puzzle has.
for pid in ("cyclops-278", "cyclops-280"):
    puz = read_puzzle_file(resolve_puzzle(pid))
    want = R.grid_of(puz)
    got, info = R.reconstruct(R.lights_of(puz), cols=15, rows=15, max_nodes=400_000,
                              min_light=3, no_square=True, min_row_white=3,
                              max_black_run=9)
    check(f"{pid} still rebuilds", want in got, f"found {len(got)} truncated={info['truncated']}")

# 4. twin_search's extra pruning cuts dead rows only: with and without it, a search that finishes finds the same
#    grids, from lengths alone and from answers that cross.
def both_ways(grid, words):
    lights = R.light_cells(grid)
    letters = {d: [w for (_, way), w in zip(lights, words) if way == d] for d in ("across", "down")} if words else None
    out = []
    for solver in (R._Solver, twin_search.TwinSolver):
        s = solver([len(c) for (_, d), c in lights.items() if d == "across"],
                   [len(c) for (_, d), c in lights.items() if d == "down"], None, None, len(grid[0]), len(grid),
                   10**6, True, 40_000, words=(letters["across"], letters["down"]) if words else None)
        out.append((sorted(s.run()), s.nodes, s.hit_cap))
    return out


rng, tried, plain, pruned, differ = random.Random(9057), 0, 0, 0, []
while tried < 60:
    size = rng.choice((7, 8, 9))
    cells = [["."] * size for _ in range(size)]
    for _ in range(rng.randint(size, size * size // 3)):
        x, y = rng.randrange(size), rng.randrange(size)
        cells[y][x] = cells[size - 1 - y][size - 1 - x] = "#"
    grid = tuple("".join(row) for row in cells)
    if R.conventions_broken(grid):
        continue
    ink = [[rng.choice("ABC") for _ in range(size)] for _ in range(size)]
    words = ["".join(ink[y][x] for y, x in c) for c in R.light_cells(grid).values()]
    (a, na, capped), (b, nb, _) = both_ways(grid, words if tried % 2 else None)
    if capped:
        continue
    tried, plain, pruned = tried + 1, plain + na, pruned + nb
    if a != b or grid not in b:
        differ.append(grid)
check("twin_search loses no grid", not differ, f"{len(differ)} differ: {differ[:1]}")
check("twin_search cuts nodes", pruned < plain, f"{pruned} against {plain}")

sys.exit(1 if fails else 0)
