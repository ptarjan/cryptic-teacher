"""A barred puzzle's black squares against its page, cell by cell.

A puzzle has no mark for a black square: the site draws black every cell of no entry, no unclued light and no printed
letter, `blank` ones aside. So each such cell is measured on the page's grid (listener_grid's lattice and ink scale):
one drawn black that the page prints white, or one in a light that the page prints black, is named by (x, y).
"""
import numpy as np

import listener_grid as lg
import puzzle_schema

#: A pixel this share of full ink is print: a tint or a shading under it is paper.
SOLID = 0.5


def drawn_black(puzzle):
    """{(row, col)} of the cells the site draws as black squares."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lit = set()
    for e in puzzle["entries"] + (puzzle.get("unclued") or []):
        if "cells" in e:
            lit |= {(c["y"], c["x"]) for c in e["cells"]}
        else:
            x, y, across = e["position"]["x"], e["position"]["y"], e["direction"] == "across"
            lit |= {((y + k * (not across)) % rows, (x + k * across) % cols) for k in range(e["length"])}
    lit |= {(c["y"], c["x"]) for c in puzzle.get("printed") or []}
    blank = puzzle.get("blank") or []
    lit |= {(y, x) for y, row in enumerate(blank) for x, ch in enumerate(row) if ch in "os"}
    return {(y, x) for y in range(rows) for x in range(cols)} - lit


def _ink(gray, lattice):
    """(ink, ys, xs): the grid's part of the page with a margin, True where printed solid, and its rules in it."""
    ys, xs = (np.asarray(a, float) for a in lattice)
    m = int(max(np.diff(ys).mean(), np.diff(xs).mean()) / 2)
    y0, x0 = max(int(ys[0]) - m, 0), max(int(xs[0]) - m, 0)
    part = gray[y0:int(ys[-1]) + m, x0:int(xs[-1]) + m]
    return lg.darkness(part) >= SOLID, ys - y0, xs - x0


def printed_black(gray, lattice):
    """{(row, col)} of the lattice's cells whose middle (read_box's) the page prints black."""
    ink, ys, xs = _ink(gray, lattice)
    out = set()
    for r in range(len(ys) - 1):
        for c in range(len(xs) - 1):
            h, w = ys[r + 1] - ys[r], xs[c + 1] - xs[c]
            mid = ink[int(ys[r] + 0.2 * h):int(ys[r + 1] - 0.2 * h), int(xs[c] + 0.2 * w):int(xs[c + 1] - 0.2 * w)]
            if mid.size and mid.mean() >= lg.BLOCK_INK:
                out.add((r, c))
    return out


def left_out(gray, lattice):
    """{(row, col)} of the border cells with an outer side the page draws no line on: no square of the grid."""
    ink, ys, xs = _ink(gray, lattice)
    nr, nc = len(ys) - 1, len(xs) - 1

    def bare(at, lo, hi, axis):
        reach, pad = max(int(0.15 * (hi - lo)), 2), 0.25 * (hi - lo)
        a, b = max(int(at) - reach, 0), int(at) + reach + 1
        along = slice(int(lo + pad), int(hi - pad))
        band = ink[a:b, along] if axis == 0 else ink[along, a:b].T
        return band.size and band.any(0).mean() < 0.5

    out = set()
    for r in range(nr):
        for c in range(nc):
            sides = [(r == 0, ys[0], xs[c], xs[c + 1], 0), (r == nr - 1, ys[-1], xs[c], xs[c + 1], 0),
                     (c == 0, xs[0], ys[r], ys[r + 1], 1), (c == nc - 1, xs[-1], ys[r], ys[r + 1], 1)]
            if any(edge and bare(at, lo, hi, axis) for edge, at, lo, hi, axis in sides):
                out.add((r, c))
    return out


