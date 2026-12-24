#!/usr/bin/env python3
"""The distinct blocked grids already on file, looked up by a clue list's lengths.

    python3 tools/known_grids.py build         # rewrite tools/data/known_grids/ (reads every puzzle: CI only)
    python3 tools/known_grids.py lookup ID...  # the grid a clues-only puzzle's lengths name

A paper prints its puzzles in a stock of grids it uses again and again, so a clue
list whose grid was never read is usually printed in a grid another puzzle holds.
The lengths of its across lights in order, and of its down lights in order, name
that grid.

A match is a lead and not a proof: a grid not on file can print the same lengths.
It is shown to the solver (tools/solve_packet.py) and tried first by
tools/clues_only.py derive_grid, which takes it only when every crossing of the
answers agrees in it. Every distinct grid is kept, so lengths two grids share are
seen as several and name neither.

One file per board size, one grid a line, in hex: the cells row by row, a letter 1
and a block 0, the first half and the centre alone when the grid is the same upside
down. .github/workflows/nightly-smoke.yml rebuilds them.
"""
import functools
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
DIR = TOOLS / "data" / "known_grids"


def encode(grid):
    """`grid` (rows, "#" a block) as its line of the library."""
    bits = "".join("0" if c == "#" else "1" for row in grid for c in row)
    if bits == bits[::-1]:
        bits = bits[:(len(bits) + 1) // 2]
    return f"{int('1' + bits, 2):x}"   # the leading 1 keeps the count of the cells


def decode(line, cols, rows):
    bits = f"{int(line, 16):b}"[1:]
    size = cols * rows
    if len(bits) != size:
        bits += bits[:size // 2][::-1]
    cells = bits.replace("1", ".").replace("0", "#")
    return tuple(cells[y * cols:(y + 1) * cols] for y in range(rows))


def lengths_of(grid):
    """(across lengths, down lengths) of a blocked grid's lights, each in the order a clue list prints them."""
    across = tuple(len(run) for row in grid for run in row.split("#") if len(run) > 1)
    down = []
    for x, column in enumerate(zip(*grid)):
        y = 0
        for run in "".join(column).split("#"):
            if len(run) > 1:
                down.append((y, x, len(run)))
            y += len(run) + 1
    return across, tuple(n for _, _, n in sorted(down))


def grid_row(path):
    """[[cols, rows, line]] for one puzzle file's grid, [] when it has none to lend: a barred grid,
    or entries its own grid does not print. Kept per file by tools/row_cache.py."""
    from reconstruct_grid import grid_of, lights_of
    puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
    dims = puzzle.get("dimensions")
    if not dims or not puzzle.get("entries") or puzzle.get("bars"):
        return []
    grid = ["".join("#" if c == "#" else "." for c in row) for row in grid_of(puzzle)]
    held = lights_of(puzzle, numbered=False)
    if lengths_of(grid) != (tuple(held["across"]), tuple(held["down"])):
        return []
    return [[dims["cols"], dims["rows"], encode(grid)]]


def build(out=DIR):
    """Rewrite the library from every filed puzzle: {size: how many grids}."""
    import row_cache
    from puzzle_paths import puzzle_files
    sizes = {}
    for rows in row_cache.cached_map("known_grids", grid_row, puzzle_files()):
        for cols, high, line in rows:
            sizes.setdefault(f"{cols}x{high}", set()).add(line)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.txt"):
        if old.stem not in sizes:
            old.unlink()
    for size, lines in sizes.items():
        (out / f"{size}.txt").write_text("".join(f"{line}\n" for line in sorted(lines)))
    return {size: len(lines) for size, lines in sorted(sizes.items())}


@functools.lru_cache(maxsize=4)
def _library(cols, rows, root):
    """{(across lengths, down lengths): [grids]} of one board size."""
    try:
        lines = (Path(root) / f"{cols}x{rows}.txt").read_text().split()
    except FileNotFoundError:
        return {}
    out = {}
    for line in lines:
        grid = decode(line, cols, rows)
        out.setdefault(lengths_of(grid), []).append(grid)
    return out


def matches(across, down, cols=15, rows=15):
    """Every known grid that prints these lengths. A length the page lost is None and may be any."""
    library = _library(cols, rows, str(DIR))
    across, down = tuple(across), tuple(down)
    if None not in across + down:
        return list(library.get((across, down), ()))
    asked = across + down
    return [grid for (a, d), grids in library.items() if len(a) == len(across) and len(d) == len(down)
            and all(want in (None, got) for want, got in zip(asked, a + d)) for grid in grids]


def for_record(record):
    """The one known grid (rows) a clues-only `record`'s lengths name, or None: none does, or several."""
    clues = record.get("clues") or {}
    if "across" not in clues or "down" not in clues:
        return None   # a jigsaw: its clues are in no light order
    dims = record["dimensions"]
    found = matches([light.get("length") for light in clues["across"]],
                    [light.get("length") for light in clues["down"]], dims["cols"], dims["rows"])
    return found[0] if len(found) == 1 else None


def crossings(grid):
    """[(across index, letter, down index, letter)] of a grid's crossing cells, all from 0, an index being the
    light's place in its direction's clue list."""
    from reconstruct_grid import light_cells
    cells = light_cells(grid)
    order = {d: sorted(k for k in cells if k[1] == d) for d in ("across", "down")}
    at = {cell: (i, k) for i, key in enumerate(order["across"]) for k, cell in enumerate(cells[key])}
    return [(*at[cell], j, k) for j, key in enumerate(order["down"])
            for k, cell in enumerate(cells[key]) if cell in at]


def clashes(grid, answers):
    """The crossings() where `answers` ({"across": [words], "down": [words]}, letters alone, in clue order) disagree:
    [] when they all cross in `grid`. None when a word is not its light's length, or one is missing."""
    lengths = dict(zip(("across", "down"), lengths_of(grid)))
    if any([len(w or "") for w in answers.get(d) or []] != list(lengths[d]) for d in lengths):
        return None
    return [c for c in crossings(grid) if answers["across"][c[0]][c[1]] != answers["down"][c[2]][c[3]]]


def main(argv):
    if argv == ["build"]:
        print("known grids: " + ", ".join(f"{size} {n}" for size, n in build().items()))
        return 0
    if argv[:1] == ["lookup"] and len(argv) > 1:
        import clues_only
        for pid in argv[1:]:
            record = clues_only.read(pid)
            grid = for_record(record) if record else None
            print(f"{pid}: " + ("no one known grid" if grid is None else "\n  " + "\n  ".join(grid)))
        return 0
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
