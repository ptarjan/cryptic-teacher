"""RING_TOP_RISE: ring_top_rise lifts a clue block's window top to the row under the first white gap over it (taller than any white run
inside the block's first lines) when print stands between that gap and the top (first lines of columns the top ran through); it keeps
the top when the row at the top is already over the print, when no taller gap is in reach, or with no line height. Hand-drawn pages."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from PIL import Image, ImageDraw
import file_archive_org_puzzles as fa

LINE = 22
edges = [20, 220, 420, 580]


def page(block_from, ad_from=None):
    """A 600 x 900 white page: clue lines (12 px of ink, 22 px pitch, three columns) from y `block_from` to the foot, and from `ad_from`
    to `block_from` - 48 more lines of the same pitch (an advertisement standing over a 48 px gap) when given."""
    img = Image.new("L", (600, 900), 255)
    dr = ImageDraw.Draw(img)

    def lines(y0, y1):
        y = y0
        while y < y1:
            for x in (30, 230, 430):
                dr.rectangle((x, y, x + 150, y + 11), fill=0)
            y += LINE
    lines(block_from, 880)
    if ad_from is not None:
        lines(ad_from, block_from - 48)
    return img


img = page(420, 300)
# The top 430 runs through the first line of the block (rows 420-431): it rises to row 420, under the 48 px gap over the block, not into the ad.
assert fa.ring_top_rise(img, edges, 430, LINE) == 420
# The top 412 stands in the gap: print is not between it and the gap, so the top stays.
assert fa.ring_top_rise(img, edges, 412, LINE) == 412
# The top 442 (the leading under the first line): the first line stands over it, the top rises to 420.
assert fa.ring_top_rise(img, edges, 442, LINE) == 420
# No gap taller than the block's own leading within reach (an ad's lines at the same pitch right over the block): kept.
assert fa.ring_top_rise(page(420, 100).crop((0, 0, 600, 900)), edges, 430, LINE) == 420
tight = Image.new("L", (600, 900), 255)
d = ImageDraw.Draw(tight)
for y in range(300, 880, LINE):
    for x in (30, 230, 430):
        d.rectangle((x, y, x + 150, y + 11), fill=0)
assert fa.ring_top_rise(tight, edges, 430, LINE) == 430
# A page with white above the block only: nothing between, kept. A zero line height or an empty width: kept.
assert fa.ring_top_rise(page(420), edges, 430, LINE) == 420
assert fa.ring_top_rise(page(420), edges, 412, LINE) == 412
assert fa.ring_top_rise(img, edges, 430, 0) == 430
assert fa.ring_top_rise(img, [20, 20], 430, LINE) == 430
print("ok")
