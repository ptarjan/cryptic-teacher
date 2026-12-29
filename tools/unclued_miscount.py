"""A count of unclued lights that the paper's preamble gets wrong, proven by its printed solution.

data/unclued_count_wrong.json, one row per puzzle id: "says" the preamble's words as printed, "true" the same words
with the real number, "solution" the id of the page the solution is printed on, "quote" what that page prints, and
"lights" every light with no clue, by the cell it starts at ("row.column.direction", from 0), with the answer the
printed solution has there. The row is taken only when those lights are exactly the grid's lights with no clue, as
many as "true" counts, each answer fills its light and the crossings agree. Anything else stays held.
"""
import json
import re
from pathlib import Path

import reconstruct_grid

ROWS = json.loads((Path(__file__).parent / "data" / "unclued_count_wrong.json").read_text(encoding="utf-8"))


def mended(row, text):
    """A preamble with the row's miscounted words put right, for the checks alone."""
    return text.replace(row["says"], row["true"]) if text else text


def unproven(row, grid, blank):
    """Why `row` does not prove its count on `grid` with `blank` lights ("number-direction") unclued, or None."""
    if not (row.get("solution") and row.get("quote")) or not (count := re.match(r"\d+", row["true"])):
        return "the row quotes no printed solution"
    lights = reconstruct_grid.light_cells(grid)
    cells = {}
    for key in blank:
        number, way = key.split("-")
        lit = lights[int(number), way]
        cells[f"{lit[0][0]}.{lit[0][1]}.{way}"] = lit
    if set(cells) != set(row["lights"]) or len(cells) != int(count.group()):
        return f"the printed solution's unclued answers are not the {len(cells)} lights with no clue"
    letters = {}
    for key, answer in row["lights"].items():
        if len(answer) != len(cells[key]):
            return f"{answer} does not fill its light"
        for cell, letter in zip(cells[key], answer):
            if letters.setdefault(cell, letter) != letter:
                return f"{answer} disagrees with a crossing answer"
    return None


def noted(row, preamble):
    """The preamble as filed: as printed, then the miscount in brackets."""
    return f"{preamble} [The paper prints “{row['says']}”; its printed solution has {row['true']}.]"
