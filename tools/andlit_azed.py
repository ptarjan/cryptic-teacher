#!/usr/bin/env python3
"""File the Observer's Azed from the Guardian's printable copies, found
through andlit.org.uk's Azed index.

    python3 tools/andlit_azed.py fetch [--limit N] [--budget-seconds S]   # download the next not yet cached
    python3 tools/andlit_azed.py file [--dry-run] [--numbers A-B] [--scan-seconds S]
    python3 tools/andlit_azed.py file --typed DIR --numbers A-B [--dry-run]   # clues typed off the page picture
    python3 tools/andlit_azed.py nightly [--budget-seconds S] [--scan-seconds S]   # fetch for S seconds, then file what is cached

andlit.org.uk's index (puzzles.php) lists Nos 1734-2757 and 2798-2799, each
behind puzzle_router.php, which redirects to the Guardian's own copy:

  * up to about No 1789, an HTML print page: the clues, and the grid as a
    table whose cells draw a bar as a 2px right or bottom border;
  * after that, a vector PDF: the clues as text, the grid as ruled lines
    (stroked paths up to ~2016, thin filled rectangles since), a bar a line
    several times thicker than the lattice, and the cell numbers as small type.
    The page also prints the previous puzzle's solution grid (smaller) and its
    notes, which are left out.

The grid's numbering must match the cell numbers printed in it (but for a cell
source_rows.DIAGRAM_NUMBER_WRONG records as the paper's misprint) and the clue
list light for light, and each enumeration must count its light, or the
puzzle is not filed. The answers are fifteensquared's (tools/azed_puzzles.py
caches its posts): the parsed record's numbered answers, else the answer the
post prints in each clue's place, else the crossings' letters, written into the
grid with every crossing agreeing. With no post, or one that leaves a light
unanswered, a plain puzzle files unsolved for the backfill to solve. A special
(andlit's index names it, or its preamble says more than which Chambers to
use) files the same way, carrying its preamble (the HTML page's "Special
instructions", or the PDF's lines above ACROSS: pdf_preamble), the post's
answers only where they cross, else unsolved; one whose preamble no reader
finds files with awaitsPreamble. A Jigsaw, its clues one list and its barred
diagram blank, files on that diagram when the post answers every clue, else is
held in clues_only/ for the solve (jigsaw). Clues are the only must-have. A scanned copy
(2006-08's PDFs are one page image) is read by the shared OCR vote and the
barred grid finder (read_scan), to a time budget. Numbers
already filed are left alone. A filing run over every number (no --dry-run or
--numbers) writes held.json, the cause each cached copy is not filed, which
tools/coverage.py reads.
"""
import argparse
import collections
import datetime
import hashlib
import html
import importlib.util
import io
import itertools
import json
import logging
import math
import re
import sys
import time
import urllib.error
from pathlib import Path
import azed_puzzles
import downloads
import media_manifest
import fetch_fifteensquared as fsq
import file_blog_puzzles
import filing
import ft_pdf_puzzles as fpp
import pdf_matrix
import pile_notes
import listener_puzzles as lp
import clue_text
import clues_only
import jigsaw_fit
import dashes
import ocr_clues
import quotes
import reconstruct_grid as rg
import series as series_meta
from fetch_puzzle import http_fetch, puzzle_path
from groups import OFF_GRID, entry_id
from normalise_linked_enumerations import resolve_groups
from puzzle_io import read_puzzle_file
from puzzle_write import write_puzzle_file
from source_rows import CLUE_NUMBER_WRONG, PRINTED_COUNT_WRONG, mended_bars, mended_numbers, printed_count_wrong
from unit_more import backlog_left


SERIES = "azed"
CACHE = downloads.ANDLIT_AZED
INDEX_URL = "https://www.andlit.org.uk/azed/puzzles.php"
ROUTER = "https://www.andlit.org.uk/azed/puzzle_router.php?src=L&puzzle_no={}"
GENERATOR = "tools/andlit_azed.py"
#: Seconds between requests: andlit and the Guardian's file servers are
#: fetched one page at a time.
PAUSE = 2.0

#: "<a href="puzzle_router.php?src=L&puzzle_no=2600" ...>2600</a></td><td ...>10 Apr 2022</td><td>Plain</td>"
INDEX_ROW = re.compile(r"puzzle_no=(\d+)\"[^>]*>\d+</a></td><td[^>]*>([^<]*)</td><td[^>]*>([^<]*)</td>")

#: {number: CAUSES key} of every cached copy the last filing run held,
#: which tools/coverage.py reads as the reason each is missing.
HELD = CACHE / "held.json"

#: The kinds of failure assemble() reports, so a run's tally reads as causes.
CAUSES = {
    "not-text": "the Guardian's copy is an image or missing, not text",
    "other-puzzle": "the copy is of another Azed",
    "copy-of-another": "the copy prints another held puzzle's clues",
    "form": "a special whose diagram or clue list is of a form this reader does not build",
    "no-clue-list": "a special whose copy prints no Across and Down clue list",
    "grid-unread": "no lattice of ruled lines read off the page",
    "bars-differ": "a listed misprinted bar is not what the page prints",
    "numbers-differ": "the grid's numbering differs from the numbers printed in it",
    "clues-differ": "the clue list does not clue the grid's lights",
    "enumeration": "an enumeration does not count its light",
    # Retired 2026-10-12: a special files like any puzzle (clues are the
    # only must-have); kept so an old held.json still reads.
    "special": "a special (no longer held: it files with its preamble, or awaitsPreamble)",
    "post-misses": "a special whose fifteensquared post leaves a light unanswered (no longer held)",
    "answers-disagree": "fifteensquared's answers cross wrongly in the printed grid",
    "refused-on-write": "puzzle_integrity refused the write",
    "scan-unread": "a scanned copy the OCR budget or an absent reader left unread this run",
    "ocr-blank": "a scanned copy whose OCR readings leave a clue unagreed",
    "scan-no-clues": "a scanned copy no reader reads a clue list off (the scan may stop short of it)",
    "typed-unread": "a typed copy with a clue no second source confirms",
}
#: The Chambers line, only where it ends its sentence: "... is recommended
#: but does not give the phrase at 30" is an instruction, kept whole.
CHAMBERS = re.compile(r"(?i)(?:special instructions:\s*)?(?:the\s+)?chambers dictionary \(\d{4}\)"
                      r" is recommended(?:\.|(?=\s*$)|(?=\s+(?-i:[A-Z0-9])))")
#: "Number 25 across should read: ...": the erratum's lead-in word, which
#: errata.apply would leave behind as the whole preamble.
ERRATUM_LEAD = re.compile(r"\bNumber\s+(?=\d+\s*(?:across|down|ac|dn)\b)", re.I)


def get(url):
    """(final url, bytes)."""
    return http_fetch(url, timeout=60)


# ------------------------------------------------------------------ the index

def index(refresh=False):
    """{number: (print date, kind)} from andlit's index, cached as index.html."""
    path = CACHE / "index.html"
    if refresh:
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(get(INDEX_URL)[1])
    if not path.exists():
        return {}
    out = {}
    for n, day, kind in INDEX_ROW.findall(path.read_text(encoding="utf-8", errors="replace")):
        day = html.unescape(day).replace("\xa0", " ").strip()
        try:
            date = datetime.date(*time.strptime(day, "%d %b %Y")[:3])
        except ValueError:
            date = None
        out[int(n)] = (date, html.unescape(kind).strip())
    return out


#: tools/media_manifest.py's record of each copy fetch saved, {"key":
#: "<n>.<ext>"}, so the nightly asks it, not up to three stats per number on
#: the media disk. Built once by `media_manifest.py build andlit-copies`.
COPIES = "andlit-copies"
_copies = {}


def cached(n):
    """The cached copy of No n: Path or None."""
    if not _copies:
        for key in media_manifest.latest(COPIES, "key"):
            num, ext = key.split(".", 1)
            _copies.setdefault(int(num), set()).add(ext)
    have = _copies.get(int(n), ())
    for ext in ("pdf", "html", "other"):
        if ext in have:
            return CACHE / "copies" / f"{n}.{ext}"
    return None


def urls():
    path = CACHE / "urls.json"
    return {int(k): v for k, v in json.loads(path.read_text()).items()} if path.exists() else {}


def download(n, known, log=print):
    """Fetch the router's copy of No n into the cache and note its address in
    `known` and urls.json; False for one that failed and is asked again."""
    try:
        url, data = get(ROUTER.format(n))
    except urllib.error.HTTPError as e:
        if e.code != 404:
            log(f"  No {n}: HTTP {e.code}")
            time.sleep(PAUSE)
            return False
        url, data = f"404 at {e.url}", b""
    except urllib.error.URLError as e:
        # The router sends a few numbers to an address with no host:
        # there is no copy, so the number is not asked for again.
        if "no host given" not in str(e.reason):
            log(f"  No {n}: {e.reason}")
            time.sleep(PAUSE)
            return False
        url, data = "the router redirects to no host", b""
    ext = "pdf" if data[:4] == b"%PDF" else "html" if b"<html" in data[:2000].lower() else "other"
    (CACHE / "copies").mkdir(parents=True, exist_ok=True)
    (CACHE / "copies" / f"{n}.{ext}").write_bytes(data)
    media_manifest.record(COPIES, CACHE / "copies" / f"{n}.{ext}", key=f"{n}.{ext}")
    if _copies:
        _copies.setdefault(int(n), set()).add(ext)
    known[n] = url
    (CACHE / "urls.json").write_text(json.dumps({str(k): v for k, v in sorted(known.items())}, indent=0))
    time.sleep(PAUSE)
    return True


def fetch(limit=None, budget_seconds=None, log=print, clock=time.monotonic):
    """Download the copies not yet cached of numbers not yet filed, oldest first;
    none is started once `budget_seconds` have passed. Returns how many the
    budget left unasked (a number that failed is asked again next run)."""
    nums = [n for n in sorted(index(refresh=True)) if not puzzle_path(SERIES, n).exists()
            and cached(n) is None]
    known, got, start = urls(), 0, clock()
    walk, unasked = nums[:limit], 0
    for i, n in enumerate(walk):
        if budget_seconds is not None and clock() - start >= budget_seconds:
            unasked = len(walk) - i
            break
        got += download(n, known, log)
    log(f"fetched {got} Azed copies; {max(0, len(nums) - got)} still to fetch")
    return unasked


# ------------------------------------------------------------------ the HTML print pages

SQUARE = re.compile(r"<td[^>]*id=square([^>]*)>(.*?)</td>", re.DOTALL | re.IGNORECASE)


def read_html(text):
    """{"number", "preamble", "grid", "printed", "clues"} of a print page."""
    m = re.search(r"Azed Crossword No\.?\s*([\d,]+)", text)
    number = int(m.group(1).replace(",", "")) if m else None
    pre = re.search(r"Special instructions:\s*</B>(.*?)</font>", text, re.DOTALL | re.IGNORECASE)
    preamble = ERRATUM_LEAD.sub("", clean(pre.group(1))) if pre else ""
    grid, printed = [], {}
    for row_html in re.findall(r"<tr>(.*?)</tr>", text, re.DOTALL | re.IGNORECASE):
        cells = SQUARE.findall(row_html)
        if not cells:
            continue
        y, row = len(grid), ""
        for x, (attrs, inner) in enumerate(cells):
            right, below = "border-right" in attrs, "border-bottom" in attrs
            row += "+" if right and below else "r" if right else "b" if below else "."
            num = re.sub(r"<[^>]+>|&nbsp;", "", inner).strip()
            if num.isdigit():
                printed[(y, x)] = int(num)
        grid.append(row)
    grid = trim_edges(grid)
    lines = {"across": [], "down": []}
    for way, block in re.findall(r"<B>(Across|Down)</b>(.*?)</table>", text, re.DOTALL | re.IGNORECASE):
        for star, num, clue in re.findall(r"<B>(\*?)\s*(\d+)</B>.*?<TD[^>]*>(.*?)</TD>", block,
                                          re.DOTALL | re.IGNORECASE):
            lines[way.lower()].append(f"{star}{num} {clean(clue)}")
    return {"number": number, "preamble": preamble, "title": "", "grid": grid or None,
            "printed": printed, "lines": lines}


