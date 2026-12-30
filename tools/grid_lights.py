"""The lights a grid's rows make, and a typed .grid read into those rows. Rows are light_cells' form: a string each, "#" a
block, and a bar on the cell it follows."""


def light_cells(grid):
    """The forward function: which cells does each light of this grid cover?

    Row-major scan; a cell takes the next number when it starts an across
    light (two or more cells, a block, a bar or the edge to its left) or a
    down one. reconstruct_grid exists to invert exactly this, so the numbering is
    written once, here, and its lights_from_grid is a view of it.

    A grid is a string per row, a character per cell: "#" a block, any other
    an open cell, and a barred grid's bars on the cell they follow ("r" a bar
    on its right, "b" one below it, "+" both, "." neither).

    Returns {(number, direction): [(y, x), ...]} in printed order.
    """
    rows, cols = len(grid), len(grid[0])
    # Does (y, x) run on into its right / lower neighbour?
    right = [[x + 1 < cols and row[x] not in "#r+" and row[x + 1] != "#"
              for x in range(cols)] for row in grid]
    below = [[y + 1 < rows and grid[y][x] not in "#b+" and grid[y + 1][x] != "#"
              for x in range(cols)] for y in range(rows)]
    cells, number = {}, 0
    for y in range(rows):
        for x in range(cols):
            if grid[y][x] == "#":
                continue
            across = right[y][x] and (x == 0 or not right[y][x - 1])
            down = below[y][x] and (y == 0 or not below[y - 1][x])
            if not (across or down):
                continue
            number += 1
            if across:
                run = [(y, x)]
                while right[y][run[-1][1]]:
                    run.append((y, run[-1][1] + 1))
                cells[(number, "across")] = run
            if down:
                run = [(y, x)]
                while below[run[-1][0]][x]:
                    run.append((run[-1][0] + 1, x))
                cells[(number, "down")] = run
    return cells


def alone(rows, y, x, way):
    """Whether the square is a part of one square by itself that `way`, a bar, a block or the edge on both sides of it."""
    line, at, bar = (rows[y], x, "r+") if way == "across" else ([row[x] for row in rows], y, "b+")
    return line[at] != "#" and (at == 0 or line[at - 1] in "#" + bar) and (at == len(line) - 1 or line[at] in bar or line[at + 1] == "#")


def read_grid(path):
    """The rows of a typed .grid with every margin typed, or None (file_typed_pages.barred_rows drops a black one)."""
    rows = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []
    if not rows or len({len(r) for r in rows}) != 1 or set("".join(rows)) - set("rb+.#") \
            or any(r[-1] in "r+" for r in rows) or set(rows[-1]) & set("b+"):
        return None
    return rows
