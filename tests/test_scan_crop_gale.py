#!/usr/bin/env python3
# Does a puzzle with no RapidOCR reading still get its page shown from the Gale page PDF?
#
#     python3 tests/test_scan_crop_gale.py
#
# A scratch folder stands in for the share's "Gale crosswords": one two-page PDF (page 0 the scan, drawn with a
# crossword grid, page 1 a blank cover) under <series folder>/Fetched/GALE_<docId>.pdf.
#   - scan_crop.gale_pdf finds the PDF from the docId in source.url, in the series' own folder, by statting that
#     one path; a missing file, a url with no docId or an absent share is NoCrop, never another error;
#   - scan_crop.gale_crop cuts a window round the grid of page 0, caches it, and cuts it again only when the PDF is newer;
#   - a page with no grid is NoCrop naming the zoom; scan_crop.zoom cuts the fractions asked for.
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)

import fitz
from PIL import Image
import downloads
import scan_crop

tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, True)
gale, crops = tmp / "Gale crosswords", tmp / "crops"
downloads.GALE_CROSSWORDS = gale

fails = 0
def check(what, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + what)
    fails += not ok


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


def puzzle(pid, doc="CS11111111", url=None):
    return {"id": pid, "date": "1932-12-23",
            "source": {"url": url if url is not None else f"https://go.gale.com/ps/retrieve.do?docId=GALE%7C{doc}&prodId=TTDA"}}


pdf = gale / "Times" / "Fetched" / "GALE_CS11111111.pdf"
try:
    scan_crop.gale_pdf(puzzle("times-1"))
    check("a missing PDF is NoCrop", False)
except scan_crop.NoCrop as why:
    check("a missing PDF is NoCrop naming the file", "GALE_CS11111111.pdf" in str(why))
try:
    scan_crop.gale_crop("times-1", puzzle("times-1"), crops)
    check("a missing PDF has no crop", False)
except scan_crop.NoCrop:
    check("a missing PDF has no crop", True)
check("nothing was cached for it", not (crops / "clues" / "times-1.png").exists())

make_pdf(pdf)
check("the docId in the url finds the PDF in the series' folder", scan_crop.gale_pdf(puzzle("times-1")) == pdf)
make_pdf(gale / "Sunday Telegraph" / "Fetched" / "GALE_CS22222222.pdf")
check("another series is looked for in its own folder",
      scan_crop.gale_pdf(puzzle("sundaytel-5", "CS22222222")).parent.parent.name == "Sunday Telegraph")
try:
    scan_crop.gale_pdf(puzzle("times-5", "CS22222222"))
    check("a PDF in another series' folder is not the Times'", False)
except scan_crop.NoCrop:
    check("a PDF in another series' folder is not the Times'", True)
make_pdf(gale / "Independent" / "Fetched" / "GALE_FQ4202731560.pdf")
check("a link.gale.com permalink names the docId too",
      scan_crop.gale_pdf(puzzle("independent-4939", url="https://link.gale.com/apps/doc/FQ4202731560/INDA?u=x")).name
      == "GALE_FQ4202731560.pdf")
try:
    scan_crop.gale_pdf(puzzle("times-1", url="https://example.com/x"))
    check("a url with no docId is NoCrop", False)
except scan_crop.NoCrop as why:
    check("a url with no docId is NoCrop", "docId" in str(why))

out = scan_crop.gale_crop("times-1", puzzle("times-1"), crops)
check("the crop is cached under the clue crops", out == crops / "clues" / "times-1.png" and out.exists())
with Image.open(out) as img:
    w, h = img.size
page_w = 600
# The window round the grid is far smaller than the page and reaches under the grid (the clues' place).
check("the crop is a window, not the page", 0 < w < 0.9 * page_w * 2 and h > 0)
check("the crop is marked as cut from the PDF", scan_crop.from_pdf("times-1", crops))
first = out.stat().st_mtime_ns
check("a second call serves the cache", scan_crop.gale_crop("times-1", puzzle("times-1"), crops) == out
      and out.stat().st_mtime_ns == first)
future = out.stat().st_mtime + 100
os.utime(pdf, (future, future))
scan_crop.gale_crop("times-1", puzzle("times-1"), crops)
check("a newer PDF is cut again", out.stat().st_mtime_ns != first)

page = scan_crop._page(pdf)
region = scan_crop.grid_window(page)
check("the grid is found on page 0", region is not None and region.x0 >= 0 and region.y1 <= page.rect.height)
check("the window holds the grid", region.x0 < 300 and region.x1 > 480 and region.y0 < 300 and region.y1 > 480)
check("the window runs under the grid", region.y1 - 480 > 100)

blank = gale / "Times" / "Fetched" / "GALE_CS33333333.pdf"
make_pdf(blank, grid=False)
scan_crop.TILE_W, scan_crop.TILE_H, scan_crop.TILE_OVERLAP = 500, 500, 50  # a page is cut in several tiles at this size
whole = scan_crop.gale_crop("times-3", puzzle("times-3", "CS33333333"), crops)
more = scan_crop.more_tiles("times-3", crops)
check("a page with no grid is cut whole, in tiles, not refused", whole.exists() and len(more) >= 3)
check("the tiles after the first are in order beside it", [p.name for p in more][:2] == ["times-3.t2.png", "times-3.t3.png"])
with Image.open(whole) as img:
    check("a tile is at most the tile size", img.width <= 500 and img.height <= 500)
check("a page with no grid is not marked as a window of a grid", scan_crop.grid_window(scan_crop._page(blank)) is None)
scan_crop.TILE_W, scan_crop.TILE_H = 2200, 1900
scan_crop.gale_crop("times-3", puzzle("times-3", "CS33333333"), crops)
check("the cutting changing cuts the page again and drops the old tiles", scan_crop.more_tiles("times-3", crops) == [])

check("a puzzle of a reader other than the archive.org filer is told by its url", scan_crop.has_gale_doc(puzzle("tls-940", "CS55555555")))
check("a url with no docId has none", not scan_crop.has_gale_doc(puzzle("tls-1", url="https://example.com/x")))
make_pdf(gale / "TLS" / "Fetched" / "GALE_CS55555555.pdf")
tls = scan_crop.gale_crop("tls-940", puzzle("tls-940", "CS55555555"), crops)
check("a TLS page is cut from its own folder", tls.exists() and scan_crop.gale_pdf(puzzle("tls-940", "CS55555555")).parent.parent.name == "TLS")

zoomed = crops / "clues" / "times-3.zoom.png"
scan_crop._cut(scan_crop._page(blank), fitz.Rect(0, 0, 300, 400), zoomed)
with Image.open(zoomed) as img:
    check("a zoom cuts the region asked for", abs(img.width / img.height - 300 / 400) < 0.02)

bad = gale / "Times" / "Fetched" / "GALE_CS44444444.pdf"
bad.write_bytes(b"not a pdf")
try:
    scan_crop.gale_crop("times-4", puzzle("times-4", "CS44444444"), crops)
    check("a PDF that will not open is NoCrop", False)
except scan_crop.NoCrop:
    check("a PDF that will not open is NoCrop", True)

downloads.GALE_CROSSWORDS = tmp / "no share"
try:
    scan_crop.gale_pdf(puzzle("times-1"))
    check("an absent share is NoCrop", False)
except scan_crop.NoCrop:
    check("an absent share is NoCrop", True)

print(f"scan_crop gale: {'all checks passed' if not fails else f'{fails} FAILED'}")
sys.exit(fails > 0)
