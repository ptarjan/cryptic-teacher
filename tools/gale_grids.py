"""Whether a Gale page preview shows the unsolved grid of one puzzle, told by its size in cells.

gale_inbox.has_lattice answers "is there a crossword here", which is not enough for a puzzle printed among other
grids: the Times' puzzle pages carry Times Two, the Listener and last week's Jumbo solution, and the Jumbo's own
grid is wider than any size has_lattice searches first. So a preview is read for a square grid of the puzzle's own
number of cells, its white cells empty.
"""
import io

import numpy as np
from PIL import Image

#: The Times Jumbo cryptic: 27 cells a side to 2003, 23 from 2004 or 2005.
JUMBO_SIDES = (23, 27)
#: The Independent on Sunday's Prize Crossword.
PRIZE_SIDES = (15,)
#: The narrowest grid looked for, as a share of the page's width: the Jumbo's is 0.38-0.58 of it, the Prize's 0.15
#: (on a double-page spread) to 0.30.
JUMBO_LEAST, PRIZE_LEAST = 0.28, 0.12
#: A cell is inked when more than this share of its middle is, and a grid is a printed solution, not a puzzle, when
#: more than FILLED of its white cells are (a blank one 0.00-0.09, a solution 0.82).
INKED, FILLED = 0.08, 0.4


def cells(crop):
    """(across, down, share of white cells with ink in their middle) of the lattice in `crop`, a crop round one
    patch of ink, or None when none shows."""
    import trove_grid
    gray = crop.convert("L")
    if gray.width > trove_grid.LATTICE_WIDTH:
        width = trove_grid.LATTICE_WIDTH
        gray = gray.resize((width, max(1, round(gray.height * width / gray.width))), Image.LANCZOS)
    gray = np.asarray(gray, dtype=np.uint8)
    best, most = None, 0
    for mend in (False, True):
        got, _ = trove_grid.white_cells(gray, mend)
        if not got or len(got[5]) <= most:
            continue
        ink, _, box, _, step, patches, side, across, down = got
        most = len(patches)
        pitch_x, pitch_y = np.median([d[1] for d in across]), np.median([d[0] for d in down])
        cols = max(trove_grid.steps([c[2] / pitch_x for c in patches])) + 1
        rows = max(trove_grid.steps([c[1] / pitch_y for c in patches])) + 1
        half = max(2, int(side * step * 0.18))
        inked = []
        for patch in patches:
            y, x = int(box[1] + patch[1] * step), int(box[0] + patch[2] * step)
            middle = ink[max(0, y - half):y + half + 1, max(0, x - half):x + half + 1]
            if middle.size:
                inked.append(middle.mean() > INKED)
        best = (int(cols), int(rows), float(np.mean(inked)))
    return best


def blank_grid(img, sides, least):
    """Whether the page image `img` holds an empty square grid `sides` cells a side, at least `least` of the
    page's width wide."""
    import fa_page
    import file_archive_org_puzzles as fa
    img = img.convert("L")

    def shaped(b):
        return b is not None and fa_page.squared(b[2] - b[0], b[3] - b[1]) and b[2] - b[0] >= least * img.width

    for close in (0, 3):  # 3: a grid whose rules the scan broke is no one patch of ink as it is
        for b in fa.grids_on(img, shaped=shaped, close=close):
            read = cells(img.crop((max(0, b[0] - 6), max(0, b[1] - 6), b[2] + 6, b[3] + 6)))
            if read and read[0] == read[1] and read[0] in sides and read[2] <= FILLED:
                return True
    return False


def jumbo(jpeg):
    """Whether the page preview `jpeg` shows an unsolved Times Jumbo grid."""
    return blank_grid(Image.open(io.BytesIO(jpeg)), JUMBO_SIDES, JUMBO_LEAST)


def prize(jpeg):
    """Whether the page preview `jpeg` shows the unsolved grid of the Independent on Sunday's Prize Crossword."""
    return blank_grid(Image.open(io.BytesIO(jpeg)), PRIZE_SIDES, PRIZE_LEAST)
