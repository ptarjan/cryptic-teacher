#!/usr/bin/env python3
"""GRID_GROW: a grid crop cut short of its frame is cut again wider.

A grid picture whose lattice measured "the white cells span 14 rows and 14 columns" (or 15 rows and 14 columns, 13 and 14 ...)
is a crossword with its last row or column outside the crop: the box that located the grid on the page stopped a cell short (the
Times 2004-11 grids, the Telegraph 2000s: the crop shows no frame line on its right and foot, its last numbers "9, 10" cut).
Every crossword's side is one of trove_grid.SIZES, so the lattice says how many cells are missing on each axis, and the cell
pitch (the crop's width over its measured columns) says how far. The missing cells lie on one side or the other of the crop:
each way is cut from the page and read, and the grid stands only when exactly ONE way reads as a grid of a size (the crossword
conventions and the half-turn symmetry trove_grid checks reject a margin read as cells). Nothing that read is touched.

    grow(img, box, why, read)  ->  (box, grid) or None
"""
import io
import re

#: trove_grid's other short-frame reason: a lattice of n cells a side measured, but the frame is less than n cells wide or high.
LARGER = re.compile(r"a (\d+)x\1 lattice at (\d+)px a cell is larger than the (\d+)x(\d+)px frame")
SPAN = re.compile(r"the white cells span (\d+) rows and (\d+) columns")
#: Most cells an axis may lack: past it the lattice is some other print, not a crop an edge short.
MOST_MISSING = 2
#: The margin round the box, as file_archive_org_puzzles cuts its grid crops.
MARGIN = 6


def missing(count, sizes):
    """How many cells a lattice of `count` lines lacks to be a size of `sizes`, 0 when it is one, None past MOST_MISSING."""
    if count in sizes:
        return 0
    gap = min((s - count for s in sizes if s > count), default=None)
    return gap if gap is not None and gap <= MOST_MISSING else None


def boxes(box, why, sizes, limit=None):
    """The boxes `box` may be cut again as, from the lattice reason `why`: [] when it is no span reason, or no axis lacks cells.
    Each axis that lacks cells grows on its low side or its high side; the boxes are every combination."""
    lm = LARGER.fullmatch(str(why or ""))
    if lm:
        return _larger(box, int(lm[1]), int(lm[2]), int(lm[3]), int(lm[4]), sizes, limit)
    m = SPAN.fullmatch(str(why or ""))
    if not m:
        return []
    rows, cols = int(m[1]), int(m[2])
    if rows == cols and rows in sizes:
        return []
    x0, y0, x1, y1 = box
    px, py = (x1 - x0) / cols, (y1 - y0) / rows
    out = []
    # The side the lattice is a part of: each size at or over both counts that lacks at most MOST_MISSING cells either way,
    # the grid's cells missing on the low or the high side of each axis that lacks any. A square lattice of a size lacks none.
    for side in sizes:
        need_y, need_x = side - rows, side - cols
        if side < max(rows, cols) or max(need_x, need_y) > MOST_MISSING or not (need_x or need_y):
            continue
        xs = [(x0, x1)] if not need_x else [(x0 - round(px * need_x), x1), (x0, x1 + round(px * need_x))]
        ys = [(y0, y1)] if not need_y else [(y0 - round(py * need_y), y1), (y0, y1 + round(py * need_y))]
        out += [(a, c, b, d) for a, b in xs for c, d in ys]
    if limit is not None:
        out = [(max(0, a), max(0, c), min(limit[0], b), min(limit[1], d)) for a, c, b, d in out]
        out = [b for b in out if b != tuple(box) and b[2] > b[0] and b[3] > b[1]]
    return list(dict.fromkeys(out))


def _cuts(lo, hi, extra, ok):
    """The (lo, hi) spans an axis grows to by `extra` pixels: low side or high side, or as it is."""
    return [(lo, hi)] if not ok else [(lo - extra, hi), (lo, hi + extra)]


def _larger(box, n, cell, w, h, sizes, limit):
    """boxes() for "a nxn lattice at `cell`px a cell is larger than the wxh px frame": an axis whose frame holds less than n cells
    (by over half a cell) lacks the rest, on its low or its high side."""
    if n not in sizes or cell <= 0:
        return []
    ex, ey = n * cell - w, n * cell - h
    ok_x, ok_y = ex > cell / 2, ey > cell / 2
    if not (ok_x or ok_y) or max(ex, ey) > MOST_MISSING * cell:
        return []
    x0, y0, x1, y1 = box
    out = [(a, c, b, d) for a, b in _cuts(x0, x1, round(max(ex, 0)), ok_x) for c, d in _cuts(y0, y1, round(max(ey, 0)), ok_y)]
    if limit is not None:
        out = [(max(0, a), max(0, c), min(limit[0], b), min(limit[1], d)) for a, c, b, d in out]
        out = [b for b in out if b != tuple(box) and b[2] > b[0] and b[3] > b[1]]
    return list(dict.fromkeys(out))


def grow(img, box, why, read, sizes):
    """(box, grid, png bytes) of the one way of cutting `box` of page `img` wider that `read` (a crop's file or buffer -> (grid, why))
    reads as a grid, or None: none read, or several read to different grids (the clue list's evidence then, not ours)."""
    found = []
    for b in boxes(box, why, sizes, limit=(img.width, img.height)):
        buf = io.BytesIO()
        img.crop((b[0] - MARGIN, b[1] - MARGIN, b[2] + MARGIN, b[3] + MARGIN)).save(buf, "PNG")
        buf.seek(0)
        try:
            grid, _ = read(buf)
        except Exception:
            continue
        if grid:
            found.append((b, grid, buf.getvalue()))
    return found[0] if found and all(f[1] == found[0][1] for f in found) else None


def sizes():
    """The sides a grown crop may be: trove_grid.SIZES and the barred 12 (ios_barred.CELLS)."""
    import ios_barred
    import trove_grid
    return tuple(sorted({*trove_grid.SIZES, ios_barred.CELLS}))


def read(source):
    """(grid, why) of a crop's file or buffer: trove_grid's read, else the Independent on Sunday's barred 12x12 (ios_barred),
    which reads only a grid with no block whose bars lie half-turn symmetric."""
    import ios_barred
    import trove_grid
    got = trove_grid.read_grid(source)
    if got[0]:
        return got
    if hasattr(source, "seek"):
        source.seek(0)
    barred = ios_barred.read_crop(source)
    return barred if barred[0] else got
