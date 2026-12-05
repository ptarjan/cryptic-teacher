"""grid_grow: the boxes a crop whose lattice came out short is cut again as, and the one wider cut that reads."""
import io
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from PIL import Image

import grid_grow as gg

SIZES = (9, 11, 13, 15, 17)
assert gg.missing(15, SIZES) == 0 and gg.missing(14, SIZES) == 1 and gg.missing(12, SIZES) == 1 and gg.missing(7, SIZES) == 2
assert gg.missing(3, SIZES) is None
assert gg.boxes((0, 0, 100, 100), "no clear split", SIZES) == []
assert gg.boxes((0, 0, 100, 100), "the white cells span 15 rows and 15 columns", SIZES) == []
got = gg.boxes((100, 100, 800, 700), "the white cells span 15 rows and 14 columns", SIZES, limit=(1000, 1000))
assert got == [(50, 100, 800, 700), (100, 100, 850, 700)], got
both = gg.boxes((100, 100, 800, 800), "the white cells span 14 rows and 14 columns", SIZES, limit=(1000, 1000))
assert len(both) == 4
# a way that reads stands; several ways reading to different grids stand for none
img = Image.new("L", (1000, 1000), 255)
ways = []


def read_one(f):
    ways.append(1)
    return (["x"], None) if len(ways) == 2 else (None, "no")


r = gg.grow(img, (100, 100, 800, 700), "the white cells span 15 rows and 14 columns", read_one, SIZES)
assert r is not None and r[0] == (100, 100, 850, 700) and r[1] == ["x"]
n = []


def read_two(f):
    n.append(1)
    return ([str(len(n))], None)


assert gg.grow(img, (100, 100, 800, 700), "the white cells span 15 rows and 14 columns", read_two, SIZES) is None
assert gg.grow(img, (100, 100, 800, 700), "the white cells span 15 rows and 14 columns", lambda f: (None, "no"), SIZES) is None
lg = gg.boxes((0, 0, 716, 654), "a 15x15 lattice at 47px a cell is larger than the 716x654px frame", SIZES, limit=(1000, 1000))
assert lg == [(0, 0, 716, 705)], lg
assert gg.boxes((0, 0, 716, 700), "a 15x15 lattice at 47px a cell is larger than the 716x700px frame", SIZES) == []
assert gg.boxes((0, 0, 700, 700), "a 14x14 lattice at 47px a cell is larger than the 700x700px frame", (13, 15)) == []
# the barred Independent on Sunday: 11 rows and 10 columns is a 12x12 grid's part (or an 11x11's): both sides are tried
bx = gg.boxes((0, 0, 1000, 1100), "the white cells span 11 rows and 10 columns", (9, 11, 12, 13), limit=(2000, 2000))
assert (0, 0, 1100, 1100) in bx and (0, 0, 1200, 1200) in bx, bx
print("ok")
