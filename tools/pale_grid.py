"""A grid whose rules are paler than trove_grid's paper line.

trove_grid.white_cells walls cells apart with ink and "not clearly paper"
(grey darker than the midpoint of Otsu's cut and the 90th percentile). The
1940-41 Gale Times pages print their cell rules in a grey as pale as the
paper's own shading: the rules fall on the paper side of that line, every
light joins its neighbours into one white patch (one patch of 165,000 pooled
pixels in a 1,050px grid), and the page was refused "only 9 white cells
found" or "too few neighbouring white cells to measure the lattice" (86 of
1940-41's pages, 1940-01-06 to 1941-07-15).

pale_read takes everything below the 90th percentile as not paper, ink and
rule alike (the image cut to black and white at that grey), and hands it to
trove_grid.read_grid: the blocks, the symmetry and the lights' checks are
read_grid's own, so a lattice that is no crossword's is still refused. It is
tried only after trove_grid's own read and the shrunk reads fail
(file_archive_org_puzzles.scaled_grid_read), so a grid read before is read
as it was.
"""
import io

import numpy as np
from PIL import Image

import trove_grid

#: The whys of trove_grid.white_cells that a paler paper line may mend.
PALE_WHYS = ("too few neighbouring white cells", "only ", "the white cells span")
#: The percentile of the page's greys that is paper's own.
PAPER_PERCENTILE = 90


def pale_whys(why):
    """Whether `why` (a read_grid refusal) is one a paler paper line may mend."""
    return bool(why) and why.startswith(PALE_WHYS) and "white cells" in why


def paper_line(gray):
    """The grey just under the page's own paper, measured: the crop's most common grey (the paper, in 4-level bins) less
    twice the spread paper noise has above that mode (the median distance of the lighter pixels from it, its noise being
    as wide below). Everything darker, a rule paler than the paper's shading included, is a wall. None when the crop
    has no spread to measure."""
    flat = gray.reshape(-1)
    counts = np.bincount(flat >> 2, minlength=64)
    mode = int(np.argmax(counts)) * 4 + 2
    above = flat[flat >= mode].astype(np.int32) - mode
    spread = float(np.median(above)) if above.size else 0.0
    if spread < 1.0:
        return None
    return float(mode) - 2.0 * spread


def between_cuts(gray):
    """The cuts halfway from the ink split's paper line (trove_grid.white_cells') to the page's own paper (the
    PAPER_PERCENTILE grey), then halfway again: rules thin and grey over clean paper (the 2000 Telegraph's weekday grid)
    are lighter than that line and darker than the paper, whose noise the paler cuts above take for walls."""
    paper = float(np.percentile(gray, PAPER_PERCENTILE))
    line = (trove_grid.otsu(gray) + paper) / 2
    out = []
    for _ in range(2):
        line = (line + paper) / 2
        out.append(line)
    return out


def cut_reads(path):
    """trove_grid.read_grid's (rows, why) of the crop at `path` cut to black and white at each paper line in turn: the
    PAPER_PERCENTILE grey, paper_line's (a page whose ink covers over a tenth of its pixels puts the percentile inside the
    print; the paper's own grey is measured from the page instead), then between_cuts'."""
    gray = np.asarray(Image.open(path).convert("L"), dtype=np.uint8)
    for line in (float(np.percentile(gray, PAPER_PERCENTILE)), paper_line(gray), *between_cuts(gray)):
        if line is None:
            continue
        flat = np.where(gray < line, 0, 255).astype(np.uint8)
        buf = io.BytesIO()
        Image.fromarray(flat).save(buf, "PNG")
        buf.seek(0)
        yield trove_grid.read_grid(buf)


def pale_read(path):
    """(rows, None) or (None, why): the first of cut_reads that reads; read_grid's own checks refuse a lattice that is no
    crossword's."""
    why = None
    for got, w in cut_reads(path):
        if got:
            return got, None
        why = why or w
    return None, why
