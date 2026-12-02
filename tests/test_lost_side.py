"""LOST_SIDE: a lost line's band across two print columns is read in the piece each gutter parts; the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
from PIL import Image, ImageDraw

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("lost_side", Path(__file__).resolve().parent.parent / "tools/reasons/20261222_2359_lost_side.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# A band with ink in two blocks parted by a clear run of 40 px (line height 20: gutter wants 12): two pieces, right first.
img = Image.new("L", (400, 60), 255)
d = ImageDraw.Draw(img)
d.rectangle((10, 20, 150, 40), fill=0)
d.rectangle((190, 20, 380, 40), fill=0)
pieces = fa.lost_line_pieces(img, (0, 60, 0, 400), 20)
assert len(pieces) == 2 and pieces[0][2] >= 150 and pieces[1][3] <= 200, pieces
assert pieces[0][2] > pieces[1][2]
# One block of ink, or no image: no pieces.
solo = Image.new("L", (400, 60), 255)
ImageDraw.Draw(solo).rectangle((10, 20, 380, 40), fill=0)
assert fa.lost_line_pieces(solo, (0, 60, 0, 400), 20) == []
assert fa.lost_line_pieces(object(), (0, 60, 0, 400), 20) == []

v = {"id": "times-1", "number": 1, "unfiled": 1, "blank": {"23-down": "no reading laid a clue on it"}}
row = {"edition": "GaleTimes1963UKEnglish/1963-05-24", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, blank={"23-down": "starts mid-clue"})]))
print("ok")
