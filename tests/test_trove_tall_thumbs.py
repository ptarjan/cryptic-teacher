#!/usr/bin/env python3
# From 1983 to 1989 the Canberra Times printed "Yesterday's solution" as a small grid inside the clue column of the
# puzzle (real crops of 10 Jan 1985, page 16). solution_zones' 0.55-1.33 width/height limit never sees a column;
# fetch_trove.grid_frame finds the square grid in one, and the crop goes through the same thumbnail_for test as any
# thumbnail: the puzzle's own blocks, one fit, letters in the lights, the Quick's grid refused.
#
#     python3 tests/test_trove_tall_thumbs.py
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fetch_trove as ft

FIX = ROOT / "tests" / "fixtures" / "trove_tall_thumbs"
grid = json.loads((FIX / "grid.json").read_text())["grid"]
fails = 0


def check(what, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + what)
    fails += not ok


def frame(name):
    return ft.grid_frame(Image.open(FIX / name))


text, cryptic, quick = (frame(f"column_{k}_low.png") for k in ("text", "cryptic", "quick"))
check("a column of clue text holds no grid", text is None)
for what, box, name in (("cryptic", cryptic, "column_cryptic_low.png"), ("Quick", quick, "column_quick_low.png")):
    w = Image.open(FIX / name).width
    check(f"the {what}'s grid is found in its column, square and across most of its width",
          box is not None and box[2] - box[0] >= 0.7 * w and 0.85 <= (box[2] - box[0]) / (box[3] - box[1]) <= 1.18)
cut, other = str(FIX / "cryptic_full.png"), str(FIX / "quick_full.png")
check("the cryptic's cut grid has the puzzle's own blocks and is taken", ft.thumbnail_for([cut], grid) == cut)
check("both grids listed: the puzzle's own is taken, whatever the order",
      ft.thumbnail_for([other, cut], grid) == cut and ft.thumbnail_for([cut, other], grid) == cut)
check("only the Quick's grid there: refused", ft.thumbnail_for([other], grid) is None)
meta = {"grid": {"page": 1, "x": 0, "y": 0, "w": 900, "h": 900},
        "zones": [{"page": 1, "x": 0, "y": 0, "w": 900, "h": 900}, {"page": 1, "x": 0, "y": 900, "w": 460, "h": 1800},
                  {"page": 1, "x": 0, "y": 900, "w": 460, "h": 460}, {"page": 1, "x": 0, "y": 900, "w": 200, "h": 1800}]}
check("tall zones are the columns at least 300 wide that solution_zones never takes",
      [i for i, _ in ft.tall_zones(meta)] == [1])
if fails:
    sys.exit(1)
