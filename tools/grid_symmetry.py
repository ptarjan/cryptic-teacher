"""GRID_SYMMETRY: a grid whose picture was read a row or column short ("the white cells span 14 rows and 15 columns") is
completed by the print's 180-degree symmetry.

trove_grid.read_grid keeps the cell pattern it read (its `partial`) when the white cells do not span a square of the papers'
usual sizes. A printed blocked grid is its own half-turn, so the cell a missing edge row or column holds is the rotated
opposite cell. For each way of placing the pattern in a square of trove_grid.SIZES (at most MOST_MISSING lines short on
each axis, the missing lines at either edge), the square is completed by the symmetry (a corner cell and its mirror both
missing is a light); a placement is dropped when a cell that was read contradicts its own mirror, when more than 2*MOST_MISSING^2
cells have neither, or when the completed blocks are no
crossword's (trove_grid.unchecked). Each completion is then laid against the page's clue list as the filer lays a read grid
(file_trove_puzzles.match: every clue the readers kept must name a light of the grid, with its count); the grid stands only
when exactly one completion agrees, a list short of numbers agreeing as long as no printed clue contradicts the grid."""
import trove_grid
import file_trove_puzzles as ftp

#: MOST_MISSING: the most rows (or columns) a lattice may lack and still be completed.
MOST_MISSING = 2


def completions(partial, sizes=trove_grid.SIZES, most=MOST_MISSING):
    """Every distinct square grid (list of strings) the pattern `partial` (rows of "#" and ".") completes to by half-turn
    symmetry, over every size of `sizes` and every place in it."""
    rows, cols = len(partial), len(partial[0])
    out = []
    for size in sizes:
        if size < max(rows, cols) or size - rows > most or size - cols > most:
            continue
        for top in range(size - rows + 1):
            for left in range(size - cols + 1):
                known = {(top + r, left + c): partial[r][c] for r in range(rows) for c in range(cols)}
                grid, bad, blind = [], False, 0
                for r in range(size):
                    line = ""
                    for c in range(size):
                        here = known.get((r, c))
                        mirror = known.get((size - 1 - r, size - 1 - c))
                        if here is not None and mirror is not None and here != mirror:
                            bad = True
                            break
                        cell = here if here is not None else mirror
                        if cell is None:
                            # Neither the cell nor its mirror was read (a corner a missing row and column share): a light.
                            cell, blind = ".", blind + 1
                        line += cell
                    if bad:
                        break
                    grid.append(line)
                if not bad and blind <= 2 * most * most and not trove_grid.unchecked(grid) and grid not in out:
                    out.append(grid)
    return out


def symmetric_grid(parsed, partial):
    """The one completion of `partial` the clue list `parsed` agrees with (ftp.match lays it with no disagreement), else None."""
    if not partial or not parsed:
        return None
    fits = []
    for grid in completions(partial):
        try:
            laid, _ = ftp.match(parsed, grid)
        except Exception:
            continue
        if laid is not None:
            fits.append(grid)
    return fits[0] if len(fits) == 1 else None


def read_partial(path):
    """The cell pattern of the lattice at `path` when its white cells span a short square, else None."""
    got = []
    try:
        trove_grid.read_grid(path, partial=got)
    except Exception:
        return None
    return got[0] if got else None