def clean(fragment):
    t = html.unescape(re.sub(r"<[^>]+>", " ", fragment)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def trim_edges(grid):
    """A bar on the grid's outer edge is the frame, not a bar."""
    if not grid:
        return grid
    rows, cols = len(grid), len(grid[0])
    keep = {"+": ("r", "b"), "r": ("r", ""), "b": ("", "b"), ".": ("", "")}
    out = []
    for y, row in enumerate(grid):
        s = ""
        for x, c in enumerate(row):
            r, b = keep[c]
            r = r if x + 1 < cols else ""
            b = b if y + 1 < rows else ""
            s += "+" if r and b else r or b or "."
        out.append(s)
    return out


# ------------------------------------------------------------------ the PDFs

def segments(ops):
    """[(orientation "v"/"h", position, low, high, thickness)] of every
    axis-aligned line the page draws: a stroked path's segments at its line
    width, a filled rectangle thinner than 4pt at its thickness."""
    out = []

    def add_stroke(a, b, w):
        if abs(a[0] - b[0]) < 0.6 and abs(a[1] - b[1]) > 3:
            out.append(("v", a[0], min(a[1], b[1]), max(a[1], b[1]), w))
        elif abs(a[1] - b[1]) < 0.6 and abs(a[0] - b[0]) > 3:
            out.append(("h", a[1], min(a[0], b[0]), max(a[0], b[0]), w))

    def add_rect(x0, y0, x1, y1):
        dx, dy = x1 - x0, y1 - y0
        if dx < 4 and dy > 5:
            out.append(("v", (x0 + x1) / 2, y0, y1, dx))
        elif dy < 4 and dx > 5:
            out.append(("h", (y0 + y1) / 2, x0, x1, dy))

    def walk(ops, ctm):
        width, stack, path = 1.0, [], []

        def at(p):
            return (ctm[0] * p[0] + ctm[2] * p[1] + ctm[4], ctm[1] * p[0] + ctm[3] * p[1] + ctm[5])
        for operands, op in ops:
            if op == b"q":
                stack.append((ctm, width))
            elif op == b"Q" and stack:
                ctm, width = stack.pop()
            elif op == b"cm":
                ctm = pdf_matrix.mul([float(v) for v in operands], ctm)
            elif op == b"w":
                width = float(operands[0])
            elif op == b"Do":
                walk(operands[1], pdf_matrix.mul(operands[0], ctm))
            elif op == b"m":
                path.append((False, [at((float(operands[0]), float(operands[1])))]))
            elif op == b"l" and path:
                path[-1][1].append(at((float(operands[0]), float(operands[1]))))
            elif op == b"re":
                x, y, w, h = (float(v) for v in operands)
                path.append((True, [at((x, y)), at((x + w, y)), at((x + w, y + h)), at((x, y + h)), at((x, y))]))
            elif op in (b"S", b"s", b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"n"):
                scale = (abs(ctm[0]) + abs(ctm[3])) / 2
                for is_rect, pts in path:
                    if op in (b"S", b"s", b"B", b"B*", b"b", b"b*"):
                        for a, b in itertools.pairwise(pts):
                            add_stroke(a, b, width * scale)
                    if op in (b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*"):
                        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                        # A rectangle drawn as `re`, or as four corners (the
                        # sideways 2482 draws every grid line so).
                        if is_rect or (4 <= len(pts) <= 5 and all(
                                min(abs(x - min(xs)), abs(x - max(xs))) < 0.05
                                and min(abs(y - min(ys)), abs(y - max(ys))) < 0.05 for x, y in pts)):
                            add_rect(min(xs), min(ys), max(xs), max(ys))
                path = []
    walk(ops, [1, 0, 0, 1, 0, 0])
    return out


def _even(positions):
    """The positions, if they are a lattice: evenly spaced, 6 or more."""
    if len(positions) < 6:
        return None
    gaps = [b - a for a, b in itertools.pairwise(positions)]
    pitch = sum(gaps) / len(gaps)
    return positions if pitch > 6 and all(abs(g - pitch) < 0.15 * pitch for g in gaps) else None


def _frame(positions, lo, hi):
    """The lattice `positions` reaching the span lo..hi at both ends, or None.
    A frame edge a copy never draws as a line of its own (1775's left edge)
    is added, one pitch beyond the end the crossing lines reach to."""
    pitch = (positions[-1] - positions[0]) / (len(positions) - 1)
    out = list(positions)
    if abs(lo - out[0]) > 3:
        if abs(lo - (out[0] - pitch)) > 3:
            return None
        out.insert(0, out[0] - pitch)
    if abs(hi - out[-1]) > 3:
        if abs(hi - (out[-1] + pitch)) > 3:
            return None
        out.append(out[-1] + pitch)
    return out


def lattice(segs):
    """(xs, ys, thickness) of the page's largest grid: the set of full-length
    thin lines, vertical and horizontal, evenly spaced and spanning each other."""
    groups = []     # [orientation, width, low, high, [positions]]
    for o, pos, lo, hi, w in segs:
        if hi - lo <= 60 or w >= 1.0:
            continue
        for g in groups:
            if g[0] == o and abs(g[1] - w) < 0.05 and abs(g[2] - lo) < 3 and abs(g[3] - hi) < 3:
                g[4].append(pos)
                break
        else:
            groups.append([o, w, lo, hi, [pos]])
    best = None
    for o, w, lo, hi, pos in groups:
        xs = _even(lp._cluster(pos, 0.8)) if o == "v" else None
        if not xs:
            continue
        for o2, w2, lo2, hi2, pos2 in groups:
            ys = _even(lp._cluster(pos2, 0.8)) if o2 == "h" else None
            if not ys:
                continue
            xs_, ys_ = _frame(xs, lo2, hi2), _frame(ys, lo, hi)
            if not xs_ or not ys_:
                continue
            area = (xs_[-1] - xs_[0]) * (ys_[-1] - ys_[0])
            if best is None or area > best[0]:
                best = (area, xs_, ys_, round(min(w, w2), 2))
    return best and best[1:]


#: Cells narrower than this (points) are the previous puzzle's solution box, set
#: at about 9pt; the puzzle's own are 16pt and up.
SOLUTION_PITCH = 12


def read_bars(segs):
    """(grid rows, xs, ys) of the largest ruled grid, or None. A bar is a line
    on a lattice line at least twice the lattice's thickness, covering the
    middle of the edge between two cells."""
    found = lattice(segs)
    if not found:
        return None
    xs, ys, thin = found
    if (xs[-1] - xs[0]) / (len(xs) - 1) < SOLUTION_PITCH:
        return None     # only the previous solution's small grid was found (2323)
    ys_down = sorted(ys, reverse=True)
    cols, rows = len(xs) - 1, len(ys) - 1
    pitch = (xs[-1] - xs[0]) / cols
    thick = [s for s in segs if s[4] >= 2 * thin and s[4] < pitch / 3]

    def barred(o, pos, mid):
        return any(s[0] == o and abs(s[1] - pos) < pitch / 6 and s[2] < mid < s[3] for s in thick)
    grid = []
    for y in range(rows):
        cy = (ys_down[y] + ys_down[y + 1]) / 2
        row = ""
        for x in range(cols):
            cx = (xs[x] + xs[x + 1]) / 2
            right = x + 1 < cols and barred("v", xs[x + 1], cy)
            below = y + 1 < rows and barred("h", ys_down[y + 1], cx)
            row += "+" if right and below else "r" if right else "b" if below else "."
        grid.append(row)
    return grid, xs, ys_down


#: Pixels a side a diagram set as a picture has at least (2323's is 477 x 481), and how much larger it is read:
#: listener_grid's rules are measured on scans of twice that.
PICTURE_GRID = 300
PICTURE_SCALE = 3


def picture_bars(data):
    """read_bars' answer for a text page whose diagram is its one picture (2323), read by the scans' barred-grid
    finder; None when the page holds another picture, or no one grid is read. The picture's cell numbers are not
    text, so the clue list checks the lights (assemble)."""
    import listener_grid
    import numpy as np
    import pypdf
    from PIL import Image
    page = pypdf.PdfReader(io.BytesIO(data)).pages[0]
    try:
        images = list(page.images)
    except Exception:       # a picture pypdf has no decoder for is no diagram read
        return None
    if len(images) != 1 or min(images[0].image.size) < PICTURE_GRID \
            or abs(images[0].image.width - images[0].image.height) > 40:
        return None
    boxes = picture_boxes(page)
    if len(boxes) != 1:
        return None
    img = images[0].image.convert("RGBA")
    sheet = Image.new("RGBA", (img.width + 40, img.height + 40), "white")
    sheet.alpha_composite(img, (20, 20))
    gray = sheet.convert("L").resize((sheet.width * PICTURE_SCALE, sheet.height * PICTURE_SCALE), Image.LANCZOS)
    grids = [g["rows"] for g in listener_grid.find_grids(np.asarray(gray, dtype=np.uint8)) if g["rows"]]
    if len(grids) != 1:
        return None
    grid, (x0, y0, x1, y1) = grids[0], boxes[0]
    cols, rows = len(grid[0]), len(grid)
    return grid, [x0 + (x1 - x0) * i / cols for i in range(cols + 1)], [y1 - (y1 - y0) * i / rows for i in range(rows + 1)]


def picture_boxes(page):
    """[(x0, y0, x1, y1)] each picture of the page is placed at: the unit square under the matrix set when it is shown."""
    from pypdf.generic import ContentStream
    shown = {k for k, v in (page.get("/Resources", {}).get("/XObject") or {}).items()
             if v.get_object().get("/Subtype") == "/Image"}
    out, ctm, stack = [], [1, 0, 0, 1, 0, 0], []
    for operands, op in ContentStream(page.get_contents(), page.pdf).operations:
        if op == b"q":
            stack.append(ctm)
        elif op == b"Q" and stack:
            ctm = stack.pop()
        elif op == b"cm":
            ctm = pdf_matrix.mul([float(v) for v in operands], ctm)
        elif op == b"Do" and operands[0] in shown:
            a, b, c, d, e, f = ctm
            xs, ys = (e, e + a, e + c, e + a + c), (f, f + b, f + d, f + b + d)
            out.append((min(xs), min(ys), max(xs), max(ys)))
    return out


def own_size(runs, size):
    """A test for a run of the clue list under a heading whose clues are set
    in a size of their own (1763: Across in 9pt, Down in 8pt)."""
    lists = []
    for _p, hx, hy, _s, heading in runs:
        if not clue_text.exact_heading(heading):
            continue
        below = collections.Counter()
        for _q, x, y, s, t in runs:
            if -10 < x - hx < 150 and 0 < hy - y < 60:
                below[round(s, 1)] += len(t.strip())
        if below and 0.6 <= abs((own := below.most_common(1)[0][0]) - size) < 2.6:
            lists.append((hx, hy, own))
    # Below its heading, or anywhere in a later column the list runs on into.
    return lambda r: any((-10 < r[1] - hx < 150 and r[2] < hy or r[1] - hx >= 150) and abs(r[3] - own) < 0.6
                         for hx, hy, own in lists)


def lone_opening(run, near, size):
    """One whole clue set a point off among the others (2408's 1 across):
    number, words and count, a line above or below a clue-sized one."""
    _p, x, y, s, t = run
    return abs(s - size) < 1.6 and bool(re.match(r"\s*\*?\s*\d{1,2}\s+\S", t) and ENUM_END.search(t)) \
        and any(abs(c[1] - x) < 8 and 0 < abs(c[2] - y) < 14 for c in near)


def column_lines(runs, size, skip):
    """The page's lines of clue-sized type in reading order: columns left to
    right, each top to bottom. A column starts where a line's left edge sits
    60pt or more right of the last column's. `skip` drops runs by position."""
    near = [r for r in runs if abs(r[3] - size) < 0.6]
    under = own_size(runs, size)
    # A clue's number can be set a point larger than its words (2434's "2 "),
    # hard against them on their line.
    runs = [r for r in runs if (abs(r[3] - size) < 0.6 or clue_text.exact_heading(r[4])
                                or re.fullmatch(r"\*?\s*\d{1,2}\s*", r[4]) and abs(r[3] - size) < 1.6
                                and any(abs(c[2] - r[2]) < 1.5 and 0 < c[1] - r[1] < 20 for c in near)
                                or under(r) or lone_opening(r, near, size))
            and not skip(r[1], r[2])]
    starts = []
    for x in sorted(r[1] for r in runs):
        if not starts or x - starts[-1][-1] > 60:
            starts.append([x])
        else:
            starts[-1].append(x)
    edges = [s[0] for s in starts]
    # A clue's italic words can fill the gutter, so two columns read as one
    # (2091): a column also starts at a clue heading, its numbers hung left.
    for x in sorted(r[1] for r in runs if clue_text.exact_heading(r[4])):
        if all(not -30 < x - e < 60 for e in edges):
            edges = sorted([*edges, x - 8])
    cols = collections.defaultdict(lambda: collections.defaultdict(list))
    for _p, x, y, _s, t in runs:
        c = max(i for i, e in enumerate(edges) if e <= x + 0.1)
        cols[c][round(y)].append((x, t))
    out = []
    for c in sorted(cols):
        merged = []
        for y in sorted(cols[c], reverse=True):
            # A heading is a line of its own, whatever is set level with it
            # (2091's "DOWN" beside the end of 34 across).
            if merged and merged[-1][0] - y <= 1.5 \
                    and not any(clue_text.exact_heading(t) for _x, t in [*merged[-1][1], *cols[c][y]]):
                merged[-1][1].extend(cols[c][y])
            else:
                merged.append((y, list(cols[c][y])))
        for y, parts in merged:
            out.append((c, y, clue_text.mac_ligatures(
                re.sub(r"\s+", " ", " ".join(t for _x, t in sorted(parts))).strip())))
    return out


def text_turn(page, reader):
    """Quarter turns (0-3, counterclockwise) the page's text is set at in its
    content stream: the direction of each shown string's baseline, weighted
    by its length, ctm and text matrix together."""
    from pypdf.generic import ContentStream
    contents = page.get_contents()
    if contents is None:
        return 0
    votes = collections.Counter()
    ctm, stack, tm = [1, 0, 0, 1, 0, 0], [], [1, 0, 0, 1, 0, 0]
    for operands, op in ContentStream(contents, reader).operations:
        try:
            if op == b"q":
                stack.append(ctm)
            elif op == b"Q" and stack:
                ctm = stack.pop()
            elif op == b"cm":
                ctm = pdf_matrix.mul([float(v) for v in operands], ctm)
            elif op == b"BT":
                tm = [1, 0, 0, 1, 0, 0]
            elif op == b"Tm":
                tm = [float(v) for v in operands]
            elif op in (b"Tj", b"TJ", b"'", b'"'):
                parts = operands[0] if op == b"TJ" else [operands[-1]]
                n = sum(len(str(v)) for v in parts if not (isinstance(v, (int, float)) or hasattr(v, "as_numeric")))
                dx = tm[0] * ctm[0] + tm[1] * ctm[2]
                dy = tm[0] * ctm[1] + tm[1] * ctm[3]
                if n and (dx or dy):
                    votes[round(math.atan2(dy, dx) / (math.pi / 2)) % 4] += n
        except (ValueError, TypeError, IndexError):
            continue
    return votes.most_common(1)[0][0] if votes else 0


def upright(data):
    """The PDF with its page turned so the text reads left to right: the
    page's /Rotate applied to the content, then any quarter turn the text is
    set at (2482's landscape page is drawn sideways by a cm matrix, with no
    /Rotate at all, so its glyph sizes and positions read nonsense). The
    same bytes when it is already upright."""
    import pypdf
    from pypdf.generic import RectangleObject
    reader = pypdf.PdfReader(io.BytesIO(data))
    if not reader.pages:
        return data
    # pypdf 7 refuses to change the content of a page no writer owns
    writer = pypdf.PdfWriter()
    page = writer.add_page(reader.pages[0])
    spun = int(page.get("/Rotate") or 0) % 360
    if spun:
        page.transfer_rotation_to_content()
    turn = text_turn(page, writer)
    if not turn and not spun:
        return data
    if turn:
        box = page.mediabox
        w, h = float(box.width), float(box.height)
        # turn the content clockwise by `turn` quarter turns, back to upright
        a, b, c, d = [(1, 0, 0, 1), (0, -1, 1, 0), (-1, 0, 0, -1), (0, 1, -1, 0)][turn]
        e = {0: 0, 1: 0, 2: w, 3: h}[turn]
        f = {0: 0, 1: w, 2: h, 3: 0}[turn]
        page.add_transformation(pypdf.Transformation((a, b, c, d, e, f)))
        nw, nh = (h, w) if turn % 2 else (w, h)
        for key in ("mediabox", "cropbox", "trimbox", "bleedbox", "artbox"):
            setattr(page, key, RectangleObject([0, 0, nw, nh]))
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def visible_runs(runs, data):
    """The runs that lie inside their page's crop box. A press PDF can hold a
    neighbouring article's text outside the box it shows (1800's Observer page
    carries a travel column at y 1000+ beside a 15 x 15 grid cropped to 600),
    which would be read as the puzzle's preamble. A page with no usable box
    keeps all its runs."""
    import pypdf
    try:
        pages = pypdf.PdfReader(io.BytesIO(data)).pages
        boxes = [tuple(float(v) for v in pg.cropbox) for pg in pages]
    except Exception:
        return runs
    out = []
    for run in runs:
        page, x, y = run[0], run[1], run[2]
        if page < len(boxes):
            x0, y0, x1, y1 = boxes[page]
            if not (x0 - 2 <= x <= x1 + 2 and y0 - 2 <= y <= y1 + 2):
                continue
        out.append(run)
    return out


def read_pdf(data):
    """{"number", "preamble", "grid", "printed", "lines"} of a printable PDF."""
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    turned = upright(data)
    # upright() rewrites a turned page's boxes to its own size, so the crop box
    # of a rotated page no longer says what the press showed: filter only a
    # page left as it came (the 1800 Observer page is upright).
    crop = turned is data
    data = turned
    text, ops = fpp.ops_of(data)
    if not text.strip():
        return None     # a scan: the page is one image
    runs = lp.text_runs(data)
    runs = overprinted_once(mac_punctuation(visible_runs(runs, data) if crop else runs))
    # The heading is the largest "Azed No. n" on the page: the competition
    # rules' "to Azed No. n, PO Box ..." and the prizewinners are set small.
    # A run that opens with it comes first: 2482's text is all one size, and
    # its notes "to mark Azed No. 2,500" are not its heading "No. 2,482 Plain".
    title = max(((bool(re.match(r"(?i)\s*(?:Azed\s+)?No\.?\s*\d{1,2},?\d{3}", t)), s, t)
                 for _p, _x, _y, s, t in runs if re.search(r"(?i)(?:Azed\s+|^\s*)No\.?\s*\d{1,2},?\d{3}", t)
                 and not re.search(r"(?i)solution|prizewinners", t)), default=(0, 0, ""))[2].strip()
    m = re.search(r"(?i)No\.?\s*(\d{1,2},?\d{3})", title)
    number = int(m.group(1).replace(",", "")) if m else None
    found = read_bars(segments(ops)) or picture_bars(data)
    if not found:
        return {"number": number, "preamble": "", "title": title, "grid": None,
                "printed": {}, "lines": {}}
    grid, xs, ys = found
    printed = {}
    for _p, x, y, size, t in runs:
        if re.fullmatch(r"\d{1,3}", t.strip()) and xs[0] < x < xs[-1] and ys[-1] < y < ys[0]:
            cx = max(i for i in range(len(xs) - 1) if xs[i] <= x + 1)
            cy = max(i for i in range(len(ys) - 1) if ys[i] >= y - 1)
            printed.setdefault((cy, cx), t.strip())
    # Clue type is the size most of the page's letters are set in.
    sizes = collections.Counter()
    for _p, _x, _y, s, t in runs:
        sizes[round(s, 1)] += len(t.strip())
    size = sizes.most_common(1)[0][0] if sizes else 7.5
    lines = column_lines(runs, size, lambda x, y: xs[0] - 5 < x < xs[-1] + 5 and ys[-1] - 5 < y < ys[0] + 5)
    # A heading that says "Plain" has no instructions to read: text above
    # its ACROSS is a notice (2498's postponed lunch), not a preamble.
    pre = "" if re.search(r"(?i)\bPlain\b", title) else pdf_preamble(runs, lines, size, xs, ys)
    return {"number": number, "preamble": pre, "note": chambers_note(runs), "title": title,
            "grid": grid, "printed": printed, "lines": sections(lines)}


def mac_punctuation(runs):
    """The runs with Mac Roman's characters put right (clue_text.MAC_PUNCTUATION):
    some pages are set in that encoding, so "Santa's helpers - seamen" reads
    "SantaÕs helpers Ð seamen" through cp1252. Each is turned where it is
    garbled and not a real letter (clue_text.mac_punctuation), page by page
    or not, so a dash alone on a page is read too."""
    return [(p, x, y, s, clue_text.mac_punctuation(t)) for p, x, y, s, t in runs]


def overprinted_once(runs):
    """The runs with bold-by-overprinting undone: a run whose text begins
    another run's at the same spot ("2 Letters Latent" under "2 Letters
    Latent From the answer ...") or repeats it is dropped."""
    at = collections.defaultdict(set)
    for r in runs:
        at[(r[0], round(r[1]), round(r[2]))].add(r[4].strip())
    out, seen = [], set()
    for r in runs:
        key, t = (r[0], round(r[1]), round(r[2])), r[4].strip()
        if (t and any(o != t and o.startswith(t) for o in at[key])) or (key, t) in seen:
            continue
        seen.add((key, t))
        out.append(r)
    return out


#: A row of a Playfair word square printed beside the instructions ("E S T I C").
SQUARE_ROW = re.compile(r"(?<!\S)(?:[A-Z] ){4}[A-Z](?!\S)")
#: The competition entry form's labels, printed under the grid.
FORM_LABELS = re.compile(r"^(?:(?:Name|Address|Post ?code)\s*)+$", re.I)


def full_width(lines):
    """`lines` (column_lines' (column, y, text)) with a column whose lines all
    sit within the previous column's height merged into it line by line: a
    preamble set the full width of the page, which column_lines cut in two
    where a line's right part starts past its 60pt gap ("...a clue to 37" +
    "37 (a word in the quotation) in the style"). A number overprinted at
    the cut is kept once."""
    cols = []
    for c in sorted({c for c, _y, _t in lines}):
        mine = [ln for ln in lines if ln[0] == c]
        last = cols[-1] if cols else None
        if last and min(y for _c, y, _t in last) - 2 <= min(y for _c, y, _t in mine) \
                and max(y for _c, y, _t in mine) <= max(y for _c, y, _t in last) + 2:
            for _c, y, t in mine:
                i = min(range(len(last)), key=lambda k: abs(last[k][1] - y))
                if abs(last[i][1] - y) <= 2:
                    left = last[i][2]
                    first, _, rest = t.partition(" ")
                    if left.split(" ")[-1] == first.rstrip(",.;:") and first[:1].isdigit():
                        t = left.rsplit(" ", 1)[0] + " " + t if rest else left
                    else:
                        t = f"{left} {t}"
                    last[i] = (last[i][0], last[i][1], t)
                else:
                    last.append((last[i][0], y, t))
            last.sort(key=lambda ln: -ln[1])
        else:
            cols.append(mine)
    return [ln for col in cols for ln in col]


def lines_above(runs, first, below):
    """The lines standing straight above `first`, a preamble's first line read ((column, y, text)), at its own left
    edge and spacing and under the grid's foot `below`, top first: 2272 sets the opening line half a point smaller
    than the rest, which the clue-sized lines leave out."""
    _c, y, text = first
    at = next((r for r in runs if r[0] == 0 and round(r[2]) == y and text.startswith(r[4].strip()[:12])), None)
    out = []
    while at:
        at = next((r for r in runs if r[0] == 0 and abs(r[1] - at[1]) < 2 and 0 < r[2] - at[2] < 1.4 * at[3]
                   and r[2] < below and 0 < abs(r[3] - at[3]) < 1.1 and re.search(r"[a-z]{2}", r[4])
                   and not FORM_LABELS.match(r[4].strip())), None)
        if at:
            out.insert(0, (first[0], round(at[2]), at[4].strip()))
    return out


def chambers_note(runs):
    """What the footer "The Chambers Dictionary (2014) is recommended." goes on to say ("It does not give two familiar
    proper names or the common collocation at 25 Down"), "" for the line alone: instructions the page prints under
    its clues, not above them."""
    for start in runs:
        if start[0] == 0 and re.match(r"(?i)\s*(?:the\s+)?chambers dictionary \(\d{4}\)", start[4]):
            break
    else:
        return ""
    lines = collections.defaultdict(list)
    for r in runs:
        if r[0] == 0 and start[1] - 3 < r[1] < start[1] + 250 and r[2] <= start[2] + 1 and abs(r[3] - start[3]) < 1.1:
            lines[round(r[2])].append(r)
    text, y = "", start[2]
    for at in sorted(lines, reverse=True):
        line = sorted(lines[at], key=lambda r: r[1])
        if abs(line[0][1] - start[1]) > 3:
            continue        # another column's
        words = " ".join(r[4].strip() for r in line)
        if y - at > 1.5 * start[3] or CLUE_START.match(words) and ENUM_END.search(words):
            break
        text = text[:-1] + words if text.endswith("-") else f"{text} {words}"
        y = at
    # Bold numbers are set twice over ("34 34"), and one footer says "is recommended" twice (1857).
    text = re.sub(r"\b(\d+) \1\b", r"\1", clue_text.mac_ligatures(re.sub(r"\s+", " ", text).strip()))
    note = CHAMBERS.sub("", text.replace("is recommended is recommended", "is recommended")).strip()
    return "" if re.search(r"(?i)\bsee preamble\b", note) or len(note.split()) < 4 else note


def instructions(copy):
    """The copy's instructions as a puzzle's preamble holds them: those printed above the clues without the line on
    which Chambers to use, then what the page's footer adds to that line."""
    pre, note = CHAMBERS.sub("", copy["preamble"] or "").strip(), copy.get("note") or ""
    return f"{pre} {note}".strip() if note not in pre else pre


def pdf_preamble(runs, lines, size, xs, ys):
    """A special's instructions off its PDF: the clue-sized lines read before
    the ACROSS heading (since ~2016 they run on under the grid and into the
    next column), else the lines set in smaller type under the grid, above an
    ACROSS heading in that column (~2006-2015). A word square's letter rows
    printed beside the text go after it, a row a line. "" for none."""
    head = []
    for line in lines:
        if clue_text.exact_heading(line[2]):
            break
        if not FORM_LABELS.match(line[2]):
            head.append(line)
    if head:
        head = lines_above(runs, head[0], ys[-1]) + head
    head = [t for _c, _y, t in full_width(head)]
    if not head:
        # The clue list's own heading, under the grid: the solution box's notes print another higher up (1914).
        across = [(x, y) for p, x, y, _s, t in runs
                  if p == 0 and xs[0] - 15 < x < xs[-1] and re.fullmatch(r"(?i)a\s*c\s*r\s*o\s*s\s*s", t.strip())]
        ax, ay = max(across, key=lambda a: a[1], default=(None, None))
        if ax is not None:
            under = [r for r in runs if r[0] == 0 and ay < r[2] < ys[-1] - 5 and xs[0] - 15 < r[1] < xs[-1]
                     and abs(r[3] - size) >= 0.6 and r[3] > 5 and r[4].strip()]
            if under:
                small = collections.Counter(round(r[3], 1) for r in under).most_common(1)[0][0]
                head = [t for _c, _y, t in full_width(column_lines(under, small, lambda x, y: False))
                        if not FORM_LABELS.match(t)]
    # A square row read into a line of text ("I doing K B D F H double duty").
    square = [row for t in head for row in SQUARE_ROW.findall(t)]
    text = ""
    for t in (SQUARE_ROW.sub(" ", t).strip() for t in head):
        if not t:
            continue
        if text.endswith("-") and not text.endswith(" -") and t[:1].islower():
            text = text[:-1] + t
        else:
            text = f"{text} {t}" if text else t
    text = re.sub(r"\s+", " ", text).strip()
    # (the fl and fi ligatures set as ß and Þ are read in column_lines)
    return text + "".join("\n" + r.replace(" ", "") for r in square) if text else ""


def split_numbers(printed, starts):
    """{cell: number}. Cell numbers side by side can come out of the text as
    one string ("89" on 8's cell where 9 starts the next, "345" across three),
    or as the digits split across two cells ("91" and "0" for 9 and 10): such
    strings are taken as the grid's numbers when the grid's own numbering reads
    so and the cells run into hold no number of their own."""
    out = {}
    for (y, x), t in sorted(printed.items()):
        if (y, x) in out:
            continue
        run, joined, nxt = [], "", x
        while (y, nxt) in starts and len(joined) < len(t) and (nxt == x or (y, nxt) not in printed):
            run.append((y, nxt))
            joined += str(starts[(y, nxt)])
            nxt += 1
        a, b = starts.get((y, x)), starts.get((y, x + 1))
        after = printed.get((y, x + 1))
        if len(run) > 1 and joined == t:
            out.update({cell: starts[cell] for cell in run})
        elif a is not None and b is not None and after is not None and t + after == f"{a}{b}":
            out[(y, x)], out[(y, x + 1)] = a, b
        else:
            out[(y, x)] = int(t)
    return out


#: "34 In re Kelly ... (7) 1 Del Boy's first ... (5)": two whole clues on a line, the second the list's first.
LEVEL_CLUES = re.compile(r"^(\d{2}\s.*?\(\d[^()]*\))\s+(1\s+\S.*)$")


def sections(lines):
    """{"across": [line...], "down": [...]}: each heading's lines, read on
    through the columns until the next heading. The previous puzzle's notes
    print "Across 1, ..." on one line, which is no heading."""
    out, way = {"across": [], "down": []}, None
    for _c, _y, t in lines:
        # The last across clue set level with the first down one reads after "DOWN", on its line (2110).
        if way == "down" and not out[way] and (m := LEVEL_CLUES.match(t)):
            out["across"].append(m.group(1))
            t = m.group(2)
        if clue_text.exact_heading(t):
            way = clue_text.exact_heading(t).lower()
            continue
        if way:
            out[way].append(t)
    return out


# ------------------------------------------------------------------ the clues

#: A "*" before a clue's number marks the clue ("*6 Haircut", the competition word): it is kept
#: on the text (opened).
CLUE_START = re.compile(r"^(?:(\*)\s*)?(\d{1,2})(?![\d,.;])\s*(?![\d,;])(\S.*)$")
#: A count read glued to the clue's last word, its bracket unclosed:
#: "centrepiece(10,3words". Stays here: it needs the count the page's readers voted.
GLUED_COUNT = re.compile(r"\s*\((\d+),\s*(\d)\s*words?\)?\s*$")
ENUM_END = re.compile(r"\(([^()]*\d[^()]*)\)\s*$")
OPEN_COUNT = re.compile(r"\(\d{1,2},$")
#: A PDF text layer is exact, so "6)" is a lost "(" ; a scan's "12)" may be 12 or 2, which clue_text.mend_count refuses.
LOST_BRACKET = re.compile(r"\s(\d{1,2}(?:[,\-]\s?\d{1,2})*(?:,\s*(?:\d|two|three)\s+words)?)\)\s*$")
#: A clue that opens with a figure ("18 50% of academic institutions ..."): CLUE_START
#: refuses a digit after the number, so it is taken only for the light the grid expects next.
NUMBERED_CLUE = re.compile(r"^(?:(\*)\s*)?(\d{1,2})\s+(\d\S*(?:\s.*)?)$")


#: A clue shared with a linked light ("25, 1 Across Dog going berserk (9)"): it
#: opens the first number's clue, the other light printing "See 25".
LINKED_CLUE = re.compile(r"^(?:(\*)\s*)?(\d{1,2}), \d{1,2} (?:[Aa]cross|[Dd]own)\s+(\S.*)$")


def opened(line):
    """(number, clue text) of a line that opens a clue, the number's "*" moved onto the text; else None."""
    m = CLUE_START.match(line) or NUMBERED_CLUE.match(line) or LINKED_CLUE.match(line)
    return (int(m.group(2)), (m.group(1) or "") + m.group(3)) if m else None


def bracketed(text):
    """`text` with a closing count's lost "(" put back ("You can't that! 6)",
    "(left out) 12, 2 words)"): a ")" at its end that no "(" opened."""
    if text.count(")") > text.count("("):
        return LOST_BRACKET.sub(r" (\1)", text)
    return text


def clue_list(lines, wanted):
    """{(number, direction): clue text} read off each section's lines: a line
    opens a clue only when it starts with the next light the grid numbers in
    that direction, and a clue ends at its closing count, so the notes, form
    lines and footers between clues fall away. A direction's last light the
    page never numbers rightly (34 printed "24") takes the one numbered line
    left over after its last read clue, when that line closes with a count."""
    out = {}
    for way in ("across", "down"):
        expect = sorted(n for n, d in wanted if d == way)
        current, orphans = None, []
        for i, line in enumerate(lines.get(way, [])):
            # The next box's heading, set beside a clue's middle line (2330).
            if SOLUTION_HEAD.match(line):
                continue
            # The section's first line, its "1" set as a capital I (2119).
            if not i and expect[:1] == [1] and line.startswith("I "):
                line = "1" + line[1:]
            # A count broken after its comma ("(12," / "2 words)", 2317) goes on: its "2" opens no clue.
            m = None if current and OPEN_COUNT.search(out[current]) else opened(line)
            if m and expect and m[0] == expect[0]:
                current = (expect.pop(0), way)
                out[current] = m[1]
                orphans = []
            elif m and ENUM_END.search(m[1]) and (current is None or ENUM_END.search(out[current])):
                orphans.append(m[1])
            elif current and not ENUM_END.search(out[current]):
                gap = "" if out[current].endswith("-") and not out[current].endswith(" -") else " "
                out[current] = f"{out[current]}{gap}{line}"
            if current:
                out[current] = bracketed(out[current])
            if current and ENUM_END.search(out[current]) and not expect:
                current = None
        if len(expect) == 1 and len(orphans) == 1 and (expect[0], way) not in out:
            out[(expect[0], way)] = orphans[0]
        if any(k[1] == way for k in wanted if k not in out):
            for key, text in clue_sequence(lines.get(way, []), way, sorted(n for n, d in wanted if d == way)).items():
                out.setdefault(key, text)
    return {k: re.sub(r"\s+", " ", v).replace(" ,", ",").strip() for k, v in out.items()}


#: The words a clue left out of the copy carries until assemble() files it as missing.
LEFT_OUT = "The copy prints no clue here"


#: The heading of the previous puzzle's solution box, which a column break can leave between two clues (2012).
SOLUTION_HEAD = re.compile(r"(?i)AZED\s+(?:No\.?\s*)?\d,\d{3}\s+sol")
#: How a special's light the paper leaves unclued by design is filed (a CLUE_NUMBER_WRONG row "5 See preamble").
POINTER = "See preamble"


def renumbered(pid, lines, lights):
    """(`lines` with the clues of `pid`'s CLUE_NUMBER_WRONG rows numbered as their lights are, and the clues the copy
    leaves out put in their place; {light: the clue filed} of those with no words of their own: a missing clue,
    or a special's pointer to its preamble, "See preamble"). None, {} when a row is not of this copy: its
    light is not in the grid, or its line is not printed exactly once."""
    rows = {eid: row for (row_pid, eid), row in CLUE_NUMBER_WRONG.items() if row_pid == pid}
    if not rows:
        return lines, {}
    out, wordless = {way: list(ls) for way, ls in lines.items()}, {}
    for eid, (was, belongs, _why) in rows.items():
        n, way = eid.split("-")
        light = (int(n), way)
        if light not in lights or was is not None and lines.get(way, []).count(was) != 1:
            return None, {}
        if was is not None:
            out[way][lines[way].index(was)] = belongs
        elif belongs in (None, f"{n} {POINTER}"):
            moved = {row[0] for other, row in rows.items() if other.endswith(way)}      # printed here, another light's
            if any((m := opened(t)) and m[0] == int(n) and t not in moved for t in lines.get(way, [])):
                return None, {}     # the copy prints a clue for it
            wordless[light] = {"missing": True} if belongs is None else {"text": POINTER}
    for eid, (was, belongs, _why) in rows.items():
        n, way = eid.split("-")
        if was is None:
            after = [i for i, t in enumerate(out[way]) if (m := opened(t)) and m[0] > int(n)
                     and (m[0], way) in lights and (not i or ENUM_END.search(out[way][i - 1]) or SOLUTION_HEAD.match(out[way][i - 1]))]
            line = belongs if (int(n), way) not in wordless else f"{n} {LEFT_OUT} ({len(lights[(int(n), way)])})"
            out[way].insert(after[0] if after else len(out[way]), line)
    return out, wordless


def renumbered_scan(pid, clues, lights):
    """A scan's `clues` ({light: text}) with `pid`'s CLUE_NUMBER_WRONG rows put right, as renumbered does a text
    copy's lines; None when a row is not of this copy, or its clue is already on the light it belongs to. Only a
    clue printed under another number: a scan files no left-out clue."""
    out = dict(clues)
    for (row_pid, eid), (was, belongs, _why) in CLUE_NUMBER_WRONG.items():
        if row_pid != pid:
            continue
        n, way = eid.split("-")
        light, (old, text) = (int(n), way), opened(was or "") or (0, "")
        if light not in lights or (old, way) in lights or clues.get((old, way)) != text or not text \
                or clues.get(light) or belongs != f"{n} {text}":
            return None
        del out[(old, way)]
        out[light] = text
    return out


def clue_sequence(lines, way, wanted):
    """{(number, way): clue text} when the page's clues, read in order, are as
    many as the grid's lights and at most two carry a number other than
    their light's; else {}. The Guardian's copies
    misprint a clue's number now and then ("23" for 33, "26 25" for 25 26): the
    order of the clues is the order of the lights, and the enumeration check
    that follows holds any wrong pairing, each count against its light's length."""
    clues = []
    for line in lines:
        m = opened(line)
        if m and (not clues or ENUM_END.search(clues[-1][1])):
            clues.append(list(m))
        elif clues and not ENUM_END.search(clues[-1][1]):
            gap = "" if clues[-1][1].endswith("-") and not clues[-1][1].endswith(" -") else " "
            clues[-1][1] = f"{clues[-1][1]}{gap}{line}"
        if clues:
            clues[-1][1] = bracketed(clues[-1][1])
    if len(clues) != len(wanted) or not all(ENUM_END.search(t) for _n, t in clues):
        return {}
    if sum(n != wanted[i] for i, (n, _t) in enumerate(clues)) > 2:
        return {}
    return {(wanted[i], way): t for i, (_n, t) in enumerate(clues)}


#: Reviews (or couplets) of one size whose counts fit their lights before one whose count does not is taken for another.
REVIEWS = 5
#: A pair's counts, one with its words in brackets of their own (2202's "(8 (2 words), 5)").
NESTED_COUNT = re.compile(r"\((?=.*\(\d words?\))(\d{1,2}(?:\s*\(\d words?\))?(?:,\s*\d{1,2}(?:\s*\(\d words?\))?)*)\)\s*$")


#: One light's share of a joint count: its number, with its words where the count names them.
COUNT_SHARE = re.compile(r"\d{1,2}(?:\s*\(\d words?\))?")


def joint_shares(text, group):
    """{light: `text` closing on its own count} for the lights `group` whose one
    printed count ("(7, 5)", "(8 (2 words), 5)") counts them in order: the
    text stands on every light, each carrying its own number, since each light
    holds an answer of its own. A printed number that is not its light's stays
    as printed (a source_rows.PRINTED_COUNT_WRONG row says what it counts)."""
    count = ENUM_END.search(text) or NESTED_COUNT.search(text)
    head = text[:count.start()].rstrip()
    shares = [re.sub(r"\s*\((\d words?)\)", r", \1", part) for part in COUNT_SHARE.findall(count.group(1))]
    return {k: f"{head} ({share})" for k, share in zip(group, shares, strict=True)}


def review_clues(clues, lights):
    """`clues` with each mini-review's text whole on every light it clues. A
    "Summer Reading" special (No 2,350) prints one continuous review for three
    answers, its lines opening on the three clue numbers and its one count
    "(7, 5, 9)" closing the third: clue_list read each line as a clue of its
    own, so the first two lights held a fragment with no count. A clue closing
    on a count of n >= 2 numbers that equal the lengths of its light and the
    n-1 lights before it in the direction, each of those clued with no count,
    is such a review's end: the n texts are joined, and each light carries all
    of it with its own number of the count (joint_shares). In a list that has REVIEWS of n such, the rest of n are joined
    though a printed number is not its light's (2202's couplets: "(8, 2)" for
    lights of 8 and 4), each number kept as printed. Nothing else changes."""
    out, exact, loose = dict(clues), collections.Counter(), []

    def join(group):
        text = ""
        for k in group:
            gap = "" if text.endswith("-") and not text.endswith(" -") else " "
            text = f"{text}{gap}{clues[k]}" if text else clues[k]
        # The joined text skips the importer's clue tidying: quotes and
        # dashes are stored straight and house.
        out.update(joint_shares(dashes.normal(quotes.straight(text)), group))

    for way in ("across", "down"):
        keys = sorted(k for k in clues if k[1] == way)
        for i, key in enumerate(keys):
            count = ENUM_END.search(clues[key]) or NESTED_COUNT.search(clues[key])
            nums = re.findall(r"\d+", re.sub(r"\(\d words?\)", "", count.group(1))) if count else []
            if len(nums) < 2 or len(nums) > i + 1 or "," not in count.group(1):
                continue
            group = keys[i - len(nums) + 1:i + 1]
            if any(ENUM_END.search(clues[k]) for k in group[:-1]):
                continue
            if [len(lights[k]) for k in group] == [int(n) for n in nums]:
                exact[len(nums)] += 1
                join(group)
            else:
                loose.append(group)
    for group in loose:
        if exact[len(group)] >= REVIEWS:
            join(group)
    return out


#: "(5, 2 words or 1)": the count, and its words. Azed's own print notation, not an OCR slip.
LOOSE_WORDS = re.compile(r"\(\s*(\d{1,2})\s*,\s*\d\s+words?\s+or\s+\d\s*\)\s*$")


#: "(11, 3 words, apostrophe)": Azed's own print notation.
APOSTROPHE_COUNT = re.compile(r"\((\d{1,2}),\s*(?:(\d)\s*words?,\s*)?apostrophe\)\s*$")


#: What follows a count on its line when the next box's heading or the footer ran into it (a count whose bracket the
#: paper never closed too: 1812's "(40 The Chambers ..."), or the dots that run on into the next clue (2502).
AFTER_COUNT = re.compile(r"(\)\s*|\(\d{1,2}\s+)(?:\u2026|\u00c9$|;?\s*AZED\s+(?:No\.?\s*)?[\d,]+\s+Solution\b.*|The Chambers Dictionary\b.*)$")


def whole_count(text):
    """`text` with the closing count's own print slips mended: a doubled or
    lost ")", a "." for the "," before the words, a count of words with no
    number ("(10, words)" keeps its text; only the total is read)."""
    text = AFTER_COUNT.sub(r"\1", text).rstrip()
    text = re.sub(r"(\(\d{1,2}(?:[,\-]\d{1,2})*\))\)+$", r"\1", text)
    text = re.sub(r"(\(\d{1,2}(?:[,\-]\d{1,2})*)$", r"\1)", text)
    return re.sub(r"\((\d{1,2})\.\s*(\d words?\))$", r"(\1, \2", text)


def entry_of(key, text, answers):
    """A clue record as tools/azed_puzzles.py's parser writes one."""
    text = LOOSE_WORDS.sub(r"(\1)", whole_count(text))
    text = re.sub(r"(?i)\bapos-\s?trophe\)\s*$", "apostrophe)", text)     # the line broke "apos-trophe"
    text = bracketed(text)
    apos = APOSTROPHE_COUNT.search(text)
    noted = re.search(r"\((\d{1,2}),\s*(?:\d\s*)?(?:x?words?|abbrev\w*-?\w*)(?:,\s*abbrev\w*-?\w*)?\)\s*$", text)
    m = azed_puzzles.FIGURE_WORDS.search(text)
    if apos and not apos.group(2):
        enum = apos.group(1)    # "(5, apostrophe)": the count, its words not printed
    elif apos and int(apos.group(2)) in azed_puzzles.SPELT:
        text = (f"{text[:apos.start()].rstrip()} ({apos.group(1)}, "
                f"{azed_puzzles.SPELT[int(apos.group(2))]} words, apostrophe)")
        enum = apos.group(1)
    elif m and int(m.group(2)) in azed_puzzles.SPELT:
        text = f"{text[:m.start()].rstrip()} ({m.group(1)}, {azed_puzzles.SPELT[int(m.group(2))]} words)"
        enum = m.group(1)
    else:
        e = ENUM_END.search(text) or NESTED_COUNT.search(text)
        enum = re.sub(r"\s", "", e.group(1)) if e else None
        if e and not re.fullmatch(r"\d+(?:[,\-]\d+)*", enum):
            # "(10, words)", "(5, 2 words, abbrevia-tion)": the total is the count.
            enum = noted.group(1) if noted else re.sub(r"\(\d+words?\)", "", enum) if NESTED_COUNT.search(text) else None
    return {"number": key[0], "direction": key[1], "answer": answers.get(key),
            "clue": text, "enumeration": enum}


# ------------------------------------------------------------------ filing

def blog_records():
    """{number: parsed fifteensquared record} for numbers one post claims."""
    path = azed_puzzles.CACHE / "parsed.jsonl"
    if not path.exists():
        return {}
    recs = [json.loads(line) for line in downloads.read_text(path).split("\n") if line]
    claims = collections.Counter(r["number"] for r in recs)
    return {r["number"]: r for r in recs if claims[r["number"]] == 1}


# ------------------------------------------------------------------ the scans

#: Voted readings of the scanned copies, one {number}.json each, keyed by the
#: copy's sha and SCAN_VERSION: bump it when the reading below changes.
SCAN_STORE = CACHE / "scans"
SCAN_VERSION = 4
#: The 2006-08 scans are ~750px wide, too small for the readers' detector:
#: upscaled 2x, the vote agrees on 32 of No 1820's 36 clues, not 21.
SCAN_SCALE = 2
#: How alike a clue on a light the grid lacks must be to a grid light's
#: clue to be its copy under a misread number (al.CORROBORATE).
PHANTOM_COPY = 0.7
FOOTER = re.compile(r"(?i)\s*the\s+chambers\s+dictionary\b.*$")


def page_image(path):
    """The copy's page as a PIL image: a scanned PDF's largest image, or the
    copy itself when the router served an image. None when it has neither."""
    from PIL import Image, UnidentifiedImageError
    data = downloads.read_bytes(path)
    if data[:4] != b"%PDF":
        try:
            return Image.open(io.BytesIO(data)).convert("RGB")
        except UnidentifiedImageError:
            return None
    import pypdf
    imgs = [i.image for page in pypdf.PdfReader(io.BytesIO(data)).pages[:1] for i in page.images]
    return max(imgs, key=lambda i: i.width * i.height).convert("RGB") if imgs else None


def can_ocr():
    """Whether a clue reader answers here: the desktop (OCR_REMOTE) or a local RapidOCR."""
    import ocr_remote
    return bool(ocr_remote.hosts()) or importlib.util.find_spec("rapidocr") is not None


#: Clues read again, each off its own crop, and agreed by two readers, for the ones the page vote left blank:
#: "number clue text letter_count readers", tab-separated, clue as "26a", text "" where still unagreed.
REREAD = CACHE / "reread.tsv"


def reread_clues(number):
    """{light: "text (count)"} REREAD gives No `number`, past scan_copy's filters: they hold a page read's
    doubtful words, and these are agreed, misprints ("peform") and all."""
    if not REREAD.exists():
        return {}
    rows = (line.split("\t") for line in REREAD.read_text().splitlines()[1:])
    return {(int(r[1][:-1]), {"a": "across", "d": "down"}[r[1][-1]]): f"{r[2]} ({r[3]})"
            for r in rows if r[0] == str(number) and r[2]}


def read_scan(path, number, ocr=True):
    """The copy dict assemble() takes, read off a scan by the shared clue vote
    (gale_listener.read_page: every ocr_clues reader, voted) and the barred
    grid finder (listener_grid, its bars fitted to the printed numbers), or
    None when the page holds no image, or "scan" when it is not stored and
    not `ocr`. "clues" maps each light to its voted
    text, "" where the readings do not agree; "printed" is the grid's own
    numbering only when every number read agrees with it."""
    data = downloads.read_bytes(path)
    sha = hashlib.sha256(data).hexdigest()
    store = SCAN_STORE / f"{number}.json"
    if store.exists():
        got = json.loads(downloads.read_text(store))
        if got["sha"] == sha and got["version"] == SCAN_VERSION:
            return scan_copy(got, reread_clues(number))
    if not ocr:
        return "scan"
    img = page_image(path)
    if img is None:
        return None
    import gale_listener
    import listener_grid
    import numpy as np
    from PIL import Image
    img = img.resize((img.width * SCAN_SCALE, img.height * SCAN_SCALE), Image.LANCZOS)
    gray = np.asarray(img.convert("L"), dtype=np.uint8)
    grids = [g for g in listener_grid.find_grids(gray) if g["rows"]]
    # The page's own grid is the biggest; the previous solution's is smaller.
    grid = max(grids, key=lambda g: (g["box"][2] - g["box"][0]) * (g["box"][3] - g["box"][1]), default=None)
    rows, exact = None, False
    if grid:
        fitted = listener_grid.fit(grid, listener_grid.printed_numbers(gray, grid))
        rows, exact = fitted["rows"], fitted["exact"]
    # A grid whose numbers all fit counts each light, so a clue whose count
    # no reader read is voted on, not held.
    verdict, voted = gale_listener.read_page(img, f"azed-{sha[:16]}", lengths=light_lengths(rows) if exact else None)
    got = {"sha": sha, "version": SCAN_VERSION, "verdict": verdict, "rows": rows, "exact": exact,
           "clues": {k: [t, e] for k, (t, e, _g) in (voted or {}).items()}}
    SCAN_STORE.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps(got))
    return scan_copy(got, reread_clues(number))


#: A scan's reader runs two words together where the print spaces them
#: ("maybeheard", "sendingback"): a word rarer than the lexicon's
#: RUN_TOGETHER_RANK (or not in it, and printed by the corpus's clues less
#: often than the pair) is two words when the corpus's clues print the pair
#: at least RUN_TOGETHER_PAIRS times; a word the lexicon holds only past
#: RUN_TOGETHER_RARE ("rulering", read for "ruler in") is two when it is
#: two of the lexicon's RUN_TOGETHER_COMMON commonest words and the corpus's
#: clues print that pair at all. A word the corpus's clues print whole
#: RUN_TOGETHER_SEEN times ("inbuilt") and a name the lexicon knows ("Notus")
#: are words. On the corpus's filed Azed clues
#: these trip 77 of 21,478, several of them misreads.
RUN_TOGETHER_RANK = 100_000
RUN_TOGETHER_PAIRS = 3
RUN_TOGETHER_RARE = 200_000
RUN_TOGETHER_COMMON = 10_000
RUN_TOGETHER_SEEN = 2


def run_together(word):
    """The two words ("maybe heard") a scan's reader ran together into
    `word`, else None: a capitalised word the lexicon holds is a name."""
    import ocr_clues
    low = word.lower()
    if len(low) < 4 or not low.isalpha():
        return None
    rank = ocr_clues.rank(low)
    if rank is not None and rank <= RUN_TOGETHER_RANK:
        return None
    if word[0].isupper() and ocr_clues.known(low):
        return None
    uni, pairs, _ = ocr_clues.clue_lm()
    seen = uni.get(low, 0)
    if seen >= RUN_TOGETHER_SEEN:
        return None
    for k in range(1, len(low)):
        a, b = low[:k], low[k:]
        if not (ocr_clues.is_word(a) and ocr_clues.is_word(b)):
            continue
        if pairs.get(f"{a} {b}", 0) >= max(RUN_TOGETHER_PAIRS, seen + 1):
            return f"{a} {b}"
        if (rank or 0) > RUN_TOGETHER_RARE and not seen and min(len(a), len(b)) >= 3 and pairs.get(f"{a} {b}") \
                and max(ocr_clues.rank(a) or math.inf, ocr_clues.rank(b) or math.inf) <= RUN_TOGETHER_COMMON:
            return f"{a} {b}"
    return None


def split_run(word):
    """`word` spaced where every reader ran two words together ("thesound",
    "Jackmaybe"), else None: only a token no lexicon holds and the corpus's
    clues never print, with one split alone into two words commoner than
    RUN_TOGETHER_COMMON the corpus prints as a pair RUN_TOGETHER_PAIRS
    times. A dropped g ("climbin", "Seein") is no pair."""
    import ocr_clues
    low = word.lower()
    if len(low) < 4 or not low.isalpha() or ocr_clues.known(low) or ocr_clues.clue_lm()[0].get(low) \
            or low.endswith("in") and ocr_clues.known(low + "g"):
        return None
    pairs = ocr_clues.clue_lm()[1]

    def common(w):
        return (ocr_clues.rank(w) or math.inf) <= RUN_TOGETHER_COMMON
    cuts = [k for k in range(1, len(low)) if common(low[:k]) and common(low[k:])
            and pairs.get(f"{low[:k]} {low[k:]}", 0) >= RUN_TOGETHER_PAIRS]
    return f"{word[:cuts[0]]} {word[cuts[0]:]}" if len(cuts) == 1 else None


def light_lengths(rows):
    """{"<n>-<across|down>": cells} of each light of `rows`, as the vote keys them."""
    return {f"{n}-{d}": len(cells) for (n, d), cells in rg.light_cells(rows).items()}


#: A line of the prizewinners' list ("2 D.J. Bexson, Bridford, Devon"), numbered like a clue: names and places alone,
#: a comma between, and no count.
_NAME = r"[A-Z][\w'’-]*(?:(?:\.\s*|\s+)[A-Z][\w'’-]*)*\.?\s*"  # words a dot or a space apart: one way to split them
PRIZEWINNER = re.compile(rf"(?:Mrs?|Ms|Miss|Dr|Rev)?\.?\s*{_NAME}(?:,\s*{_NAME})+$")


def scan_copy(got, reread=None):
    """read_scan's stored reading as the copy dict assemble() takes, `reread` (reread_clues) over it."""
    rows = got["rows"]
    printed = {}
    if rows and got["exact"]:
        printed = {cells[0]: str(n) for (n, _d), cells in rg.light_cells(rows).items()}
    import ocr_clues
    lengths = {k: len(c) for k, c in rg.light_cells(rows).items()} if rows else {}
    clues = {}
    own = {k: (t or "").lower() for k, (t, _e) in got["clues"].items()
           if (int(k.split("-")[0]), k.split("-")[1]) in lengths}
    for key, (text, enum) in got["clues"].items():
        n, way = key.split("-")
        light = (int(n), way)
        if printed and light not in lengths and (not text or any(
                t and ocr_clues.similar(text.lower(), t) >= PHANTOM_COPY for t in own.values())):
            # A number the grid, whose numbers all fit, has no light for: a
            # misread one ("1" or "83" for 11 or 8). With no words, or the
            # words another light's clue has, it holds nothing back.
            continue
        if printed and light not in lengths and not enum and PRIZEWINNER.match(text):
            continue
        text = FOOTER.sub("", text or "").strip()
        text = re.sub(r"[A-Za-z]+", lambda m: split_run(m.group(0)) or m.group(0), text)
        if enum and (m := GLUED_COUNT.search(text)) and m.group(1) == enum:
            # The voted count's words-tail run onto the clue's last word,
            # its bracket lost ("centrepiece(10,3words").
            text = f"{text[:m.start()].rstrip()} ({enum}, {m.group(2)} words)"
        if ENUM_END.search(text):
            enum = None     # the count stayed in the text
        elif not enum and light in lengths:
            enum = str(lengths[light])  # a lost count is the light's length
        ok = text and not ocr_clues.suspect(text) and not any(
            run_together(w) for w in re.findall(r"[A-Za-z'\u2019]+", text))
        clues[light] = f"{text} ({enum})" if ok and enum else text if ok else ""
    clues.update({light: text for light, text in (reread or {}).items() if light in lengths})
    return {"number": None, "preamble": "", "title": "", "grid": rows, "printed": printed,
            "clues": clues}


def read(path, number=None, scans=True):
    """The copy dict of a cached copy. A scan not read before is read only
    when `scans` (else "scan" is returned, for the caller to hold)."""
    data = downloads.read_bytes(path)
    if path.suffix == ".html":
        return read_html(data.decode("utf-8", "replace"))
    if path.suffix == ".pdf":
        copy = read_pdf(data)
        if copy is not None:
            return copy
    if not data:
        return None
    return read_scan(path, number, ocr=scans)


#: Typed clues checked by eye against a crop of the page, for those our saved text of it does not spell out:
#: "number clue text letter_count how", tab-separated, clue as "26a", how "eye", "eye italic" for a clue the page
#: sets in italics, or "eye italic=WORD" for one italic word of it. A row stands over the typing; a row whose clue is
#: "preamble" gives the printed instructions, footer note and all. A jigsaw's clue is its place in the list, "26".
TYPED_EYE = Path(__file__).resolve().parent / "data" / "azed_typed_eye.tsv"


def typed_eye(number):
    """{light, (place, None) in a jigsaw's list, or "preamble": (text, count, how)} TYPED_EYE gives No `number`."""
    if not TYPED_EYE.exists():
        return {}
    rows = (line.split("\t") for line in TYPED_EYE.read_text(encoding="utf-8").splitlines()[1:])
    def named(clue):
        if clue == "preamble":
            return clue
        return (int(clue), None) if clue.isdigit() else (int(clue[:-1]), {"a": "across", "d": "down"}[clue[-1]])
    return {named(r[1]): (r[2], r[3], r[4]) for r in rows if r[0] == str(number)}


def page_text(path):
    """(our reading's {light: (text, count)} or {}, [lines of each saved reading of the page as (x0, y0, x1, y1,
    words)]): the copy's own text layer where it has one, else what our readers saved of the scan."""
    import file_typed_pages
    import gale_listener
    data = downloads.read_bytes(path)
    sha = hashlib.sha256(data).hexdigest()
    saved = file_typed_pages.saved_lines(gale_listener, f"azed-{sha[:16]}")
    said, store = {}, SCAN_STORE / path.with_suffix(".json").name
    copy = read_pdf(data) if data[:4] == b"%PDF" else None
    if copy is not None:
        import fitz
        with fitz.open(stream=data, filetype="pdf") as doc:
            saved.append([(*line["bbox"], "".join(span["text"] for span in line["spans"]))
                          for page in doc for block in page.get_text("dict")["blocks"] for line in block.get("lines", ())])
        for way, lines in copy["lines"].items():
            for line in lines:
                if (m := opened(line)) and (count := ENUM_END.search(m[1])):
                    said[(m[0], way)] = m[1][:count.start()].strip(), re.sub(r"\s", "", count.group(1))
    elif store.exists() and (got := json.loads(downloads.read_text(store)))["sha"] == sha:
        for key, (text, count) in got["clues"].items():
            n, way = key.split("-")
            said[(int(n), way)] = text or "", count
    return said, saved


def typed_copy(folder, number, path):
    """(the copy dict assemble() takes, "") of No `number` typed off its page picture, or (None, why). `folder` holds
    <reader>/azed-N.txt ("A 1 clue (5)" lines) with its .note.txt (title, preamble), and bars/azed-N.bars.json (the
    diagram's bars, measured off the picture). No cell number is read, so "printed" is empty and assemble() checks the
    grid by the clue list. No clue stands on the typing alone: our own text of the page spells it out
    (file_typed_pages.settled), or a TYPED_EYE row records it as read by eye."""
    import file_held_copies
    import file_typed_pages
    name = f"azed-{number}"
    readers = file_typed_pages.readers_of(folder).get(name)
    if not readers:
        return None, "nobody typed it"
    bars = folder / "bars" / f"{name}.bars.json"
    if not bars.exists():
        return None, "no bars"
    readings, note = {}, {}
    for reader, where in sorted(readers.items()):
        got, why = file_held_copies.typed_clues([where / f"{name}.txt"])
        if why:
            return None, why
        readings[reader] = got
        note = note or file_typed_pages.note_of(where / f"{name}.note.txt")
    ours, saved = page_text(path)
    own = {f"{n}-{way}": said for (n, way), said in ours.items()}
    clues, _by, _alike, differ = file_typed_pages.settled(
        readings, own, lambda text: any(file_typed_pages.printed_in(lines, text) for lines in saved))
    out, italics = {}, {}
    for key, (text, count) in clues.items():
        n, way = key.split("-")
        out[(int(n), way)] = text, count
    preamble = note.get("preamble", "")
    for light, (text, count, how) in typed_eye(number).items():
        if light == "preamble":
            preamble = text
            continue
        out[light] = text, count
        if "italic" in how:
            italics[light] = how.partition("=")[2]
    typed_lights = {(int(k.split("-")[0]), k.split("-")[1]) for got in readings.values() for k in got}
    if left := sorted(typed_lights - set(out)):
        return None, f"{len(left)} unconfirmed: " + " ".join(f"{n}{way[0]}" for n, way in left)
    return {"number": None, "preamble": preamble, "title": note.get("title", ""),
            "grid": json.loads(bars.read_text(encoding="utf-8"))["rows"], "printed": {}, "typed": True,
            "italics": italics,
            "clues": {light: f"{text} ({count})" if count else text for light, (text, count) in out.items()}}, ""


def special(kind, copy):
    """Whether No n is a special: andlit's index names it ("‘Playfair’"),
    its PDF's title quotes a name, or its preamble says more than which
    Chambers to use."""
    return (kind not in ("", "Plain") or "‘" in copy.get("title", "")
            or bool(CHAMBERS.sub("", copy["preamble"] or "").strip(" .\n")))


def post_answers(post, entries, lights):
    """{light: answer} off the fifteensquared post: its parsed record's
    numbered answers where one fits its light, else the answer the post prints
    in that clue's place (ft_pdf_puzzles.blog_answers, walked with this copy's
    own clue list, so a light the parser misnumbered is still found)."""
    fits = {}
    for e in post["entries"]:
        key, word = (e["number"], e["direction"]), re.sub(r"[^A-Z]", "", (e.get("answer") or "").upper())
        if key in lights and len(word) == len(lights[key]):
            fits[key] = word
    if len(fits) < len(lights):
        raw = fsq.POSTS / f"{post['post_id'].removeprefix('fifteensquared-')}.json"
        if raw.exists():
            rendered = json.loads(downloads.read_text(raw))["content"]["rendered"]
            clues = [{"lights": [(e["number"], e["direction"])], "enumeration": e["enumeration"],
                      "clue": e["clue"]} for e in entries if e["enumeration"]]
            for key, word in fpp.blog_answers(rendered, clues).items():
                if key not in fits and len(word) == len(lights[key]):
                    fits[key] = word
    return fits


def fill_from_crossings(grid, entries):
    """Entries with each unanswered light written from its crossings, where
    the answered lights cover every one of its cells; None if the answered
    lights disagree at a cell or a light stays unfilled."""
    lights = rg.light_cells(grid)
    letters = {}
    for e in entries:
        if not e["answer"]:
            continue
        cells = lights[(e["number"], e["direction"])]
        word = re.sub(r"[^A-Z]", "", e["answer"].upper())
        if len(word) != len(cells):
            return None
        for c, ch in zip(cells, word):
            if letters.setdefault(c, ch) != ch:
                return None
    out = []
    for e in entries:
        if not e["answer"]:
            cells = lights[(e["number"], e["direction"])]
            if not all(c in letters for c in cells):
                return None
            e = dict(e, answer="".join(letters[c] for c in cells))
        out.append(e)
    return out


#: andlit's names for the specials whose diagram or clue list does not number
#: a clue to each light.
FORMS = re.compile(r"(?i)\b(?:carte blanche|jigsaw|eightsome reels|right (?:and|&) left|mixed foursomes"
                   r"|christmas carol|overlaps)\b")
#: A clue numbering several lights together ("1, 7, 10 I must ..."); a copy
#: with this many is a form clueing its lights in sets.
JOINT_CLUE = re.compile(r"^\*?\d{1,2}, \d{1,2}(?:, \d{1,2})? \D")
JOINT_CLUES = 5
#: A numbering this many cells off is another diagram, not a misread number.
ANOTHER_DIAGRAM = 5


def unbuildable(kind, copy, read, lights=0):
    """"form" or "no-clue-list" when a copy whose diagram, numbering or clue list does
    not fit is a special this reader does not build, else None.
    `read`: how many of the grid's `lights` have a clue. A special whose printed clue list clues under half of them
    does not number a clue to a light: 2064's are "PL 1", "RL 17,18", 2000's grid stands in a ring of squares of its own."""
    if not special(kind, copy):
        return None
    lines = copy.get("lines") or {}
    if FORMS.search(kind) or not kind \
            or sum(bool(JOINT_CLUE.match(t)) for way in lines.values() for t in way) >= JOINT_CLUES \
            or ("lines" in copy and not copy["printed"] and not read) \
            or any(lines.values()) and 2 * read < lights:
        return "form"
    if lines and not any(lines.values()):
        return "no-clue-list"
    return None


def uncounted(number, entries, lights, is_special):
    """The entries whose count does not count their light: not their own, not
    their linked group's, and no source_rows.PRINTED_COUNT_WRONG row."""
    pid = series_meta.puzzle_id(SERIES, number)
    sized = [dict(e, length=len(lights[(e["number"], e["direction"])])) for e in entries]
    try:
        groups = resolve_groups(sized)
    except SystemExit:
        groups = {}
    by_id = {entry_id(e): e for e in sized}
    bad = []
    for e in sized:
        enum, group = e["enumeration"], groups.get(entry_id(e))
        if printed_count_wrong(pid, entry_id(e), file_blog_puzzles.filed_count(e["clue"], enum)):
            continue
        if enum is None:
            if not (group and group[0] != entry_id(e)) \
                    and not (is_special and not re.search(r"[\d)]\s*$", e["clue"])):
                bad.append(e)
        elif not is_special and (total := clue_text.count_total(enum)) and total != e["length"] \
                and not (group and total == sum(by_id[g]["length"] for g in group)):
            bad.append(e)
    return bad


def assemble(number, copy, url, date, post, kind=""):
    """(puzzle, None) or (None, CAUSES key, detail)."""
    if copy is None:
        return None, "not-text", ""
    if copy["number"] not in (None, number):
        return None, "other-puzzle", f"it says No {copy['number']}"
    grid = copy["grid"]
    if not grid:
        return None, "form" if FORMS.search(kind) else "grid-unread", ""
    # The paper's own slips in the diagram (source_rows.DIAGRAM_BAR_WRONG); every other bar stands as printed.
    grid = mended_bars(series_meta.puzzle_id(SERIES, number), grid)
    if grid is None:
        return None, "bars-differ", "a DIAGRAM_BAR_WRONG row is not what the page prints"
    lights = rg.light_cells(grid)
    starts = {cells[0]: n for (n, _d), cells in lights.items()}
    read_numbers = split_numbers({k: str(v) for k, v in copy["printed"].items()}, starts)
    # The paper's own slips (source_rows.DIAGRAM_NUMBER_WRONG), cell by cell; every other number must match.
    printed = mended_numbers(series_meta.puzzle_id(SERIES, number), read_numbers, starts)
    if printed is None:
        return None, "numbers-differ", "a DIAGRAM_NUMBER_WRONG row is not what the page prints"
    # A text copy that prints no cell numbers at all (1808-15) is checked by its
    # clue list instead: each light's number in order and its count against the
    # light's length (the enumeration check below).
    # So is a typed copy (typed_copy), whose diagram was measured and whose numbers were not read.
    if printed != starts and (copy["printed"] or not ("lines" in copy or copy.get("typed"))):
        off = len(set(printed.items()) ^ set(starts.items()))
        read = len(set(clue_list(copy["lines"], set(lights))) & set(lights)) if "lines" in copy else 0
        form = unbuildable(kind, copy, read) if off >= ANOTHER_DIAGRAM else None
        return None, form or "numbers-differ", f"{off} cells"
    if "clues" in copy and not copy["clues"]:
        return None, "scan-no-clues", ""
    wordless = {}
    if "clues" not in copy:
        lines, wordless = renumbered(series_meta.puzzle_id(SERIES, number), copy["lines"], lights)
        if lines is None:
            return None, "clues-differ", "a CLUE_NUMBER_WRONG row is not what the copy prints"
        copy = {**copy, "lines": lines}
    else:
        clues = renumbered_scan(series_meta.puzzle_id(SERIES, number), copy["clues"], lights)
        if clues is None:
            return None, "clues-differ", "a CLUE_NUMBER_WRONG row is not what the copy prints"
        copy = {**copy, "clues": clues}
    clues = copy["clues"] if "clues" in copy else clue_list(copy["lines"], set(lights))
    if blank := sorted(k for k in lights if k in clues and not clues[k]):
        return None, "ocr-blank", f"{len(blank)} clues, e.g. {blank[:3]}"
    if any(LEFT_OUT in t for k, t in clues.items() if k not in wordless):
        return None, "clues-differ", "a left-out clue's place was read as another light's"
    if set(clues) != set(lights):
        why = unbuildable(kind, copy, len(set(clues) & set(lights)), len(lights))
        return None, why or "clues-differ", f"unread {sorted(set(lights) - set(clues))[:3]}"
    # Only the clues are mandatory (grid and answers are derived): a special
    # files like any puzzle, its preamble carried, its post's answers written
    # only where every crossing agrees and unsolved otherwise (a Playfair's
    # encoded or a Letters Latent's mutilated entries never cross the post's
    # answers), for the solver to fill at hint time. One whose preamble no
    # reader finds files with awaitsPreamble, which keeps annotators off it.
    is_special = special(kind, copy)
    if is_special:
        clues = review_clues(clues, lights)
    # A special's light printed with a count and no words ("*37 (8)", the
    # competition's clue word) is clued by its preamble: "See preamble (8)",
    # as the Listener readers file one.
    for k in lights:
        if is_special and not re.search(r"[A-Za-z]", re.sub(r"\([^()]*\)\s*$", "", clues[k])):
            count = ENUM_END.search(clues[k])
            clues = {**clues, k: POINTER + (f" ({count.group(1)})" if count else "")}
    entries = [entry_of(k, clues[k], {}) for k in lights]
    if post:
        answers = post_answers(post, entries, lights)
        entries = [dict(e, answer=answers.get((e["number"], e["direction"]))) for e in entries]
    if post and any(not e["answer"] for e in entries):
        filled = fill_from_crossings(grid, entries)
        # A puzzle whose post leaves lights unanswered files unsolved, for
        # the backfill to solve.
        entries = filled or [dict(e, answer=None) for e in entries]
        post = post if filled else None
    # A special's count may be the full answer's, not its entry's (Letters
    # Latent, Give & Take), or belong to the light the clue really clues
    # (Wrong Number): the preamble says so, and it is not held for it.
    if bad := uncounted(number, entries, lights, is_special):
        e = bad[0]
        return None, "enumeration", f"{e['number']} {e['direction']}"
    rec = {"post_id": post["post_id"] if post else f"andlit-{number}",
           "link": post["link"] if post else url, "date": post["date"] if post else None,
           "series": azed_puzzles.CATEGORY, "number": number, "setter": azed_puzzles.SETTER,
           "entries": entries}
    row = {"grid": grid, "number": number, "how": "andlit"}
    puzzle, why = file_blog_puzzles.build(rec, row, SERIES, date, azed_puzzles.SETTER,
                                          loose_counts=is_special)
    # A post whose answers do not cross (2360's LIME, the definition's word,
    # for TEIL) is left out whole: the backfill solves the puzzle.
    if why and post and (is_special or "disagree" in why):
        post = None
        rec = dict(rec, post_id=f"andlit-{number}", link=url, date=None,
                   entries=[dict(e, answer=None) for e in entries])
        puzzle, why = file_blog_puzzles.build(rec, row, SERIES, date, azed_puzzles.SETTER,
                                          loose_counts=is_special)
    if why:
        return None, ("answers-disagree" if "disagree" in why else "clues-differ"), why
    for e in puzzle["entries"]:
        if (e["number"], e["direction"]) in wordless:
            e["clue"] = dict(wordless[(e["number"], e["direction"])])
    if is_special and not CHAMBERS.sub("", copy["preamble"] or "").strip():
        puzzle["awaitsPreamble"] = True     # a footer's note alone does not explain a special
    elif pre := instructions(copy):
        puzzle["preamble"] = pre
    puzzle["source"] = {"url": url, "gridOrigin": "published"}
    for e in puzzle["entries"]:
        if (word := copy.get("italics", {}).get((e["number"], e["direction"]))) is not None:
            text = e["clue"]["text"]
            e["clue"]["italics"] = [{"at": text.index(word), "length": len(word or text)}]
    if post and copy.get("typed"):
        puzzle["solutions"]["check"] = (
            "bars measured off the printed diagram and clues typed off the page, each confirmed by a second reading; "
            "every fifteensquared answer written into it with each crossing agreeing")
    elif post:
        puzzle["solutions"]["check"] = (
            "grid and clues read from the Guardian's printable copy, its numbering matching the "
            f"numbers printed in it{'' if printed == read_numbers else ' (but for a misprinted one)'} "
            "and the clue list; every fifteensquared answer written into "
            "it with each crossing agreeing")
    return puzzle, None, ""


JIGSAW = re.compile(r"(?i)\bjigsaw\b")
#: A line opening a jigsaw's next clue: its place in the list, "*" before a competition's definition.
LISTED = re.compile(r"^(\*?)\s*(\d{1,2})\.?\s+(\*?\s*\S.*)$")


def jigsaw_list(runs):
    """(instruction, [clue, ...]) of a jigsaw's page, its text runs [(x0, y0, x1, y1, text)] in the page's order:
    the clues numbered 1, 2, ... down one list, each with the lines that run on under it. The notes and solution
    grid beside it are out of its column."""
    said, clues, last = [], [], None
    for x0, y0, _, y1, text in runs:
        text = " ".join(text.split())
        m = LISTED.match(text)
        if m and int(m.group(2)) == len(clues) + 1:
            clues.append(m.group(1) + m.group(3))
        elif not clues and not said and (at := text.find("Clues")) >= 0:
            said.append(text[at:])
        elif text and last and 0 < y0 - last[1] < 1.6 * (last[2] - last[1]) and abs(x0 - last[0]) < 30 \
                and not (clues and re.search(r"\(\d[^()]*\)$", clues[-1])):
            if clues:
                clues[-1] += " " + text
            else:
                said.append(text)
        else:
            continue
        last = (x0, y0, y1)
    return " ".join(said), clues


def typed_list(typed):
    """(runs, {place: italic word}) of a scanned jigsaw's page, for jigsaw(), from its typed_eye rows: ([], {}) when
    its list is not typed."""
    listed = sorted((light[0], *row) for light, row in typed.items() if light != "preamble" and light[1] is None)
    if not listed or "preamble" not in typed:
        return [], {}
    lines = [typed["preamble"][0]] + [f"{n} {text} ({count})" for n, text, count, _ in listed]
    return ([(0, 20 * i, 0, 20 * i + 8, line) for i, line in enumerate(lines, 1)],
            {n: how.partition("=")[2] for n, _, _, how in listed if "italic" in how})


def jigsaw(number, copy, runs, url, date, post):
    """(puzzle or clues-only record, None, "") or (None, CAUSES key, detail) for a Jigsaw: `clues_only.fit_jigsaw`
    places the post's answers, one a clue in the list's order, on the printed bars. The clues must number the
    diagram's lights and count their lengths; a list printed with no counts has the first test alone."""
    if not copy["grid"]:
        return None, "grid-unread", ""
    said, listed = jigsaw_list(runs)
    said = said or copy["preamble"].partition(" 1 ")[0].strip()
    if not said:
        return None, "clues-differ", "the jigsaw's instruction is not read"
    if cut := [n for n, text in enumerate(listed, 1) if text.lstrip("*‘“ ")[:1].islower()]:
        return None, "clues-differ", f"clue {cut[0]} has lost its opening letters"
    clues = [entry_of((n, None), text, {}) for n, text in enumerate(listed, 1)]
    sizes = collections.Counter(n for _, _, n, _ in jigsaw_fit.slots(copy["grid"]))
    counts = [clue_text.count_total(c["enumeration"]) if c["enumeration"] else None for c in clues]
    # A count the paper misprints has a source_rows.PRINTED_COUNT_WRONG row on its light, which the list does not name.
    pid = series_meta.puzzle_id(SERIES, number)
    slips = [(clue_text.count_total(was), clue_text.count_total(meant))
             for (row_pid, _eid), (was, meant, _why) in PRINTED_COUNT_WRONG.items() if row_pid == pid]
    said_sizes = sizes + collections.Counter(was for was, _ in slips)
    said_sizes.subtract(meant for _, meant in slips)
    if len(clues) != sizes.total() or any(counts) and collections.Counter(counts) != +said_sizes:
        return None, "clues-differ", f"{len(clues)} listed clues for {sizes.total()} lights, or their counts differ"
    meta = {"id": pid, "number": number, "series": SERIES,
            "name": f"Azed No {number:,}", "setter": azed_puzzles.SETTER,
            "date": date.isoformat(), "source": {"url": url}}
    record, problems = clues_only.from_jigsaw(
        meta, [(c["clue"], None) for c in clues], said, GENERATOR, bars=copy["grid"])
    if problems:
        return None, "clues-differ", problems[0]
    for n, word in copy.get("italics", {}).items():
        said_clue = record["clues"]["unplaced"][n - 1]["clue"]
        said_clue["italics"] = [{"at": said_clue["text"].index(word), "length": len(word or said_clue["text"])}]
    # Any clue printing a misprinted count may be the wrong one: its length is its light's, once the answers are placed.
    for light in record["clues"]["unplaced"]:
        if light.get("length") in {was for was, _ in slips}:
            del light["length"]
    key = {e["number"]: e.get("answer") for e in post["entries"]} if post else {}
    answers = [key.get(c["number"]) for c in clues]
    if len(key) != len(clues) or not all(answers):
        return record, None, ""
    puzzle, parts, problems = clues_only.promote_with_parts(record, {"unplaced": answers})
    if problems:
        return None, "answers-disagree", problems[0]
    for e in puzzle["entries"]:
        e["solution"] = parts[entry_id(e)][1]
    puzzle["solutions"] = {"origin": "writeup", "blog": "fifteensquared", "url": post["link"], "date": post["date"],
                           "check": "bars and clues read from the Guardian's printable copy; every fifteensquared "
                                    "answer placed on the bars, which they fill one way"}
    return puzzle, None, ""


TWO_SIDED = re.compile(r"(?i)\bright (?:and|&) left\b")
#: "(6, 6)", "(12, 12, one 2 words)": the counts of the two answers a Right and Left clue has, side by side.
TWO_COUNTS = re.compile(r"\((\d{1,2}),\s*(\d{1,2})(?:,[^()]*)?\)\s*$")


def right_and_left(number, copy, url, date):
    """(puzzle, None, "") or (None, CAUSES key, detail) for a Right and Left: two diagrams side by side, each numbered
    from 1, 1 across running through both; every other clue is two clues run together, the answers going in the two
    lights of its number, the solver finding which goes left. Filed unsolved, as `looseClues` over `numberedParts`:
    each clue a line of two `answers` that no light names yet."""
    grid = copy["grid"]
    if not grid:
        return None, "grid-unread", ""
    if "lines" not in copy and not copy.get("clues"):
        return None, "scan-no-clues", ""
    half = len(grid[0]) // 2
    halves = (("left", 0), ("right", half))
    sides = {name: rg.light_cells([row[at:at + half] for row in grid]) for name, at in halves}
    if {k: len(c) for k, c in sides["left"].items()} != {k: len(c) for k, c in sides["right"].items()}:
        return None, "bars-differ", "the two halves do not number the same lights"
    labels = {(cells[0][0], cells[0][1] + at): n for name, at in halves for (n, _way), cells in sides[name].items()}
    printed = split_numbers({k: str(v) for k, v in copy["printed"].items()}, labels)
    if printed != labels and (copy["printed"] or "lines" not in copy):
        return None, "numbers-differ", f"{len(set(printed.items()) ^ set(labels.items()))} cells"
    clues = copy["clues"] if "clues" in copy else clue_list(copy["lines"], set(sides["left"]))
    if unread := sorted(k for k in sides["left"] if not clues.get(k)):
        return None, "clues-differ", f"unread {unread[:3]}"
    clues = {key: clue_text.line_end_hyphens(text, ocr_clues.is_word, ocr_clues.compound) for key, text in clues.items()}
    pid, through, lights, entries = series_meta.puzzle_id(SERIES, number), (1, "across"), rg.light_cells(grid), []
    printed_lines = sorted((way, n) for n, way in sides["left"] if (n, way) != through)
    line_of = {(n, way): f"{k}-{OFF_GRID}" for k, (way, n) in enumerate(printed_lines, 1)}
    named = {key: (labels[cells[0]], key[1]) for key, cells in lights.items()}
    for key, cells in lights.items():
        entry = entry_of(key, clues[named[key]], {})
        if key != through:
            meant = f"{len(cells)},{len(cells)}"
            counts = TWO_COUNTS.search(clues[named[key]])
            said = ",".join(counts.groups()) if counts else entry["enumeration"]
            if said != meant and printed_count_wrong(pid, line_of[named[key]], said) != meant:
                return None, "enumeration", f"{named[key][0]} {key[1]} (line {line_of[named[key]]})"
            entry["enumeration"] = said
        entries.append(entry)
    if not (pre := instructions(copy)):
        return None, "clues-differ", "its instruction is not read"
    rec = {"post_id": f"andlit-{number}", "link": url, "date": None, "series": azed_puzzles.CATEGORY,
           "number": number, "setter": azed_puzzles.SETTER, "entries": entries}
    puzzle, why = file_blog_puzzles.build(rec, {"grid": grid, "number": number, "how": "andlit"}, SERIES, date,
                                          azed_puzzles.SETTER, loose_counts=True)
    if why:
        return None, "clues-differ", why
    lines = {}
    for e in puzzle["entries"]:
        key = (e["number"], e["direction"])
        n, way = named[key]
        e["label"] = f"{n}{way[0].upper()}"
        if key != through:
            e["label"] += " left" if e["position"]["x"] < half else " right"
            lines[way, n], e["clue"] = e["clue"], {"lines": []}
    puzzle["offGrid"], heading = [], None
    for way, n in printed_lines:
        title = {} if way == heading else {"heading": way.capitalize()}
        puzzle["offGrid"].append({**title, "label": str(n), "answers": 2, "clue": lines[way, n]})
        heading = way
    puzzle["looseClues"] = True
    puzzle["numberedParts"] = [{"name": name, "x": at, "y": 0, "cols": half, "rows": len(grid)} for name, at in halves]
    puzzle["squareLabels"] = [[str(labels.get((y, x), "")) for x in range(len(grid[0]))] for y in range(len(grid))]
    puzzle["preamble"] = pre
    puzzle["source"] = {"url": url, "gridOrigin": "published"}
    return puzzle, None, ""


def file(write=True, numbers=None, log=print, scan_seconds=None, clock=time.monotonic, typed=None):
    """File every cached copy not yet in puzzles/; (filed, Counter of causes).
    A scan not yet read is read (read_scan) only while `scan_seconds` have
    not passed and a reader answers; one left unread calls backlog_left(),
    so the next tick reads on. `typed`, a folder: file only the numbers typed
    there, from their typed copies (typed_copy), not our reading of the page."""
    idx, where, posts = index(), urls(), blog_records()
    filed, held, why = [], collections.Counter(), {}
    start, ocr = clock(), can_ocr()
    for n in sorted(idx):
        if numbers and n not in numbers:
            continue
        path = cached(n)
        if path is None or puzzle_path(SERIES, n).exists() or clues_only.find(series_meta.puzzle_id(SERIES, n)):
            continue
        if typed:
            copy, why_not = typed_copy(typed, n, path)
            if copy is None:
                if why_not != "nobody typed it":
                    held["typed-unread"] += 1
                    log(f"  No {n}: {CAUSES['typed-unread']}: {why_not}")
                continue
        else:
            copy = read(path, n, scans=ocr and (scan_seconds is None or clock() - start < scan_seconds))
        if copy == "scan":
            held["scan-unread"] += 1
            why[n] = "scan-unread"
            continue
        url = where.get(n, ROUTER.format(n))
        runs = []
        if copy and JIGSAW.search(f"{idx[n][1]} {copy['title']}"):
            if "lines" in copy:
                runs = page_text(path)[1][0]
            else:       # a scan, its list read by eye
                runs, copy["italics"] = typed_list(typed_eye(n))
        if isinstance(copy, dict) and TWO_SIDED.search(f"{idx[n][1]} {copy.get('title') or ''}"):
            puzzle, cause, detail = right_and_left(n, copy, url, idx[n][0])
        elif runs:
            puzzle, cause, detail = jigsaw(n, copy, runs, url, idx[n][0], posts.get(n))
        else:
            puzzle, cause, detail = assemble(n, copy, url, idx[n][0], posts.get(n), idx[n][1])
        if puzzle is None:
            held[cause] += 1
            why[n] = cause
            log(f"  No {n}: {CAUSES[cause]}{': ' + detail if detail else ''}")
            continue
        if "clues" in puzzle:       # a jigsaw's record, for the solve to answer
            if write:
                clues_only.write(puzzle)
            filed.append(puzzle["id"])
            continue
        # No `held`: the write itself refuses a copy (fetch_puzzle.check_not_copy), as "refused-on-write".
        if refused := filing.place(puzzle, puzzle_path(SERIES, n), GENERATOR, write=write,
                                   correct=puzzle["solutions"].get("origin") != "unsolved"):
            cause = "copy-of-another" if any(f[0] == "NEARDUP" for f in getattr(refused, "flags", ())) \
                else "refused-on-write"
            held[cause] += 1
            why[n] = cause
            log(f"  No {n}: refused on write: {str(refused)[:160]}")
            continue
        filed.append(puzzle["id"])
    if held["scan-unread"] and ocr:
        backlog_left()
    if write and (filed or held):
        pile_notes.add(SERIES, "copy")
    if write and not numbers and not typed:
        HELD.write_text(json.dumps({str(k): v for k, v in sorted(why.items())}, indent=0))
    return filed, held


def preambles(numbers, write=True, fetch_missing=False, log=print):
    """Put the printed copy's special instructions on the filed Azed among
    `numbers` that hold none. A puzzle filed from fifteensquared's post alone
    (retrievedFrom blog) carries no preamble, so a special's annotator cannot
    read its device; the copy andlit routes to has it. (filed, left): the ids
    given a preamble, and a cause for each number left as it was. Only the
    cached copies are read unless `fetch_missing`; a copy that is a scan, of
    another number, or of a Plain puzzle with no footer note gives nothing. A
    preamble already there is never replaced, but takes the footer's note it lacks."""
    known, filed, left = urls(), [], {}
    for n in sorted(numbers):
        path = puzzle_path(SERIES, n)
        if not path.exists():
            left[n] = "no puzzle file"
            continue
        puzzle = read_puzzle_file(path)
        if cached(n) is None and fetch_missing:
            download(n, known, log)
        copy_path = cached(n)
        if copy_path is None:
            left[n] = "copy not cached"
            continue
        copy = read(copy_path, n, scans=False)
        if not isinstance(copy, dict) or copy.get("number") not in (None, n):
            left[n] = "copy unread or of another puzzle"
            continue
        held = puzzle.get("preamble") or ""
        pre = f"{held} {copy.get('note') or ''}".strip() if held else instructions(copy)
        if not pre:
            left[n] = "copy prints no instructions"
            continue
        if held and (not copy.get("note") or copy["note"] in held):
            left[n] = "has a preamble"
            continue
        if write:
            write_puzzle_file(path, dict(puzzle, preamble=pre))
        filed.append(puzzle["id"])
    return filed, left


def number_range(text):
    """"2305,2500-2510": every number the comma-separated ranges name."""
    out = set()
    for part in text.split(","):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--limit", type=int)
    f.add_argument("--budget-seconds", type=float)
    g = sub.add_parser("file")
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--numbers", type=number_range)
    g.add_argument("--typed", type=Path, help="file from the typed copies in this folder (typed_copy)")
    q = sub.add_parser("preambles", help="give filed Azed with no preamble the printed copy's instructions")
    q.add_argument("--numbers", type=number_range, required=True)
    q.add_argument("--dry-run", action="store_true")
    q.add_argument("--fetch", action="store_true", help="download copies not yet cached")
    h = sub.add_parser("nightly")
    h.add_argument("--budget-seconds", type=float)
    for p in (g, h):
        p.add_argument("--scan-seconds", type=float, help="stop reading new scans after this long")
    a = ap.parse_args(argv)
    if a.cmd == "preambles":
        filed, left = preambles(a.numbers, write=not a.dry_run, fetch_missing=a.fetch)
        print(f"{'would give' if a.dry_run else 'gave'} {len(filed)} Azed a preamble: " + " ".join(filed))
        for cause, k in collections.Counter(left.values()).most_common():
            print(f"  left {k}: {cause}")
        return 0
    if a.cmd in ("fetch", "nightly") and fetch(getattr(a, "limit", None), a.budget_seconds):
        backlog_left()
    if a.cmd in ("file", "nightly"):
        filed, held = file(write=not getattr(a, "dry_run", False), numbers=getattr(a, "numbers", None),
                           scan_seconds=a.scan_seconds, typed=getattr(a, "typed", None))
        print(f"{'would file' if getattr(a, 'dry_run', False) else 'filed'} {len(filed)} Azed: "
              + " ".join(filed[:20]) + (" ..." if len(filed) > 20 else ""))
        for cause, k in held.most_common():
            print(f"  held {k}: {CAUSES.get(cause, cause)}")
    if a.cmd == "nightly":
        # An Azed filed unsolved is keyed by the solution grid the Observer printed on a later copy's page.
        import azed_solution_grid
        left, done = azed_solution_grid.answer_all(write=True)
        print(f"keyed {len(done)} Azed from a later copy's solution grid: " + " ".join(map(str, done[:20])))
        for cause, k in collections.Counter(left.values()).most_common(6):
            print(f"  left {k}: {cause[:100]}")
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
