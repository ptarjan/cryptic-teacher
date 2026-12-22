"""apart_blocks: a 15x15 grid with a 13x13 one printed a few pixels under it is one patch to lattice_blocks, no square; apart_blocks
takes the 15x15 alone. cited_apart_stale is False for a row with no scan, one stamped CITED_APART and one with a puzzle."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
from PIL import Image, ImageDraw
import file_archive_org_puzzles as fa


def grid(draw, x0, y0, n, cell=48):
    for r in range(n):
        for c in range(n):
            box = (x0 + c * cell, y0 + r * cell, x0 + (c + 1) * cell, y0 + (r + 1) * cell)
            draw.rectangle(box, fill=0 if r % 2 and c % 2 else 255, outline=0, width=3)


img = Image.new("L", (fa.SCAN_WIDTH, 2400), 255)
draw = ImageDraw.Draw(img)
grid(draw, 1000, 400, 15)
grid(draw, 1300, 400 + 15 * 48 + 4, 13)
assert fa.lattice_blocks(img) == []
boxes = fa.apart_blocks(img)
assert len(boxes) == 1 and abs(boxes[0][0] - 1000) <= 3 and abs(boxes[0][2] - boxes[0][0] - 720) <= 6, boxes
rel = "GaleTelegraph1944UKEnglish/1944-11-20"
assert not fa.cited_apart_stale({})
assert not fa.cited_apart_stale({"edition": rel, "scan": {fa.CITED_READ: True, fa.CITED_APART: True, "puzzles": []}})
assert not fa.cited_apart_stale({"edition": rel, "scan": {fa.CITED_READ: True, "puzzles": [{"number": 1}]}})
print("ok")
