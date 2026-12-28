"""A printed letter count that disagrees with the grid's light sends the filer looking for a better grid.

telegraph-10933 (1961-01-16): two white squares read black cut four lights short. Its readers printed "18 Different
frogmen note (7)" over a 6-cell light; the grid stood because nearly every other clue lay on it, the clue was filed
with no count and the lights below were renumbered under the wrong clues. One disagreeing count is more often the
paper's miscount or a misread digit on a right grid, so it refuses nothing: the grid read gives way only to the one
grid on which every printed count and number fits (the clue list's rebuilt grid, or the grid with one square and its
half-turn partner flipped). With none, or several, the grid read stands. A count is set aside only where a recorded
misprint covers it (source_rows.PRINTED_COUNT_WRONG).
"""
import itertools
import re

import reconstruct_grid as rg


def total(count):
    """The letters a count totals ("5,3" 8, "2-4" 6)."""
    return sum(map(int, re.findall(r"\d+", str(count))))


def lengths_of(grid):
    return {f"{n}-{way}": len(cells) for (n, way), cells in rg.light_cells(grid).items()}


def numbered(groups):
    """(readings, tails) of the clue lists in `groups`, each a list of (reading, parsed), as loose_lists gives them:
    (light, [counts]) for each clue numbered for one light, and {head number: the lights whose clue only points at it}."""
    readings, tails = [], {}
    for _, parsed in itertools.chain.from_iterable(groups):
        for way in ("across", "down"):
            for clue in parsed[way]:
                for n in clue["tokens"][0]:
                    if clue["see"] is not None:
                        tails.setdefault(clue["see"], set()).add(f"{n}-{way}")
                    elif len(clue["tokens"]) == 1 and len(clue["tokens"][0]) == 1:
                        readings.append((f"{n}-{way}", clue["enums"]))
    return readings, tails


def contradicted(readings, lengths, tails=None, recorded=lambda lid, count: False):
    """{light: [counts]} of the lights every printed count disagrees with.

    `readings` and `tails` as numbered() gives them; `lengths`: {light: cells} of the grid. A linked count may also
    hold the cells of the lights that point at its clue. A light is not contradicted when any reading's count fills
    it, or `recorded` says one of them is the paper's own misprint."""
    seen = {}
    for lid, counts in readings:
        if lid in lengths:
            seen.setdefault(lid, []).extend(str(c) for c in counts)
    out = {}
    for lid, counts in seen.items():
        fills = {lengths[lid]}
        for tail in (tails or {}).get(int(lid.split("-")[0]), ()):
            if tail != lid:
                fills |= {f + lengths.get(tail, 0) for f in fills}
        if counts and not any(total(c) in fills or recorded(lid, c) for c in counts):
            out[lid] = sorted(set(counts))
    return out


def flips(grid):
    """Each grid that is `grid` with one square and its half-turn partner flipped, still a crossword's."""
    rows, cols = len(grid), len(grid[0])
    for at in range((rows * cols + 1) // 2):
        cells = [list(row) for row in grid]
        y, x = divmod(at, cols)
        for cy, cx in {(y, x), (rows - 1 - y, cols - 1 - x)}:
            cells[cy][cx] = "." if cells[cy][cx] == "#" else "#"
        flipped = ["".join(row) for row in cells]
        if not rg.conventions_broken(flipped, symmetry=False):
            yield flipped


def better_grid(grid, readings, tails=None, recorded=lambda lid, count: False, rebuilt=lambda: None):
    """(against, better): contradicted() of `grid`, and when that is not empty the one grid on which every printed
    count fits, each light a counted clue is numbered for (on it or on `grid`) being one of its lights: among flips()
    and `rebuilt()`, the clue list's own grid. None when no grid or several do."""
    grid = list(grid)
    was = lengths_of(grid)
    against = contradicted(readings, was, tails, recorded)
    if not against:
        return against, None

    def fits(other):
        now = lengths_of(other)
        return not contradicted(readings, now, tails, recorded) \
            and all(lid in now for lid, counts in readings if counts and lid in was)

    own = rebuilt()
    found = {tuple(g) for g in [*flips(grid), *([list(own)] if own else [])] if fits(g)}
    return against, list(found.pop()) if len(found) == 1 else None
