"""FAINT_LINES (file_archive_org_puzzles.faint_windows): the clue windows a page's reader cached are read again with the detector's
box threshold down to its pixel threshold, once a window, and only the outer windows."""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa


class Img:
    def crop(self, box):
        return box


reads = []


def words(crop, which):
    reads.append((crop, which))
    return [(1, 2, 30, 20, "31 It's made from the ends")]


fa.CROPS = Path(tempfile.mkdtemp())
(fa.CROPS / "rapid").mkdir()
fa.page = lambda d, leaf: Img()
fa.faint_words = words
window = {"box": [100, 200, 500, 600], "words": [[100, 200, 200, 220, "x"]]}
inside = {"box": [150, 250, 400, 500], "words": [[150, 250, 200, 270, "y"]]}
main = fa.CROPS / "rapid" / f"1950-03-03_7583.{fa.reader_key('ch')}.json"
main.write_text(json.dumps({**window, "more": [inside]}))
d, hit = Path("1950-03-03"), {"number": 7583, "leaf": 0}

got = fa.faint_windows(d, hit, "ch")
assert got == [(500, [(101, 202, 130, 220, "31 It's made from the ends")])], got
assert fa.faint_windows(d, hit, "ch") == got
assert reads == [((100, 200, 500, 600), "ch")], reads  # kept by box: read once
assert fa.faint_windows(d, hit, "en5") == []  # no window cached for this reader
print("ok")
