#!/usr/bin/env python3
# Does a puzzle with no RapidOCR reading still get its page shown from the Gale page PDF?
#
#     python3 tests/test_scan_crop_gale.py
#
# Two sections.
#   1. No PDF library needed (runs everywhere, CI included): where a PDF is looked for (scan_crop.gale_pdf, a file's
#      stat, a placeholder file stands in), the window round a grid (window_round), the choice of a grid among blobs
#      (grid_score) and the cutting of a region into overlapping tiles (tile_starts, tile_boxes), all on rectangles
#      and page sizes.
#   2. The real PDF (needs PyMuPDF; prints a skip line without it): a two-page PDF whose page 0 is drawn with a
#      crossword grid, page 1 a blank cover, is cut, cached, cut again when newer, cut whole in tiles when it has no
#      grid, and refused quietly when it will not open.
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)

# The media root is the scratch folder's (CT_DOWNLOADS, read when downloads is imported): a test that wrote under the
# real root's "Gale crosswords" would stop on the media disk not being mounted (the CI runner has none).
tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, True)
os.environ["CT_DOWNLOADS"] = str(tmp / "cryptic-setter-data")
os.environ["CT_MEDIA_COPIES"] = str(tmp / "copies")

import downloads
import scan_crop
from _check import plain as check, fails

gale, crops = tmp / "Gale crosswords", tmp / "crops"
check_root = downloads.GALE_CROSSWORDS == gale
downloads.GALE_CROSSWORDS = gale
scan_crop.CLUE_CROPS = local = tmp / "local"


check("the scratch folder is the Gale root", check_root)


def puzzle(pid, doc="CS11111111", url=None):
    return {"id": pid, "date": "1932-12-23",
            "source": {"url": url if url is not None else f"https://go.gale.com/ps/retrieve.do?docId=GALE%7C{doc}&prodId=TTDA"}}


def placeholder(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"%PDF-placeholder")


# ---- 1. where the page is looked for
pdf = gale / "Times" / "Fetched" / "GALE_CS11111111.pdf"
try:
    scan_crop.gale_pdf(puzzle("times-1"))
    check("a missing PDF is NoCrop", False)
except scan_crop.NoCrop as why:
    check("a missing PDF is NoCrop naming the file", "GALE_CS11111111.pdf" in str(why))
placeholder(pdf)
check("the docId in the url finds the PDF in the series' folder", scan_crop.gale_pdf(puzzle("times-1")) == pdf)
placeholder(gale / "Sunday Telegraph" / "Fetched" / "GALE_CS22222222.pdf")
check("another series is looked for in its own folder",
      scan_crop.gale_pdf(puzzle("sundaytel-5", "CS22222222")).parent.parent.name == "Sunday Telegraph")
try:
    scan_crop.gale_pdf(puzzle("times-5", "CS22222222"))
    check("a PDF in another series' folder is not the Times'", False)
except scan_crop.NoCrop:
    check("a PDF in another series' folder is not the Times'", True)
placeholder(gale / "Independent" / "Fetched" / "GALE_FQ4202731560.pdf")
long_pdf = pdf.with_name("GALE_NOZODX966931640.pdf")
long_pdf.write_bytes(b"")
check("a docId of six letters (times-2687) finds its PDF",
      scan_crop.gale_pdf(puzzle("times-1", "NOZODX966931640")) == long_pdf)
check("a link.gale.com permalink names the docId too",
      scan_crop.gale_pdf(puzzle("independent-4939", url="https://link.gale.com/apps/doc/FQ4202731560/INDA?u=x")).name
      == "GALE_FQ4202731560.pdf")
try:
    scan_crop.gale_pdf(puzzle("times-1", url="https://example.com/x"))
    check("a url with no docId is NoCrop", False)
except scan_crop.NoCrop as why:
    check("a url with no docId is NoCrop", "docId" in str(why))
