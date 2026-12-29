"""A count of unclued lights that the paper's preamble gets wrong, proven by its printed solution.

data/unclued_count_wrong.json, one row per puzzle id: "says" the preamble's words as printed, "true" the same words
with the real number, "solution" the id of the page the solution is printed on, "quote" what that page prints, and
"lights" every light with no clue, by the cell it starts at ("row.column.direction", from 0), with the answer the
printed solution has there. The row is taken only when those lights are exactly the grid's lights with no clue, as
many as "true" counts, each answer fills its light and the crossings agree. Anything else stays held. The preamble is filed as
printed: paper_notes tells the miscount beside it.

A preamble that gives no count at all has a row without "says" (Listener 3732). On a page whose answers go "where they
fit", "loose" gives the other lights with no clue at a number the same way, one for each such clue line: the two
together are then all the lights with none, so the count is what the whole printed solution leaves.
"""
import re

import paper_notes
import reconstruct_grid

ROWS = paper_notes.MISCOUNTS


def place(cells, way):
    return f"{cells[0][0]}.{cells[0][1]}.{way}"


def unclued_lights(row, grid):
    """The lights ("number-direction") of `grid` that `row` calls unclued."""
    return {f"{n}-{way}" for (n, way), cells in reconstruct_grid.light_cells(grid).items() if place(cells, way) in row["lights"]}


def unproven(row, grid, blank, lines=()):
    """Why `row` does not prove its count on `grid` with `blank` lights ("number-direction") without a clue of their own,
    for `lines` of which the page has clues tied to no light, or None."""
    if not (row.get("solution") and row.get("quote")) or not (count := re.match(r"\d+", row["true"])):
        return "the row quotes no printed solution"
    lights = reconstruct_grid.light_cells(grid)
    cells = {}
    for key in blank:
        number, way = key.split("-")
        lit = lights[int(number), way]
        cells[place(lit, way)] = lit
    loose = row.get("loose") or {}
    if set(loose) & set(row["lights"]) or len(loose) != len(lines):
        return f"the printed solution's loose answers are not one for each of the {len(lines)} loose clues"
    if set(cells) != {*row["lights"], *loose} or len(row["lights"]) != int(count.group()):
        return f"the printed solution's unclued answers are not the {len(cells) - len(loose)} lights with no clue"
    letters = {}
    for key, answer in {**row["lights"], **loose}.items():
        if len(answer) != len(cells[key]):
            return f"{answer} does not fill its light"
        for cell, letter in zip(cells[key], answer):
            if letters.setdefault(cell, letter) != letter:
                return f"{answer} disagrees with a crossing answer"
    return None
