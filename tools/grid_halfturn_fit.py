"""HALFTURN_FIT: a scanned blocked grid that is one cell pair off half-turn symmetry, and a clue list that lies on no grid
as read, is mended by the print's own numbers and counts, or not at all.

independent-2201 (1993-11-08): the grid picture read the cell under a smudged printed number as a block, so a ten-letter
light was nine from its half-turn partner. The clue list numbered 13-16 where that grid numbered 13-16 differently
(ftp.match: "across clue [15] names no light the grid numbers after 14"), the readers laid the clues loose by shape,
and the page was filed with its clues on the wrong lights; its id then went on the as-printed list on counts that
fitted those loose lights.

A printed grid is mostly its own half-turn, but some real ones are not: the symmetry is never proof. What proves a
cell is the clue list, whose numbers and counts are the print's own and were read apart from the picture. For each
white cell whose half-turn partner is a block (an orphan), either the partner is white (the picture dropped a cell)
or the orphan is a block (the picture invented one). Every combination of those answers, each pair either way, is
laid against the clue list as the filer lays a read grid (file_trove_puzzles.match: every kept clue names a light of the
grid, with its count). The completion stands only when exactly one lies on the clues; none or several, the grid
stays as read and its disagreement stands.
"""
import itertools

import file_trove_puzzles as ftp

#: The most completions laid against the clues (2 ** pairs): a search budget, not a threshold on the evidence. A grid
#: with more off-pairs than 2 ** 4 completions allows is not completed.
MOST_COMPLETIONS = 16


def orphans(grid):
    """The (y, x) of each open cell of `grid` (list of strings, "#" a block) whose half-turn partner is a block, in order."""
    rows, cols = len(grid), len(grid[0])
    return [(y, x) for y in range(rows) for x in range(cols)
            if grid[y][x] != "#" and grid[rows - 1 - y][cols - 1 - x] == "#"]


def completions(grid):
    """Every half-turn symmetric grid made from `grid` by turning each off-pair either way (partner open, or orphan a block)."""
    bad = orphans(grid)
    rows, cols = len(grid), len(grid[0])
    if not bad or len(bad) > MOST_COMPLETIONS.bit_length() - 1:
        return []
    out = []
    for ways in itertools.product((True, False), repeat=len(bad)):
        cells = [list(r) for r in grid]
        for (y, x), open_partner in zip(bad, ways):
            if open_partner:
                cells[rows - 1 - y][cols - 1 - x] = "."
            else:
                cells[y][x] = "#"
        out.append(["".join(r) for r in cells])
    return out


def fitted(grid, parsed):
    """(completed grid, laid clues) when exactly one half-turn completion of `grid` lies on the clue list `parsed`, else None."""
    fits = []
    for g in completions(grid):
        try:
            laid, _ = ftp.match(parsed, g)
        except Exception:
            continue
        if laid is not None:
            fits.append((g, laid))
    return fits[0] if len(fits) == 1 else None
