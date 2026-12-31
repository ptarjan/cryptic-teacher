"""Whether a small page image (gale_docs' previews) holds a 12x12 barred grid, not a blocked one.

A blocked grid (the ordinary crossword, the Concise) keeps solid ink once half a cell is eroded off its blocks;
bars and rules leave none. The grid is a lattice box (gale_inbox.page_grids) with no such ink, or, where the cell
rules are printed dotted and the scan drops them, 13 evenly spaced lines both ways (comb).

Measured on known Sunday Times pages of 1993-2001 at gale_docs.PREVIEW_SCALE (2026-12-27): the 45 Mephisto pages
score 0.074 or more with blocks of 0.057 or less; the 19 pages of the ordinary crossword 0.031 or less, or blocks of
0.089 or more.

The Independent on Sunday's Beelzebub has cells of its own sizes (has_beelzebub). Measured at 0.22 and 0.3 of the scan
(2026-12-31): 26 of 27 of its pages of 1990-2016 score 0.18 or more (the two-page spread of 2006-12-24 about 0); pages
with sudoku grids and no barred one 0.13 or less, or blocks of 0.18 or more.
"""
import numpy as np
from PIL import Image, ImageFilter

CELLS = 12
#: The grid's cell as a share of the page's width: the Mephisto is 0.26-0.36 of the magazine's page wide.
PITCHES = (0.0205, 0.0305)
COMB_LEAST = 0.05
#: The Beelzebub's cell is 0.018 of the page's width beside its column of clues (2010), 0.036 on the tall pages of
#: 2014-16. A sudoku's page can score 0.11 at these sizes, so it asks more than the Mephisto's COMB_LEAST.
BEELZEBUB_PITCHES = (0.0165, 0.040)
BEELZEBUB_LEAST = 0.15
BLOCKS_MOST = 0.075
#: Only a magazine's page (1.2 to 1.3 times as high as wide) is combed: a broadsheet's (1.5 or more) holds enough type and
#: tables for a false one (1989-03-19), and its grids' rules are printed solid.
TALLEST = 1.45
#: A lattice box's own limit: its outline is exact, so its blocks read 0.000-0.002 barred and 0.08 or more blocked.
BOX_BLOCKS_MOST = 0.02


def blocks(ink, across):
    """The share of the boolean image `ink`, a grid `across` pixels wide, left by an erosion of half a 15x15's cell."""
    k = max(3, round(across / 15 * 0.5)) | 1
    left = Image.fromarray(ink.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(k))
    return float((np.asarray(left) > 0).mean())


def widened(lines):
    """Each line's ink or a neighbour's, the most: a rule a pixel off its place still counts."""
    return np.maximum(lines, np.maximum(np.roll(lines, 1, 0), np.roll(lines, -1, 0)))


def teeth(lines, at, on, off):
    """How much inkier the evenly spaced places `at` + `on` of `lines` are than those between (`at` + `off`), `at`
    being consecutive: the third weakest line over the third inkiest gap, so a light's letters or a dropped rule do
    not decide it."""
    wide, first, end = widened(lines), at[0], at[-1] + 1
    return (third([wide[first + k:end + k] for k in on], np.minimum, np.maximum)
            - third([lines[first + k:end + k] for k in off], np.maximum, np.minimum))


def third(layers, least, most):
    """The third least of `layers` at each place (the third most with the two functions swapped), by keeping the least
    three so far: a tenth of the time of sorting the layers at every place."""
    x, y, z = (np.full_like(layers[0], most(-np.inf, np.inf)) for _ in range(3))
    for new in layers:
        x, new = least(x, new), most(x, new)
        y, new = least(y, new), most(y, new)
        z = least(z, new)
    return z


def comb(img, pitches=PITCHES):
    """(score, blocks) of the best place on `img` for CELLS + 1 evenly spaced lines both across and down, `pitches`
    apart (shares of the page's width)."""
    gray = np.asarray(img.convert("L"), dtype=np.float32)
    h, w = gray.shape
    paper = max(float(np.percentile(gray, 90)), 1.0)
    ink = np.clip((paper - gray) / paper, 0, 1)
    rows, cols = np.zeros((h, w + 1), np.float32), np.zeros((h + 1, w), np.float32)
    np.cumsum(ink, 1, out=rows[:, 1:])
    np.cumsum(ink, 0, out=cols[1:])
    best, box = 0.0, None
    for pitch in np.arange(w * pitches[0], w * pitches[1], 0.25):
        side = round(CELLS * pitch)
        if side + 4 >= min(h, w):
            break
        on = np.round(np.arange(CELLS + 1) * pitch).astype(int)
        off = np.round((np.arange(CELLS) + 0.5) * pitch).astype(int)
        lefts, tops = np.arange(0, w - side - 1, 4), np.arange(1, h - side - 2)
        across = teeth((rows[:, lefts + side] - rows[:, lefts]) / side, tops, on, off)
        if across.max() <= best:
            continue
        for flat in np.argsort(across, axis=None)[::-1][:12]:
            i, j = np.unravel_index(flat, across.shape)
            if across[i, j] <= best:
                break
            top = tops[i]
            near = np.arange(max(1, lefts[j] - 6), min(w - side - 2, lefts[j] + 7))
            if not len(near):
                continue
            down = teeth((cols[top + side] - cols[top]) / side, near, on, off)
            score = min(across[i, j], down.max())
            if score > best:
                left = near[int(down.argmax())]
                best, box = score, (left, top, left + side, top + side)
    if box is None:
        return 0.0, 0.0
    left, top, right, foot = box
    return float(best), blocks(ink[top:foot, left:right] > 0.5, right - left)


def has_barred(img):
    """Whether the page image `img` shows a barred grid. A lattice that is not barred (the ordinary crossword's) is
    painted out before the comb, which can otherwise score on it and the type round it (1959-10-04, 1972-10-01)."""
    import gale_inbox
    import trove_grid
    img = img.convert("L")
    others = []
    for b in gale_inbox.page_grids(img):
        crop = img.crop((max(0, b[0] - 6), max(0, b[1] - 6), b[2] + 6, b[3] + 6))
        gray = np.asarray(crop)
        if trove_grid.lattice(crop):
            if blocks(gray < trove_grid.otsu(gray), crop.width) < BOX_BLOCKS_MOST:
                return True
            others.append([round(v) for v in b])
    if img.height > TALLEST * img.width:
        return False
    if others:
        img = img.copy()
        for b in others:
            img.paste(255, b)
    score, solid = comb(img)
    return score >= COMB_LEAST and solid < BLOCKS_MOST


def has_beelzebub(img):
    """Whether the page image `img` shows the Beelzebub's barred grid. By the comb alone: a lattice box with no blocks
    is a sudoku's too, and the magazine prints two beside it."""
    if img.height > TALLEST * img.width:
        return False
    score, solid = comb(img, BEELZEBUB_PITCHES)
    return score >= BEELZEBUB_LEAST and solid < BLOCKS_MOST
