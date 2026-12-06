"""HALFTURN_FIT: a grid one cell pair off half-turn symmetry is completed only by the completion the clue numbers and counts
lie on (plain check() script)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import grid_halfturn_fit as hf
import reconstruct_grid as rg


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        sys.exit(1)


N = 11
want = ["".join("#" if r % 2 and c % 2 and (r, c) != (5, 5) else "." for c in range(N)) for r in range(N)]


def clues(grid):
    out = {"across": [], "down": []}
    for (n, d), cells in sorted(rg.light_cells(grid).items()):
        out[d].append({"tokens": [{n}], "text": "x", "enums": {str(len(cells))}, "see": None})
    return out


def with_cell(grid, y, x, ch):
    rows = list(grid)
    rows[y] = rows[y][:x] + ch + rows[y][x + 1:]
    return rows


check("a symmetric grid has no off pair", hf.orphans(want) == [] and hf.completions(want) == [])
# a white cell read as a block: its partner (the cell the print kept) is the orphan
blocked = with_cell(want, 1, 2, "#")
check("one orphan", hf.orphans(blocked) == [(9, 8)])
got = hf.fitted(blocked, clues(want))
check("the completion the print's numbers and counts lie on stands", got is not None and got[0] == want)
# a block invented where the print has a white cell
invented = with_cell(want, 3, 4, "#")
check("the other way: the orphan is a block when only that lies on the clues",
      hf.fitted(with_cell(want, 3, 4, "#"), clues(with_cell(invented, 7, 6, "#"))) is not None)
# clues that fit no completion leave the grid as read
check("clues on no completion", hf.fitted(blocked, clues(with_cell(want, 4, 4, "#"))) is None)
# an asymmetric grid whose clues lie on it as it is: the one completion that agrees is not forced
check("a symmetric completion that the clues contradict is refused", hf.fitted(blocked, clues(blocked)) is None)