check("a puzzle of a reader other than the archive.org filer is told by its url", scan_crop.has_gale_doc(puzzle("tls-940", "CS55555555")))
check("a url with no docId has none", not scan_crop.has_gale_doc(puzzle("tls-1", url="https://example.com/x")))
placeholder(gale / "TLS" / "Fetched" / "GALE_CS55555555.pdf")
check("a TLS page is found in its own folder", scan_crop.gale_pdf(puzzle("tls-940", "CS55555555")).parent.parent.name == "TLS")
downloads.GALE_CROSSWORDS = tmp / "no share"
try:
    scan_crop.gale_pdf(puzzle("times-1"))
    check("an absent share is NoCrop", False)
except scan_crop.NoCrop:
    check("an absent share is NoCrop", True)
downloads.GALE_CROSSWORDS = gale

# ---- 1. the window round a grid
L, R, A, B = scan_crop.WINDOW_LEFT, scan_crop.WINDOW_RIGHT, scan_crop.WINDOW_ABOVE, scan_crop.WINDOW_BELOW
win = scan_crop.window_round((1000, 2000, 1400, 2300), 4000, 6000)
check("the window holds the grid", win[0] <= 1000 and win[1] <= 2000 and win[2] >= 1400 and win[3] >= 2300)
check("the window is widened by the settings", win == (max(0, 1000 - L * 400), 2000 - A * 300, 1400 + R * 400, 2300 + B * 300))
edge = scan_crop.window_round((3600, 5500, 3900, 5900), 4000, 6000)
check("a window is kept on the page", edge[2] == 4000 and edge[3] == 6000 and edge[0] >= 0 and edge[1] >= 0)
check("a window runs under a grid at the page's top", scan_crop.window_round((10, 0, 110, 100), 600, 800)[1] == 0)

# ---- 1. which blob is the grid
good = (150, 15, 15, 66, 0.6, True)  # cells, height, width, page columns, white share, regular
check("a square, well filled, white block of cells is a grid", scan_crop.grid_score(*good) > 0)
check("a dark block (a photograph) is no grid", scan_crop.grid_score(150, 15, 15, 66, 0.1, True) == 0)
check("a wide band (a rule joined to text) is no grid", scan_crop.grid_score(150, 5, 40, 66, 0.6, True) == 0)
check("a sparse ragged block is no grid", scan_crop.grid_score(30, 15, 15, 66, 0.6, True) == 0)
check("a handful of cells is no grid", scan_crop.grid_score(10, 4, 4, 66, 0.6, True) == 0)
check("a block most of the page wide is no grid", scan_crop.grid_score(2000, 50, 50, 60, 0.6, True) == 0)
check("a bigger grid beats a smaller one", scan_crop.grid_score(300, 20, 20, 66, 0.6, True) > scan_crop.grid_score(*good))

check("an irregular block (an advertisement's box) is no grid", scan_crop.grid_score(150, 15, 15, 66, 0.6, False) == 0)

# ---- 1. is a box ruled like a crossword
def comb(n, every, width=3):
    return [30 if i % every < width else 2 for i in range(n)]
import random
random.seed(5)
lag, r = scan_crop.period(comb(600, 40))
check("a profile repeating every 40 has period 40, correlating well", lag == 40 and r > 0.8)
check("noise has no period worth the name", scan_crop.period([random.random() * 30 for _ in range(600)])[1] < 0.3)
check("a flat profile has none", scan_crop.period([5] * 100) == (0, 0.0))
check("rows and columns repeating at one size are a crossword's", scan_crop.regular_grid(comb(600, 40), comb(600, 40)))
check("squares of slightly different size are still squares", scan_crop.regular_grid(comb(600, 40), comb(600, 42)))
check("rows repeating at a size the columns do not are no crossword", not scan_crop.regular_grid(comb(600, 40), comb(600, 90)))
check("text (rows repeat, columns do not) is no crossword", not scan_crop.regular_grid(comb(600, 40), [random.random() * 30 for _ in range(600)]))
check("a repeat at the texture's size is no cell", not scan_crop.regular_grid(comb(600, scan_crop.period.__defaults__[0]), comb(600, scan_crop.period.__defaults__[0])))
check("a repeat as long as the box is no cell", not scan_crop.regular_grid(comb(300, 150), comb(300, 150)))

