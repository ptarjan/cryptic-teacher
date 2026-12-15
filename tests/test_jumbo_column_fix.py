"""COLUMN_FIX of tools/gale_jumbo_read.py: text_columns finds the lists beside the grid on each side of it, and column_due
(plain script over made-up page words, no OCR)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj
import gale_listener as gl

LH = 20


def column(x, words_per_clue, lines=24, y0=100, step=24):
    """The words of a list at x: each line a clue number and `words_per_clue` words, 60 px wide a word."""
    out = []
    for i in range(lines):
        y = y0 + i * step
        out.append((x, y, x + 20, y + LH, str(i + 1)))
        out += [(x + 28 + 60 * k, y, x + 28 + 60 * k + 54, y + LH, "word") for k in range(words_per_clue)]
    return out


# a cryptic list (8 words a line, ending 10 px from the grid), the grid (its words not kept; a form's lines run under it, as on
# the Jumbo page) and a Concise's list (3 words a line) 8 px from the grid's edge: no gutter of a line height lies between either
# list and what stands under the grid, so the gutters alone cut the page in one column
grid = (612, 90, 1100, 400)
form = [(612 + 70 * k, 450 + 24 * i, 612 + 70 * k + 66, 450 + 24 * i + LH, "name") for k in range(7) for i in range(8)]
words = column(100, 8) + form + column(1108, 3)
box = (80, 80, 1400, 720)
gj.GRID_EDGE_COLUMNS = False
assert len(gj.text_columns(words, grid, box, gl)) == 1
gj.GRID_EDGE_COLUMNS = True
cols = gj.text_columns(words, grid, box, gl)
listed = [c for c in cols if gj.list_density(words, c, LH)]  # the form's lines under the grid hold no clue numbers
assert len(listed) == 2 and listed[0][2] <= grid[0] + 1 and listed[1][0] >= grid[2], (cols, grid)
dens = [gj.list_density(words, c, LH)[0] for c in listed]
assert dens[0] > 7 and dens[1] < 4, dens
# the right column alone is what concise_masks would blank (below CONCISE_WORDS where the other is above it)
assert dens[0] >= gj.CONCISE_WORDS > dens[1]
# a page with no grid edge inside the box is cut as before (one list, one column)
assert len(gj.text_columns(column(100, 7), (2000, 90, 2500, 700), (80, 80, 1400, 720), gl)) == 1

# the stamp: a row refused as the Concise's is due until it carries columnFix; other rows are not
refused = {"file": "x.pdf", "refused": gj.CONCISE_REFUSAL, "version": gj.VERSION}
assert gj.column_due(refused)
assert not gj.column_due({**refused, "columnFix": gj.COLUMN_FIX})
assert not gj.column_due({**refused, "refused": gj.NO_LISTS})
assert not gj.column_due({"file": "x.pdf", "whole": True, "version": gj.VERSION})
assert not gj.column_due({**refused, "failed": "crashed"})
assert not gj.read_done(refused) and gj.column_due(refused)
print("ok")
