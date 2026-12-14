"""closed_under_clues: the grid-shaped ink found with the page's gaps closed (CLOSED_GAP) that lies under a clues-above title within
CLUES_ABOVE_SPAN's reach is the grid, the one under the title's left edge first; a blank page has none."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from PIL import Image
import file_archive_org_puzzles as fa

assert fa.closed_under_clues(Image.new("L", (800, 1000), 255), (100, 100, 300, 130)) is None

img = Image.new("L", (fa.SCAN_WIDTH, 100), 255)
title = (3000, 1000, 3300, 1030)
asked = []
quick = (2000, 1500, 2700, 2200)       # left of the title's reach (reach 800 px at SCAN_WIDTH): the Quick's grid
grid = (3100, 1400, 3900, 2200)        # under the title's left part
above = (3100, 500, 3900, 900)         # over the title: not under it
far = (3100, 1000 + fa.CLUES_ABOVE_SPAN[1] + 50, 3900, 3800)  # beyond the span
real_grids_on, real_shaped = fa.grids_on, fa.shaped_on
try:
    def fake(page, step=2, shaped=None, close=0):
        asked.append(close)
        return [quick, above, far, grid]
    fa.grids_on = fake
    assert fa.closed_under_clues(img, title) == grid
    assert asked == [fa.CLOSED_GAP], asked
    fa.grids_on = lambda page, step=2, shaped=None, close=0: [quick, above, far]
    assert fa.closed_under_clues(img, title) is None
finally:
    fa.grids_on, fa.shaped_on = real_grids_on, real_shaped
print("ok")