# ---- 1. tiles
check("a region that fits is one tile", scan_crop.tile_starts(0, 100, 150, 100) == [0])
starts = scan_crop.tile_starts(0, 1000, 400, 350)
check("tiles start from the edge and end flush with the other", starts[0] == 0 and starts[-1] == 600)
check("tiles overlap", all(b - a < 400 for a, b in zip(starts, starts[1:])))
region = (100, 200, 1100, 1700)
boxes = scan_crop.tile_boxes(region, 1.0, 500, 500, 50)
check("a region is cut in several tiles", len(boxes) >= 9)
check("no tile is larger than asked", all(b[2] - b[0] <= 500 + 1e-6 and b[3] - b[1] <= 500 + 1e-6 for b in boxes))
check("every tile is inside the region", all(region[0] <= b[0] and region[1] <= b[1] and b[2] <= region[2] and b[3] <= region[3] for b in boxes))
covered = all(any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes)
              for x in range(100, 1101, 50) for y in range(200, 1701, 50))
check("the tiles cover the region", covered)
check("tiles are in reading order", boxes == sorted(boxes, key=lambda b: (b[1], b[0])))
check("a tile pixel size is points times scale", scan_crop.tile_boxes((0, 0, 4000, 4000), 2.0, 1000, 1000, 0)[0][2:] == (500, 500))
big = scan_crop.tile_boxes((0, 0, 595, 941), 3.0)
check("a page at reading size is a few tiles, row by row", 2 <= len(big) <= 12)
with tempfile.TemporaryDirectory() as leaf_dir:
    from types import SimpleNamespace as NS
    from PIL import Image
    leaf = os.path.join(leaf_dir, "leaf_0567.jpg")
    Image.new("L", (400, 250), 200).save(leaf)
    picture = NS(rect=NS(width=300), get_images=lambda: [], parent=NS(is_pdf=False, name=leaf))
    check("a leaf held as a picture is drawn at its own pixels, not at a guess", abs(scan_crop.native_scale(picture) - 400 / 300) < 1e-9)
    Image.MAX_IMAGE_PIXELS = 40000   # the leaf is over twice this, as a whole newspaper leaf is over Pillow's own limit
    check("a very large leaf is measured, not refused", abs(scan_crop.native_scale(picture) - 400 / 300) < 1e-9)
    picture.parent.is_pdf = True
    check("a PDF page with no scan in it keeps the default", scan_crop.native_scale(picture) == 2.5)
    picture.get_images = lambda: [(1, 0, 900), (2, 0, 600)]
    check("a PDF page is drawn by its widest scan", scan_crop.native_scale(picture) == 3)

# ---- 2. the real PDF
try:
    import fitz
except ImportError:
    fitz = None
    print("skip the real-PDF checks: PyMuPDF (fitz) is not installed here")