def differences(puzzle, gray, lattice, read=None):
    """(printed black but open, drawn black but printed white), each a sorted [(x, y)], or None where the lattice is
    not of the puzzle's size. `read`: the grid reader's rows, whose "#" (a cell off a shaped grid, a figure) is no
    white square. A square the puzzle marks as shaded (two readers' rows) may print as dark as a black one: Listener
    3461's stipple does, and lights run through it."""
    size = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"]
    if (len(lattice[0]) - 1, len(lattice[1]) - 1) != size:
        return None
    ours, page = drawn_black(puzzle), printed_black(gray, lattice)
    white = ours - page - left_out(gray, lattice)
    if read:
        white = {(r, c) for r, c in white if read[r][c] != "#"}
    shaded = {(m["y"], m["x"]) for m in puzzle.get("marked") or [] if m.get("shaded")}
    return sorted((c, r) for r, c in page - ours - shaded), sorted((c, r) for r, c in white)


def bars_alike(puzzle, read):
    """Whether the grid reader's rows have the puzzle's bars in 9 cells in 10: else another grid, or a lattice astray.
    For a reader that gives no numbers to know the grid by (numbered_alike)."""
    pairs = [(a, b) for p, q in zip(puzzle.get("bars") or [], read) for a, b in zip(p, q)]
    return 10 * sum(a.replace("#", ".") == b.replace("#", ".") for a, b in pairs) >= 9 * len(pairs)


def enclosed(puzzle):
    """{(row, col)} of the cells with a bar or the grid's edge on every side: no light can hold one."""
    bars = puzzle["bars"]
    shut = lambda r, c, s: r < 0 or c < 0 or s == "r" and c == len(bars[r]) - 1 or s == "b" and r == len(bars) - 1 \
        or bars[r][c] in (s, "+")
    return {(r, c) for r, row in enumerate(bars) for c in range(len(row))
            if shut(r, c, "r") and shut(r, c, "b") and shut(r, c - 1, "r") and shut(r - 1, c, "b")}


def why_held(puzzle, views):
    """Why `puzzle` may not be filed over its black squares, or None. `views`: (gray, lattice, read rows) of each grid
    found on its pages; the one that differs least is its own (a page may hold another puzzle's grid of its size). A
    grid differing on more than a quarter of the cells is another puzzle's and judges nothing.

    Where all that differs is enclosed() cells the page prints white, they are written into puzzle["blank"] (drawn
    white) and nothing is held."""
    if not puzzle.get("bars"):
        return None
    most = puzzle["dimensions"]["cols"] * puzzle["dimensions"]["rows"] // 4
    found = [d for gray, lattice, read in views
             if (d := differences(puzzle, gray, lattice, read)) is not None and len(d[0]) + len(d[1]) <= most]
    if not found:
        return None
    shut, white = min(found, key=lambda d: len(d[0]) + len(d[1]))
    if white and not shut and {(y, x) for x, y in white} <= enclosed(puzzle):
        rows, cols = puzzle["dimensions"]["rows"], puzzle["dimensions"]["cols"]
        had = puzzle.get("blank") or ["." * cols] * rows
        puzzle["blank"] = ["".join("o" if (x, y) in white else had[y][x] for x in range(cols)) for y in range(rows)]
        ordered = puzzle_schema.order(puzzle)
        puzzle.clear()
        puzzle.update(ordered)
        return None
    said = [f"the page prints black, the puzzle has open, (x, y) {shut}"] if shut else []
    said += [f"the puzzle draws black, the page prints white, (x, y) {white}"] if white else []
    return f"held: black squares: {'; '.join(said)}" if said else None


def numbered_alike(puzzle, printed):
    """Whether the numbers read off a grid (fit's [(row, col, number)]) are the puzzle's, four in five of them."""
    at = {(e["position"]["y"], e["position"]["x"]): e["number"] for e in puzzle["entries"] if "position" in e}
    return bool(printed) and 5 * sum(at.get((r, c)) == n for r, c, n in printed) >= 4 * len(printed)


def views_of(puzzle, pages):
    """why_held's views of `pages` [(saved file, its page_grids)]: each unfilled grid numbered as `puzzle` is, with its
    page's picture."""
    import gale_inbox as gi
    for path, grids in pages:
        usable = [g["grid"] for g in grids if g["fit"] and g["grid"].get("lattice")
                  and numbered_alike(puzzle, g["fit"].get("printed"))]
        if not usable:
            continue
        images = gi.images(path)
        for grid in usable:
            gray = np.asarray(images[grid.get("page", 0)][0].convert("L"), dtype=np.uint8)
            yield gray, grid["lattice"], grid["rows"]
