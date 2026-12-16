"""TWO_PLACED: a light whose own lines two readers print at one place, each closing on a count that fills it, is a band for garbled_lines
(fa.band_readers two=True) though its neighbours do not tile it; one reader alone, a count that does not fit, or two places is not."""
import os
import sys

from PIL import Image

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "tools"))
import file_archive_org_puzzles as fa

LOST = "no reading laid a clue on it"
lengths = {"5-down": 3, "6-down": 5}
head = (0, 20, 0, 300, "DOWN")
own = (48, 68, 0, 300, "6 Small bird seen on river bank (5)")
ch = [[head, own]]
en5 = [[head, (49, 69, 0, 300, "6 Small bird seen on river bank (5)")]]
# no neighbour's lines at all: not tiled, but two readers place the clue alike
assert fa.band_readers({"ch": ch, "en5": en5}, "6-down", lengths) == {}
assert sorted(fa.band_readers({"ch": ch, "en5": en5}, "6-down", lengths, two=True)) == ["ch", "en5"]
# one reader alone places nothing
assert fa.band_readers({"ch": ch}, "6-down", lengths, two=True) == {}
# a count that does not fill the light (4 cells) is no band
assert fa.band_readers({"ch": ch, "en5": en5}, "6-down", {"5-down": 3, "6-down": 4}, two=True) == {}
# the other reader's lines at another place are not the same clue
far = [[head, (400, 420, 0, 300, "6 Small bird seen on river bank (5)")]]
assert fa.band_readers({"ch": ch, "en5": far}, "6-down", lengths, two=True) == {}
# a page whose blank two readers place is asked (a blank image: no read, the blank stays) and one with no band is not
laid, blank, got = fa.garbled_lines(Image.new("L", (400, 500), 255), {"ch": ch, "en5": en5}, {}, {"6-down": LOST}, lengths, {}, ask=False)
assert blank == {"6-down": LOST} and not got
print("ok")