if fitz is not None:
    from PIL import Image

    def make_pdf(path, grid=True):
        path.parent.mkdir(parents=True, exist_ok=True)
        doc = fitz.open()
        page = doc.new_page(width=600, height=800)
        if grid:
            x0, y0, n, size = 300, 300, 15, 12
            for k in range(n + 1):
                page.draw_line((x0, y0 + k * size), (x0 + n * size, y0 + k * size), width=1.5)
                page.draw_line((x0 + k * size, y0), (x0 + k * size, y0 + n * size), width=1.5)
        doc.new_page(width=600, height=800)  # the cover and citation
        doc.save(str(path))

    make_pdf(pdf)
    try:
        scan_crop.gale_crop("times-2", puzzle("times-2", "CS99999999"), crops)
        check("a missing PDF has no crop", False)
    except scan_crop.NoCrop:
        check("a missing PDF has no crop", True)
    check("nothing was cached for it", not (local / "clues" / "times-2.png").exists())
    check("a cut only asked about is not made", scan_crop.gale_crop("times-1", puzzle("times-1"), crops, cut=False)
          == local / "clues" / "times-1.png" and not list(tmp.rglob("times-1.*g")))

    out = scan_crop.gale_crop("times-1", puzzle("times-1"), crops)
    check("the crop is cached under the clue crops", out == local / "clues" / "times-1.png" and out.exists())
    check("the crop is marked as cut from the PDF", scan_crop.from_pdf("times-1", crops))
    first = out.stat().st_mtime_ns
    check("a second call serves the cache", scan_crop.gale_crop("times-1", puzzle("times-1"), crops) == out
          and out.stat().st_mtime_ns == first)
    future = out.stat().st_mtime + 100
    os.utime(pdf, (future, future))
    scan_crop.gale_crop("times-1", puzzle("times-1"), crops)
    check("a newer PDF is cut again", out.stat().st_mtime_ns != first)

    import numpy as np
    n = scan_crop.LINE_RUN
    dark = np.random.default_rng(1).random((40, 5 * n)) < 0.97
    dark[0], dark[1], dark[2] = True, False, False   # a whole row, an empty one, and runs at both edges
    dark[2, :n] = dark[2, -(n - 1):] = True
    kept = np.zeros_like(dark)
    for y, row in enumerate(dark):
        x = 0
        while x < len(row):
            end = x
            while end < len(row) and row[end]:
                end += 1
            if end - x >= n:
                kept[y, x:end] = True
            x = end + 1
    check("only the runs of LINE_RUN or more are kept, as a loop over the pixels keeps them",
          kept[2].sum() == n and np.array_equal(scan_crop.long_runs(dark), kept))

    page = scan_crop._page(pdf)
    region = scan_crop.grid_window(page)
    check("the grid is found on page 0", region is not None and region[0] >= 0 and region[3] <= page.rect.height)
    check("the window holds the grid", region[0] < 300 and region[2] > 480 and region[1] < 300 and region[3] > 480)

    blank = gale / "Times" / "Fetched" / "GALE_CS33333333.pdf"
    make_pdf(blank, grid=False)
    scan_crop.TILE_W, scan_crop.TILE_H, scan_crop.TILE_OVERLAP = 500, 500, 50  # a page is cut in several tiles at this size
    whole = scan_crop.gale_crop("times-3", puzzle("times-3", "CS33333333"), crops)
    more = scan_crop.more_tiles("times-3", crops)
    check("a page with no grid is cut whole, in tiles, not refused", whole.exists() and len(more) >= 3)
    check("the tiles after the first are in order beside it", [p.name for p in more][:2] == ["times-3.t2.png", "times-3.t3.png"])
    with Image.open(whole) as img:
        check("a tile is at most the tile size", img.width <= 500 and img.height <= 500)
    check("a page with no grid has no grid window", scan_crop.grid_window(scan_crop._page(blank)) is None)
    scan_crop.TILE_W, scan_crop.TILE_H = 2200, 1900
    scan_crop.gale_crop("times-3", puzzle("times-3", "CS33333333"), crops)
    check("the cutting changing cuts the page again and drops the old tiles", scan_crop.more_tiles("times-3", crops) == [])

    make_pdf(gale / "TLS" / "Fetched" / "GALE_CS55555555.pdf")
    tls = scan_crop.gale_crop("tls-940", puzzle("tls-940", "CS55555555"), crops)
    check("a TLS page is cut from its own folder", tls.exists())

    zoomed = local / "clues" / "times-3.zoom.png"
    scan_crop._cut(scan_crop._page(blank), (0, 0, 300, 400), zoomed)
    with Image.open(zoomed) as img:
        check("a zoom cuts the region asked for", abs(img.width / img.height - 300 / 400) < 0.02)

    check("nothing was written under the old folder", not (crops / "clues").exists())

    bad = gale / "Times" / "Fetched" / "GALE_CS44444444.pdf"
    bad.write_bytes(b"not a pdf")
    try:
        scan_crop.gale_crop("times-4", puzzle("times-4", "CS44444444"), crops)
        check("a PDF that will not open is NoCrop", False)
    except scan_crop.NoCrop:
        check("a PDF that will not open is NoCrop", True)

print(f"scan_crop gale: {'all checks passed' if not fails else f'{len(fails)} FAILED'}")
sys.exit(len(fails) > 0)
