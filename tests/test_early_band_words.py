"""early_band_words (a title band read in the likeliest heading lines' order, stopping at the cited heading) and cited_printed_number.
A plain script; the OCR engine is a stand-in whose lines are known, so only the order, the stop and the whole read are checked."""
import datetime
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, "tools")
import file_archive_org_puzzles as fa
import numpy as np
import ocr_clues
from PIL import Image

# Seven lines, (x0, y0, x1, y1, text): the third, a title, is taller than the rest; the sixth, its setter in a box of its own on the title's row, is shorter than any; the last stands far under the title.
LINES = [(10, 10, 300, 34, "clue one"), (10, 40, 300, 64, "clue two"), (10, 70, 200, 110, "No. 10,383 ACROSS"),
         (10, 120, 300, 144, "clue four"), (10, 150, 300, 174, "clue five"),
         (210, 80, 290, 100, "Set by PROTEUS"), (10, 400, 300, 420, "far clue")]
asked = []


class Rec:
    rec_batch_num = 2
    rec_image_shape = (3, 48, 320)

    def __init__(self):
        self.last = []

    def resize_norm_img(self, crop, widest):
        return np.zeros((3, 2, 2), np.float32) + crop[0]

    def session(self, norm):
        self.last = [round(float(n.flat[0])) for n in norm]
        asked.extend(self.last)
        return [self.last]

    def postprocess_op(self, preds, _, wh_ratio_list=None, max_wh_ratio=None):
        return [(LINES[i][4], 0.99) for i in preds]


class Eng:
    text_score = 0.5
    text_rec = Rec()

    def load_img(self, a):
        return a

    def preprocess(self, im):
        return im, 1.0, 1.0

    def maybe_add_letterbox(self, im, op):
        return im, op

    def auto_text_det(self, im):
        return [np.array([[l[0], l[1]], [l[2], l[1]], [l[2], l[3]], [l[0], l[3]]], np.float32) * 2 for l in LINES], None

    def _get_origin_points(self, boxes, op, h, w):
        return boxes

    def get_crop_img_list(self, im, boxes):
        # the line's index stands in for its pixels
        return [np.full((2, 2), next(i for i, l in enumerate(LINES) if l[0] * 2 == b[0][0] and l[1] * 2 == b[0][1])) for b in boxes]


class Paper:
    @staticmethod
    def headings(lines):
        out = []
        for ws in lines:
            text = " ".join(w[4] for w in ws)
            if "ACROSS" in text:
                out.append((10383, (ws[0][0], ws[0][1], ws[-1][2], ws[-1][3]), None))
        return [out, []]


ocr_clues.engine = lambda which: Eng()
ocr_clues.too_thin = lambda w, h, which: False
img = Image.new("RGB", (310, 440), "white")
state = type("S", (), {})()

stop = lambda ws: next((t[1] for t in Paper.headings(fa.printed_lines(ws))[0] if t[0] == 10383), None)
words, whole = fa.early_band_words(img, "ch", state, stop)
assert not whole, "stopped at the heading"
assert any("ACROSS" in w[4] for w in words)
assert asked[:4][0] == 2, f"the tallest line first: {asked}"
assert any("PROTEUS" in w[4] for w in words), "the setter's box on the number's row comes back"
assert len(words) < len(LINES), "the rest of the band was not read"

asked.clear()
words, whole = fa.early_band_words(img, "ch", state, lambda ws: False)
assert whole and sorted(asked) == [0, 1, 2, 3, 4, 5, 6] and len(words) == len(LINES), (asked, words)
assert [w[4] for w in words] == [l[4] for l in LINES], "the whole read gives every line, in the page's order"

# PageRead: the lines in a window first, the rest at finish(), kept as the whole read's cache: the whole read's own words.
cache = Path(tempfile.mkdtemp()) / "page.json"
part = fa.PageRead(img, (0, 0, 310, 440), "ch", cache, type("S", (), {})())
part.read_inside([(0, 0, 310, 36)])
assert [w[4] for w in part.words()] == ["clue one"], part.words()
part.finish()
kept = json.loads(cache.read_text())
assert kept["box"] == [0, 0, 310, 440] and [w[4] for w in kept["words"]] == [l[4] for l in LINES], kept

# cited_printed_number: the citation only confirms; a number the neighbours pin that the citation is not is none.
fa.cited_paper = lambda p: True
fa.paper_of = lambda d: object()
fa.page_citation = lambda d: (10383, True)
fa.cited_settled_lazily = lambda d, day, paper: (10383, "vouched")
assert fa.cited_printed_number(Path("GaleTelegraph1959UKEnglish/1959-04-09")) == 10383
fa.cited_settled_lazily = lambda d, day, paper: (10388, "pinned")
assert fa.cited_printed_number(Path("GaleTelegraph1959UKEnglish/1959-04-09")) is None
fa.page_citation = lambda d: (None, True)
assert fa.cited_printed_number(Path("GaleTelegraph1959UKEnglish/1959-04-09")) is None
assert datetime.date.fromisoformat("1959-04-09")
print("ok")
