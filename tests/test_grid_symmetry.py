"""GRID_SYMMETRY: a pattern a row short of a square is completed by the print's half-turn symmetry and kept only when exactly one
completion agrees with the clue list (plain check() script)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import grid_symmetry as gs
import reconstruct_grid as rg


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        sys.exit(1)


N = 9
want = ["".join("#" if r % 2 and c % 2 else "." for c in range(N)) for r in range(N)]
cut = want[:-1]  # the last row lost from the picture


def clues(grid, enum=None):
    out = {"across": [], "down": []}
    for (n, d), cells in sorted(rg.light_cells(grid).items()):
        out[d].append({"tokens": [{n}], "text": "x", "enums": {str(enum or len(cells))}, "see": None})
    return out


parsed = clues(want)
check("cut row completed", gs.symmetric_grid(parsed, cut) == want)
check("completions include the true grid", want in gs.completions(cut))

bad = clues(want)
bad["across"][2]["enums"] = {"4"}
check("a contradicting clue refuses", gs.symmetric_grid(bad, cut) is None)

check("a clue list that fits two completions refuses",
      len(gs.completions(cut)) == 2 and gs.symmetric_grid({"across": [], "down": []}, cut) is None)

odd = ["#" + cut[0][1:]] + cut[1:]
check("a cell contradicting its mirror drops the placement", want not in gs.completions(odd))
print("ok")
