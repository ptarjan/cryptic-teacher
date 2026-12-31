#!/usr/bin/env python3
"""Read a Canberra Times puzzle's answers off the paper's printed solution grid.

    python3 tools/trove_solution_ocr.py --show <article id>   # one puzzle's reads
    python3 tools/trove_solution_ocr.py --fill                # canberra files on disk

The paper prints each puzzle's answers as a filled grid in a "Solution"
article, ~24px a cell in the page scan (tools/fetch_trove.py caches it as
<id>/grid.jpg; the scan has no larger level). Its answers are the
publisher's, so a light read here is filed as published, and only when the
read leaves no doubt:

  1. The solution article is paired with the puzzle by what it says ("the
     crossword published today", "... on Saturday", else any puzzle from the
     nine days before) and then by its black squares: the puzzle's grid must
     match the solution image's blocks better than any other candidate's.
  2. The lattice is fitted to the image's rules (paper never lies on a rule).
  3. Each light's cells are cut out and laid side by side as one word image,
     in several renderings, read by RapidOCR's recogniser (and an English
     one when present) with the alphabet cut to A-Z.
  4. A light's answer is accepted only when every letter is read surely
     (read_answers), no crossing read disagrees, and a recogniser read the
     whole light as that word. Everything else stays None for the nightly
     solve.

A solution image that is the grid itself (read_answers(tight=True), the
crop tools/file_archive_org_puzzles.py and tools/archive_org_jumbo.py take
of a page) is read by read_framed instead:

  1. The grid is straightened() (a scan's rows shear against its columns)
     and each rule found where it lies (rules(): a printed pitch is uneven);
     even lattice()s are read too, the one reading most cells surely first.
  2. The recogniser reads each light as above; a cell's sure letter counts
     unless the cell holds a clue number (run into a D or an O it reads B).
  3. Every other cell is matched to the mean glyph of each letter read
     surely in this grid, its number's corner left out, and the likeliest
     letters that make its light a known() word, by MATCH_MARGIN over any
     other, are taken (matched_letters). The match must agree with the
     recogniser: a letter some full-length read gave the cell (as printed,
     or with its number's corner blanked), and no other letter read there
     surely (in a numbered cell, read with the corner blanked: with it a T
     reads as a sure Y); a letter that leaves a crossing light neither a
     word nor a whole read is not taken.
  4. A light is accepted when every cell is read and its word is answer():
     one known() word, or words of 3+ letters run together and read whole;
     or when every cell is read surely and a recogniser read it whole as a
     sure_word(), which takes the British cryptic lexicon, names and the
     corpus's own typed answers too. A sure whole read one CONFUSABLE
     letter from the one listed() word a letter's change makes, with no
     crossing saying otherwise, is that word (swapped_reads: PIRSTREFUSAL).
     In a light half whose crossings are accepted, so is a sure read whose
     one listed() word a letter away changes a numbered cell (numbered_swaps:
     BVEREAT) or any cell (plain_swaps: BEEIZEBUB), and a sure read that is
     a listed word no other letter in its numbered cells makes another of
     (listed_reads: MOWGLI, not BINNER).
  5. On a Times print (classify), a cell classifier trained on Times
     solution grids reads every cell again, independently of the
     recogniser: an accepted light it surely reads otherwise is dropped
     (vetoed), and each light left is the listed() word its cells make
     likeliest by CLASS_MARGIN, the accepted crossings' letters held
     (classified_reads: STONECROP, read by the recogniser as STONECBAD).

read_grid_letters reads a Listener report's filled grid the same way, on
the lattice listener_grid finds and the lights of the puzzle's own grid.

RapidOCR (pip install rapidocr-onnxruntime) is optional: without it every
light stays unsolved and available() says why.
"""
import argparse
import datetime
import time
import gzip
import hashlib
import itertools
import json
import os
import pickle
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
import downloads
import gitio
import grid_ocr_cache
import media_manifest
import puzzle_paths
import trove_grid

TOOLS = Path(__file__).resolve().parent

CACHE = downloads.TROVE
#: Every letter of an accepted answer is read at least this surely.
MIN_PROB = 0.9
#: ...by at least this many of the reads (renderings x recognisers x the
#: two directions); one sure read alone misreads about one light in fifty.
SURE_READS = 2
#: The puzzle's blocks must match the solution image's on this share of cells,
#: and beat the next candidate grid by PAIR_MARGIN.
PAIR_MIN, PAIR_MARGIN = 0.75, 0.05
#: How far into a cell the cut starts, as a share of the pitch: clear of the rules.
CELL_MARGIN = 0.12
AZ = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

#: An English-trained recogniser beside the bundled one reads more of these
#: letters surely; it is used when present. Fetch it once with
#:   curl -L -o ~/.cache/rapidocr/en_PP-OCRv3_rec_infer.onnx \\
#:     https://huggingface.co/SWHL/RapidOCR/resolve/main/PP-OCRv3/en_PP-OCRv3_rec_infer.onnx
EXTRA_MODELS = [Path(os.path.expanduser("~/.cache/rapidocr/en_PP-OCRv3_rec_infer.onnx"))]

_REC = None


def available():
    """None when a recogniser loads, else why not."""
    try:
        recognisers()
    except ImportError as e:
        return f"rapidocr-onnxruntime is not installed ({e})"
    return None


def rec_models():
    """The model files recognisers() loads, in its order, none loaded (grid_ocr_cache keys by them)."""
    import importlib.util
    spec = importlib.util.find_spec("rapidocr_onnxruntime")
    if spec is None or not spec.origin:
        raise ImportError("No module named 'rapidocr_onnxruntime'")
    models = [Path(spec.origin).parent / "models" / "ch_PP-OCRv4_rec_infer.onnx"]
    return models + [m for m in EXTRA_MODELS if m.exists()]


def recognisers():
    """[(onnx session, the vocabulary indices of blank + A-Z)], one a model (rec_models)."""
    global _REC
    if _REC is None:
        import onnxruntime as ort
        __import__("rapidocr_onnxruntime")  # fail here, not later, if the engine package is missing
        models = rec_models()
        import ocr_clues
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        for k, v in ocr_clues.engine_threads().items():
            setattr(opts, k, v)
        _REC = []
        for model in models:
            sess = ort.InferenceSession(str(model), opts, providers=["CPUExecutionProvider"])
            vocab = [""] + sess.get_modelmeta().custom_metadata_map["character"].splitlines() + [" "]
            _REC.append((sess, np.array([0] + [vocab.index(c) for c in AZ])))
    return _REC


def read_word(img, rec):
    """(letters, [probability of each]) for a gray word image: CTC greedy
    decoding over blank + A-Z only."""
    sess, keep = rec
    im = Image.fromarray(img).convert("RGB")
    im = im.resize((max(16, round(im.width * 48 / im.height)), 48), Image.BILINEAR)
    x = (np.asarray(im, dtype=np.float32).transpose(2, 0, 1) / 255 - 0.5) / 0.5
    p = sess.run(None, {sess.get_inputs()[0].name: x[None]})[0][0][:, keep]
    p = p / p.sum(1, keepdims=True)
    best, letters, probs, prev = p.argmax(1), [], [], 0
    for t, k in enumerate(best.tolist()):
        if k and k != prev:
            letters.append(AZ[k - 1])
            probs.append(float(p[t, k]))
        elif k and k == prev:
            probs[-1] = max(probs[-1], float(p[t, k]))
        prev = k
    return "".join(letters), probs


# ------------------------------------------------------------ geometry

def lights(grid):
    """{(number, direction): [(row, col), ...]} in the usual numbering."""
    n_rows, n_cols = len(grid), len(grid[0])
    out, number = {}, 0
    for r in range(n_rows):
        for c in range(n_cols):
            if grid[r][c] == "#":
                continue
            starts = []
            for d, (dr, dc) in (("across", (0, 1)), ("down", (1, 0))):
                before = (r - dr, c - dc)
                after = (r + dr, c + dc)
                open_before = 0 <= before[0] and 0 <= before[1] and grid[before[0]][before[1]] != "#"
                open_after = after[0] < n_rows and after[1] < n_cols and grid[after[0]][after[1]] != "#"
                if not open_before and open_after:
                    starts.append((d, dr, dc))
            if starts:
                number += 1
            for d, dr, dc in starts:
                cells, rr, cc = [], r, c
                while rr < n_rows and cc < n_cols and grid[rr][cc] != "#":
                    cells.append((rr, cc))
                    rr, cc = rr + dr, cc + dc
                out[(number, d)] = cells
    return out


def _fit_axis(paper, n):
    """(offset, pitch) putting the n+1 rules where there is least paper and
    the cell middles where there is most."""
    size, best = len(paper), None
    k = np.arange(n + 1)
    for pitch in np.arange(size / n * 0.9, size / n * 1.04, 0.05):
        offs = np.arange(-2, size - n * pitch + 2, 0.25)
        if not len(offs):
            continue
        rules = np.round(offs[:, None] + k[None, :] * pitch).astype(int)
        valid = (rules.min(1) >= 0) & (rules.max(1) < size)
        rules = np.clip(rules, 0, size - 1)
        score = -(paper[rules].sum(1) + 0.5 * paper[np.clip(rules - 1, 0, size - 1)].sum(1)
                  + 0.5 * paper[np.clip(rules + 1, 0, size - 1)].sum(1))
        mids = np.clip(np.round(offs[:, None] + (k[None, :-1] + 0.5) * pitch).astype(int), 0, size - 1)
        score = np.where(valid, score + 0.3 * paper[mids].sum(1), -1e9)
        i = int(score.argmax())
        if best is None or score[i] > best[0]:
            best = (score[i], offs[i], pitch)
    return best[1], best[2]


def lattice(gray, n, tight=False):
    """(x0, y0, pitch_x, pitch_y) of an n x n grid in the image: fitted
    within its largest patch of ink, or with `tight` (the image is the grid),
    between the frame's outer rules."""
    ink = gray < trove_grid.otsu(gray)
    if tight:
        # The frame's outer rules are the first and last lines mostly ink;
        # heavy letters mislead the rule fit over 27 cells.
        out = []
        for prof in (ink.mean(0), ink.mean(1)):
            rules = np.nonzero(prof > 0.5)[0]
            if len(rules) < 2 or rules[-1] - rules[0] < n * 5:
                raise ValueError("no frame in the image")
            out.append((float(rules[0]), (rules[-1] - rules[0]) / n))
        return out[0][0], out[1][0], out[0][1], out[1][1]
    box = trove_grid.largest_component(ink)
    if box is None:
        raise ValueError("no ink in the image")
    x0, y0, x1, y1 = box
    paper = ~ink[y0:y1, x0:x1]
    ox, pw = _fit_axis(paper.mean(0), n)
    oy, ph = _fit_axis(paper.mean(1), n)
    return x0 + ox, y0 + oy, pw, ph


#: The steepest shear (pixels across per pixel along) straightened() undoes.
MAX_SHEAR, SHEAR_STEP = 0.04, 0.002
#: How far from its even place (a share of the pitch) a rule is looked for.
RULE_REACH = 0.2


def sheared(img, sx, sy):
    """`img` with each row shifted sx pixels a row and each column sy a
    column, about its middle; paper fills the edges."""
    w, h = img.size
    return img.transform(img.size, Image.AFFINE, (1, sx, -sx * h / 2, sy, 1, -sy * w / 2),
                         resample=Image.BILINEAR, fillcolor=255)


def straightened(img):
    """A gray grid image with its rules square to its edges: a scan's rows
    and columns tilt apart (a curled page shears, it does not turn), so each
    axis takes the shear that sharpens its rules' ink profile most."""
    def sharpness(g, axis):
        prof = (np.asarray(g) < 128).mean(axis)
        return float((np.diff(prof) ** 2).sum())
    steps = np.arange(-MAX_SHEAR, MAX_SHEAR + SHEAR_STEP / 2, SHEAR_STEP)
    sy = max(steps, key=lambda s: sharpness(sheared(img, 0, s), 1))
    sx = max(steps, key=lambda s: sharpness(sheared(img, s, 0), 0))
    return sheared(img, sx, sy)


def rules(gray, grid):
    """(ys, xs): the centre of each of an image's n+1 row and column rules,
    for an image that is the grid (frame to frame, straightened()). A
    printed lattice's pitch is uneven, so each inner rule is found on its
    own, near its even place, where ink runs along every pair of lights it
    parts (a letter's stroke runs along few of them). The frame's middle
    lies between its outer edge and where the ink along the edge's lights
    stops (along a block, or a heavy letter, the whole line stays ink)."""
    n = len(grid)
    ink = gray < trove_grid.otsu(gray)
    x0, y0, pw, ph = lattice(gray, n, tight=True)

    def axis(start, pitch, across, both, edge, along):
        def span(j):
            return int(across[0] + (j + 0.2) * across[1]), int(across[0] + (j + 0.8) * across[1])
        out = [start]
        for k in range(1, n):
            guess = start + k * pitch
            lo, hi = round(guess - RULE_REACH * pitch), round(guess + RULE_REACH * pitch)
            segs = [along(lo, hi, *span(j)) for j in range(n) if both(k, j)]
            if not segs:
                out.append(guess)
                continue
            seg = np.median(segs, 0)
            top, at = seg.max(), int(seg.argmax())
            a = b = at
            while a > 0 and seg[a - 1] >= top - 0.05:
                a -= 1
            while b < len(seg) - 1 and seg[b + 1] >= top - 0.05:
                b += 1
            out.append(lo + (a + b) / 2)
        size = ink.shape[0] if along is rows else ink.shape[1]

        def inner(outer, k, step):
            lit = [span(j) for j in range(n) if edge(k, j)] or [span(j) for j in range(n)]
            at, reach = outer, round(RULE_REACH * pitch)
            while 0 <= at + step < size and abs(at + step - outer) <= reach and \
                    np.mean([along(at + step, at + step, a, b)[0] for a, b in lit]) > 0.5:
                at += step
            return at
        first, last = int(start), min(int(start + n * pitch), size - 1)
        return [(first + inner(first, 0, 1)) / 2] + out[1:] + [(last + inner(last, n - 1, -1)) / 2]

    def rows(lo, hi, a, b):
        return ink[lo:hi + 1, a:b].mean(1)

    def cols(lo, hi, a, b):
        return ink[a:b, lo:hi + 1].mean(0)
    ys = axis(y0, ph, (x0, pw), lambda k, j: grid[k - 1][j] != "#" and grid[k][j] != "#",
              lambda k, j: grid[k][j] != "#", rows)
    xs = axis(x0, pw, (y0, ph), lambda k, j: grid[j][k - 1] != "#" and grid[j][k] != "#",
              lambda k, j: grid[j][k] != "#", cols)
    return ys, xs


#: A cell's glyph is matched as a GLYPH x GLYPH image, slid up to
#: GLYPH_SHIFT pixels each way over the letter it is matched to.
GLYPH, GLYPH_SHIFT = 32, 3
#: How far into a cell its glyph is cut: wider than CELL_MARGIN, since the
#: slide keeps the rules off it.
GLYPH_MARGIN = 0.08
#: The top-left corner a printed clue number takes, as shares of the glyph:
#: wide by the number's digits, high.
NUMBER_WIDE, NUMBER_HIGH = {1: 0.45, 2: 0.62}, 0.42


def glyph(gray, ys, xs, r, c):
    """Cell (r, c)'s ink (0 paper, 1 ink) at (GLYPH + 2 GLYPH_SHIFT) square."""
    a = between(gray, ys, xs, r, c, GLYPH_MARGIN)
    side = GLYPH + 2 * GLYPH_SHIFT
    if a.size == 0:
        return np.zeros((side, side), np.float32)
    return 1 - np.asarray(Image.fromarray(a).resize((side, side), Image.BILINEAR), np.float32) / 255


def slides(g):
    """Every GLYPH-square window of a glyph(), as rows."""
    win = np.lib.stride_tricks.sliding_window_view(g, (GLYPH, GLYPH))
    return win.reshape(-1, GLYPH * GLYPH)


def middle(g):
    return g[GLYPH_SHIFT:GLYPH_SHIFT + GLYPH, GLYPH_SHIFT:GLYPH_SHIFT + GLYPH].ravel()


#: How much more of a numbered cell's corner (NUMBER_HIGH by one digit's
#: NUMBER_WIDE) must be ink than a plain light cell's, on average, for the
#: grid to print its clue numbers. Times solutions from the mid-1980s print
#: none: there the two match within 0.03; with numbers the gap is 0.2-0.6.
NUMBER_INK = 0.1


def numbers_printed(gray, ys, xs, numbers, cells):
    """Whether the grid prints the clue `numbers` ({cell: number}): their
    corners hold more ink than those of the other light `cells`."""
    def ink(rc):
        a = between(gray, ys, xs, *rc)
        h, w = a.shape
        return (a[:round(NUMBER_HIGH * h), :round(NUMBER_WIDE[1] * w)] < 128).mean() if a.size else 0.0
    plain = [ink(rc) for rc in cells if rc not in numbers]
    return not plain or np.mean([ink(rc) for rc in numbers]) - np.mean(plain) > NUMBER_INK


def unnumbered(number):
    """The glyph pixels clear of a printed clue `number` (all for None)."""
    keep = np.ones((GLYPH, GLYPH), bool)
    if number is not None:
        keep[:round(NUMBER_HIGH * GLYPH), :round(NUMBER_WIDE[min(len(str(number)), 2)] * GLYPH)] = False
    return keep.ravel()


def likeness(rows, flat, keep):
    """The best normalised correlation of any of `rows` with `flat`, on the
    pixels `keep`."""
    a, b = rows[:, keep], flat[keep]
    a = a - a.mean(1, keepdims=True)
    b = b - b.mean()
    return float(((a @ b) / (np.sqrt((a * a).sum(1) * (b * b).sum()) + 1e-6)).max())


def letter_models(glyphs, letters):
    """{letter: (its mean glyph, how many cells made it)} from the glyphs of
    the cells whose letter is known: each laid where it best fits the first."""
    out = {}
    for ch in set(letters.values()):
        cells = sorted(rc for rc, v in letters.items() if v == ch)
        first = middle(glyphs[cells[0]])
        laid = []
        for rc in cells:
            rows = slides(glyphs[rc])
            a = rows - rows.mean(1, keepdims=True)
            b = first - first.mean()
            laid.append(rows[int((a @ b).argmax())])
        out[ch] = (np.mean(laid, 0), len(cells))
    return out


def ranked(g, models, keep):
    """[(letter, likeness)] of a glyph to each letter model, best first."""
    rows = slides(g)
    return sorted(((ch, likeness(rows, m, keep)) for ch, (m, _) in models.items()), key=lambda t: -t[1])


def even(lat, n):
    """(ys, xs): the rules of lattice `lat`, evenly apart."""
    x0, y0, pw, ph = lat
    return [y0 + k * ph for k in range(n + 1)], [x0 + k * pw for k in range(n + 1)]


def between(gray, ys, xs, r, c, m=CELL_MARGIN):
    """Cell (r, c) between its rules, `m` of its size in from each."""
    h, w = ys[r + 1] - ys[r], xs[c + 1] - xs[c]
    return gray[max(0, int(ys[r] + m * h)):max(0, int(ys[r + 1] - m * h)),
                max(0, int(xs[c] + m * w)):max(0, int(xs[c + 1] - m * w))]


def cell(gray, lat, r, c, m=CELL_MARGIN):
    x0, y0, pw, ph = lat
    return gray[int(y0 + (r + m) * ph):int(y0 + (r + 1 - m) * ph),
                int(x0 + (c + m) * pw):int(x0 + (c + 1 - m) * pw)]


def word_image(cells, gap=4):
    h = max(a.shape[0] for a in cells)
    parts = [np.full((h, 2 * gap), 255, np.uint8)]
    for a in cells:
        b = np.full((h, a.shape[1]), 255, np.uint8)
        b[:a.shape[0]] = a
        parts += [b, np.full((h, gap), 255, np.uint8)]
    parts.append(np.full((h, 2 * gap), 255, np.uint8))
    return np.pad(np.concatenate(parts, 1), ((h // 3, h // 3), (0, 0)), constant_values=255)


#: A cell is a block when less than this share of its middle is paper in
#: patches wider than a speck: heavy print leaves white flecks in a block
#: and fat letters in a light, but only a light has open paper.
BLOCK_PAPER = 0.22


def opened(a, k):
    """Morphological opening of a 0/1 image by a k x k square: erase every
    patch of 1s narrower than k, keep the rest at its own size."""
    win = np.lib.stride_tricks.sliding_window_view
    p, q = k // 2, k - 1 - k // 2
    # a k x k min/max is a k x 1 one then a 1 x k one (k times, not k*k times, the work on a big crop)
    padded = np.pad(a, ((p, q), (p, q)), constant_values=1)
    eroded = win(win(padded, k, axis=0).min(-1), k, axis=1).min(-1)
    padded = np.pad(eroded, ((p, q), (p, q)), constant_values=0)
    return win(win(padded, k, axis=0).max(-1), k, axis=1).max(-1)


def cell_paper(gray, lat, n):
    """{(row, col): the share of the cell's middle that is open paper (patches wider than a speck),
    None for a cell off the image} for n x n, on lattice `lat` (x0, y0, pitch_x, pitch_y) or rules
    (ys, xs)."""
    ys, xs = lat if len(lat) == 2 else even(lat, n)
    paper = (gray >= trove_grid.otsu(gray)).astype(np.uint8)
    paper = opened(paper, max(2, round(min(ys[-1] - ys[0], xs[-1] - xs[0]) / n / 12)))
    out = {}
    for r in range(n):
        for c in range(n):
            a = between(paper, ys, xs, r, c, 0.15)
            out[(r, c)] = None if a.size == 0 else float(a.mean())
    return out


def blocks_read(gray, lat, n):
    """{(row, col): True where the solution image has a block} for n x n,
    on lattice `lat` (x0, y0, pitch_x, pitch_y) or rules (ys, xs)."""
    return {rc: None if p is None else p < BLOCK_PAPER for rc, p in cell_paper(gray, lat, n).items()}


def block_agreement(gray, grid, lat):
    """Share of cells that are blocks in the image exactly where the grid
    has one, on lattice `lat` or rules (ys, xs)."""
    seen = blocks_read(gray, lat, len(grid))
    if None in seen.values():
        return 0.0
    ok = sum(seen[(r, c)] == (ch == "#") for r, row in enumerate(grid) for c, ch in enumerate(row))
    return ok / (len(grid) * len(grid[0]))


#: A framing that reads every block of the grid a block, and at most this many of its light cells
#: as blocks too, is the puzzle's though its block_agreement is under SURE_BLOCKS: a heavy print's
#: inked letters (Times 1940s-90s), not a lattice off the grid (that misses blocks). 10-25: of the
#: Times grids read 6+ lights short, ~1 in 4 fit so at 0.94-0.969, the classifier never run on them.
HEAVY_EXTRA = 12
#: The light cells read as blocks blocks_sure lets a framing that finds every grid block have since
#: 10-25 evening: 1970s-80s Times prints ink 13-24 letters so (times-16372 13, 16549 17, 16598 20),
#: every block found, no cell classified. A lattice off the grid misses blocks (a half cell off, each
#: block cell is half paper); one that reads everything a block is far past this.
VERY_HEAVY_EXTRA = 24


def blocks_sure(gray, grid, lat, agreement=None):
    """Whether lattice `lat` of `gray` is surely `grid`'s: its block_agreement (`agreement`, when
    known) at SURE_BLOCKS, or every grid block read a block and at most VERY_HEAVY_EXTRA light cells
    read as blocks (a heavy print)."""
    if agreement is not None and agreement >= SURE_BLOCKS:
        return True
    seen = blocks_read(gray, lat, len(grid))
    if None in seen.values():
        return False
    cells = [(seen[(r, c)], ch == "#") for r, row in enumerate(grid) for c, ch in enumerate(row)]
    if sum(s == b for s, b in cells) >= SURE_BLOCKS * len(cells):
        return True
    if all(s for s, b in cells if b) and sum(1 for s, b in cells if s and not b) <= VERY_HEAVY_EXTRA:
        return True
    return blocks_ranked(gray, grid, lat)


def blocks_ranked(gray, grid, lat):
    """Whether, on lattice `lat` of `gray`, `grid`'s blocks are exactly the cells with the least open paper
    (cell_paper), every block's share under every light's: the grid's, whatever BLOCK_PAPER's cut makes of
    its cells. 10-27: of 265 Times grids read short with no cell classified (1970s-90s most), ~150 read
    every light a light but missed 3+ blocks (a grey print's blocks hold paper over BLOCK_PAPER), ~35 found
    every block with 25-40 inked letters read as blocks too; 39 frame so. Their classifier decodes (cached
    readings) filled ~460 blank lights, every letter crossing a held answer the held one (590 of 590, 433
    of them at a gap under 0.05), no held answer vetoed; the one held answer read otherwise held wrong
    (times-15603 PLEACIRCUS, read FLEACIRCUS). A lattice off the grid shares a block's ink between two
    cells, a block's and a light's: little or no gap."""
    paper = cell_paper(gray, lat, len(grid))
    if None in paper.values():
        return False
    blocks = [paper[(r, c)] for r, row in enumerate(grid) for c, ch in enumerate(row) if ch == "#"]
    lit = [paper[(r, c)] for r, row in enumerate(grid) for c, ch in enumerate(row) if ch != "#"]
    return bool(blocks) and bool(lit) and min(lit) > max(blocks)


#: The most cells blurred_misses lets lie on the wrong side of a framing's cut (blurred_framing).
BLURRED_MISS = 3


def blurred_misses(gray, grid, lat):
    """The fewest of `grid`'s cells on the wrong side of one cut of their mean grey (the middle of each cell,
    between()'s 0.15 in, read as the print blurred to a tone) on lattice `lat` (ys, xs) of `gray`: blocks
    above it or lights under it, over the cells' own grey and over each one's grey against its 5 x 5
    neighbourhood's (its 75th percentile: a scan darker on one side), the fewer; None for a cell off the
    image."""
    n = len(grid)
    ys, xs = lat
    grey = np.zeros((n, n))
    for r in range(n):
        for c in range(n):
            a = between(gray, ys, xs, r, c, 0.15)
            if a.size == 0:
                return None
            grey[r, c] = float(a.mean())
    local = np.array([[grey[r, c] / max(1.0, float(np.percentile(grey[max(0, r - 2):r + 3, max(0, c - 2):c + 3], 75)))
                       for c in range(n)] for r in range(n)])
    isb = np.array([[ch == "#" for ch in row[:n]] for row in grid[:n]]).ravel()
    if not isb.any() or isb.all():
        return None
    best = None
    for vals in (grey.ravel(), local.ravel()):
        b = isb[np.argsort(vals, kind="stable")]
        # A cut after the k darkest cells: the lights among them and the blocks past them.
        miss = int((np.cumsum(~b)[:-1] + (b.sum() - np.cumsum(b)[:-1])).min())
        best = miss if best is None else min(best, miss)
    return best


def blurred_framing(framed, grid, fits):
    """The index of the framing of `framed` ([(gray, ys, xs)], framings()) whose cells the classifier reads
    when no framing's blocks are sure (sure_framing None): the one with the fewest blurred_misses, at most
    BLURRED_MISS (the best-fitting by `fits` of those alike); None when none is. A grey or screened print's
    blocks are a mid grey or a dot screen whose open paper cell_paper counts (Otsu's cut), and a 1980s scan
    brighter on one side holds lights darker than another side's blocks; blurred to a tone each block is
    darker than the lights about it. 10-27: of 239 cached crops of Times rows held short with no cell classified,
    59 not sure by blocks_ranked frame so (7 with no miss, 52 with 1-3). Their classifier decodes (vetoed,
    classified_reads, fitted_reads, unlisted_reads on the cached readings) fill 601 blank lights, every letter
    crossing a held answer the held one (891) but 3 where the held answer was wrong (ETHER, REVISER,
    PACEWORDS); one held light read otherwise on an unchecked cell (times-14534 TEAN, printed JEAN, held LEAN).
    At 4-6 misses two decodes cross a held answer otherwise (RESOURCE, MERCHANTS), unchecked. A lattice a
    half cell off splits every block between two cells (dozens of misses)."""
    best = None
    for i, (g, ys, xs) in enumerate(framed):
        if not isinstance(g, np.ndarray):
            continue
        miss = blurred_misses(g, grid, (ys, xs))
        if miss is None or miss > BLURRED_MISS:
            continue
        if best is None or (miss, -fits[i]) < best[0]:
            best = ((miss, -fits[i]), i)
    return None if best is None else best[1]


#: lettered_framing: the fewest letters of the reading's own accepted lights a framing's classifier reading is
#: judged on, and the share of them its likeliest letters must be.
LETTERED_MIN, LETTERED_AGREE = 30, 0.9


def lettered_framing(framed, grid, letters):
    """(index, probabilities) of the framing of `framed` ([(gray, ys, xs)], framings()) whose cells the
    classifier reads when no framing's blocks are sure or blurred (sure_framing, blurred_framing None): the one
    whose likeliest letter is the reading's own (`letters`, {cell: letter} of the lights read_framed accepted
    off its lattices, at least LETTERED_MIN) in LETTERED_AGREE of those cells or more, the most so; with its
    classified() probabilities over every light's cell; None when none is. A lattice a half cell off cuts each
    letter in two (the classifier reads a third of them, if that); another grid's lights read no word of this
    one's. 10-27 (r32): of 145 cached crops of unplanned Times rows held short with no cell classified (1970s-90s
    most: grey or uneven prints, blocks a block test misses), 79 frame so (agreement 0.90-1.0; the rest under
    0.90 or fewer than LETTERED_MIN letters read). The classifier decode (vetoed, classified_reads, fitted_reads,
    unlisted_reads) on their cached readings fills 955 of their 1,255 blank lights, 17 puzzles whole; every letter
    crossing a held answer is the held one (1,594) but 3, each a held answer the clue proves wrong and the
    classifier vetoes: times-16283 SUNNING (RUNNING, "May walking races be won thus in succession?"), times-15655
    BITCH (DITCH, "Drop in the ocean"), times-14816 HORTENSIA (HORTENSIO, "Wild hero is not seen in Padua")."""
    if len(letters) < LETTERED_MIN:
        return None
    cells = list(dict.fromkeys(rc for cs in lights(grid).values() for rc in cs))
    best = None
    for i, (g, ys, xs) in enumerate(framed):
        if not isinstance(g, np.ndarray):
            continue
        probs = classified({rc: glyph(g, ys, xs, *rc) for rc in cells})
        agree = sum(AZ[int(np.argmax(probs[rc]))] == ch for rc, ch in letters.items() if rc in probs) / len(letters)
        if agree >= LETTERED_AGREE and (best is None or agree > best[0]):
            best = (agree, i, probs)
    return None if best is None else best[1:]


def sure_framing(framed, grid, fits):
    """The index of the framing of `framed` ([(gray, ys, xs)], framings()) whose cells the classifier
    reads: the best-fitting one by `fits` (each one's block_agreement) when blocks_sure, else the
    best-fitting other one that is; None when none is. A few pixels apart, two framings of a heavy
    print read alike (0.969 each, times-20419): the first missed one block, the other none (10-25: 1
    of 152 short Times grids with no cell classified)."""
    for i in sorted(range(len(framed)), key=lambda i: -fits[i]):
        g, ys, xs = framed[i]
        if blocks_sure(g, grid, (ys, xs), fits[i]):
            return i
    return None


# ------------------------------------------------------------ reading

#: Each light is read from these renderings of its cells; a print that is
#: too heavy for one is often clean in another.
VARIANTS = {
    "raw": lambda a: a,
    "lighter": lambda a: (255 * (a / 255.0) ** 0.6).astype(np.uint8),
    "larger": lambda a: np.asarray(Image.fromarray(a).resize((a.shape[1] * 2, a.shape[0] * 2), Image.BICUBIC)),
    "thinner": lambda a: np.asarray(Image.fromarray(a).resize((a.shape[1] * 3, a.shape[0] * 3), Image.BICUBIC)
                                    .filter(ImageFilter.MaxFilter(3))),
}


def read_lights(lts, crop, rendered=None):
    """(sure, full) for lights {key: [(row, col), ...]} whose cells crop(r, c)
    cuts out of the image: every light read in every rendering by every
    recogniser, a read counting only at the light's full length. sure is
    {cell: {letter: {(direction, rendering, recogniser)}}} for letters read at
    MIN_PROB; full is {light: every full-length word read for it}. Each recogniser output is
    kept by its cells, rendering and model (grid_ocr_cache): a crop read before reads no cell
    again, its sessions not even loaded. A light's word image is made once a rendering for
    every recogniser, and each cell's rendering once (`rendered`, see rendered_cell: shared
    by read_lattice's plain and corner-blanked reads): the same pixels render alike."""
    sure, full, models = {}, {}, None
    rendered = {} if rendered is None else rendered
    renders = list(VARIANTS.values())
    for key, cells in lts.items():
        crops = [crop(r, c) for r, c in cells]
        if any(x.size == 0 for x in crops):
            continue
        models = models or rec_models()
        images = {}

        def image(vi, crops=crops, images=images):
            got = images.get(vi)
            if got is None:
                got = images[vi] = word_image([rendered_cell(rendered, vi, renders[vi], x) for x in crops])
            return got
        for vi, ri in itertools.product(range(len(renders)), range(len(models))):
            word, probs = grid_ocr_cache.recognised(
                crops, vi, ri, models, lambda: read_word(image(vi), recognisers()[ri]))
            if len(word) != len(cells):
                continue
            full.setdefault(key, set()).add(word)
            for rc, ch, p in zip(cells, word, probs):
                if p >= MIN_PROB:
                    sure.setdefault(rc, {}).setdefault(ch, set()).add((key[1], vi, ri))
    return sure, full


def rendered_cell(rendered, vi, render, x):
    """render(x) (VARIANTS' `vi`th) of cell image `x`, kept in `rendered` by its pixels (bytes,
    shape, dtype): a cell is in two lights, read by each recogniser, and a plain cell alike in
    read_lattice's corner-blanked read; rendered once (10-26: 6,000+ renderings of ~1,100 cells
    a grid's read, ~4 s of CPU). Never written to (word_image copies it)."""
    a = np.asarray(x)
    k = (vi, a.dtype.str, a.shape, a.tobytes())
    got = rendered.get(k)
    if got is None:
        got = rendered[k] = render(x)
    return got


def sure_letters(sure):
    """{cell: letter} where SURE_READS reads give one letter surely and no read
    surely gives another (so a crossing that disagrees unreads the cell)."""
    return {rc: next(iter(v)) for rc, v in sure.items()
            if len(v) == 1 and len(next(iter(v.values()))) >= SURE_READS}


def read_grid_letters(gray, ys, xs, lts, margin=CELL_MARGIN):
    """{"letters": {cell: letter}, "grid": rows ("?" unread, "#" in no light),
    "lights": {key: word or None}, "known": [keys whose word is known()],
    "full": {key: every full-length read}} for a filled solution grid whose
    rules lie at ys and xs (a pitch of its own per cell, as listener_grid
    finds them) and whose lights are lts (reconstruct_grid.light_cells of the
    puzzle's grid). A light's word is set when every cell is read surely."""
    def crop(r, c):
        h, w = ys[r + 1] - ys[r], xs[c + 1] - xs[c]
        return gray[int(ys[r] + margin * h):int(ys[r + 1] - margin * h),
                    int(xs[c] + margin * w):int(xs[c + 1] - margin * w)]
    sure, full = read_lights(lts, crop)
    letters = sure_letters(sure)
    words = {k: "".join(letters[rc] for rc in cells) if all(rc in letters for rc in cells) else None
             for k, cells in lts.items()}
    used = {rc for cells in lts.values() for rc in cells}
    grid = ["".join(letters.get((r, c), "?") if (r, c) in used else "#" for c in range(len(xs) - 1))
            for r in range(len(ys) - 1)]
    return {"letters": letters, "grid": grid, "lights": words, "full": full,
            "known": sorted(k for k, w in words.items() if w and known(w))}


#: A glyph-matched letter must be this much likelier (in likeness, summed
#: over a light's matched cells) than the next reading that makes a word.
MATCH_MARGIN = 0.05
#: A cell's letters tried are those within MATCH_SPREAD of its best, at most
#: MATCH_TRIES of them; a light is matched with at most MATCH_CELLS unread.
MATCH_SPREAD, MATCH_TRIES, MATCH_CELLS = 0.15, 4, 3


def matched_letters(read, glyphs, numbers, lts, allowed=None, printed=None, models=None):
    """{cell: letter} for the cells `read` ({cell: letter}, the recogniser's
    sure letters of the cells with no clue number) leaves unread, by glyph:
    each is matched to the mean glyph of each letter read (letter_models),
    its clue number's corner left out (the recogniser reads a number run
    into a D or an O as a B). Only the letters `allowed` ({cell: letters}:
    the recogniser's evidence, see read_framed) are tried, and a cell whose
    best match is not allowed is left unread: the glyph and the recogniser
    must agree. A light with up to MATCH_CELLS cells unread takes the
    likeliest letters that make it an answer(), by MATCH_MARGIN over any other
    such reading; each settled letter then counts in its crossing light,
    until none settles. A crossing it fills must be known() too, or a word
    a recogniser read that light as whole (`printed`: {light key: reads};
    a name such as OTRANTO is no known() word)."""
    models = models or letter_models(glyphs, read)
    tries = {}
    for rc in glyphs:
        if rc not in read:
            rank = ranked(glyphs[rc], models, unnumbered(numbers.get(rc)))
            ok = AZ if allowed is None else allowed.get(rc, "")
            if rank and rank[0][0] in ok:
                tries[rc] = [(ch, s) for ch, s in rank[:MATCH_TRIES]
                             if s >= rank[0][1] - MATCH_SPREAD and ch in ok]
    letters, out = dict(read), {}
    through = {}
    for cells in lts.values():
        for rc in cells:
            through.setdefault(rc, []).append(cells)

    reads = {tuple(cells): (printed or {}).get(key, ()) for key, cells in lts.items()}

    def fits(cells, have):
        """Whether the light can still be a known() or printed word: with
        one cell open, some letter there makes one; with more, it may."""
        open_ = [rc for rc in cells if rc not in have]
        if len(open_) > 1:
            return True
        return any(known(w) or w in reads[tuple(cells)]
                   for w in ("".join(have.get(rc) or ch for rc in cells) for ch in (AZ if open_ else "-")))

    settled = True
    while settled:
        settled = False
        for cells in lts.values():
            open_ = [rc for rc in cells if rc not in letters]
            if not open_ or len(open_) > MATCH_CELLS or any(rc not in tries for rc in open_):
                continue
            words = []
            for combo in itertools.product(*(tries[rc] for rc in open_)):
                got = dict(zip(open_, (ch for ch, _ in combo)))
                word = "".join(letters.get(rc) or got[rc] for rc in cells)
                have = {**letters, **got}
                if answer(word, reads[tuple(cells)]) and all(fits(other, have) for rc in open_
                                                             for other in through[rc] if other is not cells):
                    words.append((sum(s for _, s in combo), got))
            words.sort(key=lambda t: -t[0])
            if words and (len(words) == 1 or words[0][0] - words[1][0] >= MATCH_MARGIN * len(open_)):
                letters.update(words[0][1])
                out.update(words[0][1])
                settled = True
    return out


def unnumbered_reads(plain, bare, glyphs, read, numbers):
    """{cell: letter} for the numbered cells of a grid that prints no clue
    numbers, read like any other cell: where the plain and corner-blanked
    reads (`plain`, `bare`: sure_letters) give one letter and it is the
    whole glyph's best match to the letters `read` elsewhere. The recogniser
    reads a light's first I as a sure T; the glyph tells them apart."""
    models = letter_models(glyphs, read)
    return {rc: ch for rc, ch in plain.items() if rc in numbers and bare.get(rc) == ch
            and best_match(glyphs[rc], models, None, ch)}


def best_match(g, models, number, ch):
    """Whether glyph `g` (its clue `number`'s corner left out) matches no
    letter model better than `ch`'s. A letter no plain cell was read as has
    no model, so no glyph can speak against it: a G printed only at the
    start of lights (GERFALCON, GATECRASH) would otherwise never be read."""
    return ch not in models or [m for m, _ in ranked(g, models, unnumbered(number))[:1]] == [ch]


def numbered_letters(lts, letters, numbers, allowed, printed):
    """{cell: letter} for the numbered cells of a grid that prints its clue
    numbers, where the number spoils the glyph match: a light whose one
    unread cell is numbered takes the one letter `allowed` there that makes
    a known() word, when that word is one word, not a run-together (an H
    read as N makes NARD + COURT), a recogniser read the light whole as it
    (`printed`) and each crossing light through the cell, read in full, is
    an answer() with it. Each settled letter counts in its crossing lights,
    until none settles."""
    letters, out = dict(letters), {}
    through = {}
    for key, cells in lts.items():
        for rc in cells:
            through.setdefault(rc, []).append(key)
    settled = True
    while settled:
        settled = False
        for key, cells in lts.items():
            open_ = [rc for rc in cells if rc not in letters]
            if len(open_) != 1 or open_[0] not in numbers:
                continue
            rc = open_[0]
            words = {ch: "".join(letters.get(x) or ch for x in cells) for ch in sorted(allowed.get(rc, ()))}
            fit = [ch for ch, w in words.items() if known(w)]
            if len(fit) != 1 or words[fit[0]] not in printed.get(key, ()) or words[fit[0]].lower() not in wordnet():
                continue
            ch = fit[0]
            if all(answer("".join(letters.get(x) or ch for x in lts[k]), printed.get(k, ()))
                   for k in through[rc] if k != key and all(x in letters or x == rc for x in lts[k])):
                letters[rc] = out[rc] = ch
                settled = True
    return out


def whole_reads(lts, letters, allowed, printed, numbered, glyphs, models):
    """{cell: letter} for lights a recogniser read whole as exactly one
    WordNet word of 4+ letters that agrees with every letter read or settled
    (`letters`) and `allowed` there. A heavy print's letters are rarely each
    read surely, yet its lights are read whole. A `numbered` cell ({cell:
    number}, a grid printing them) left open must have a letter model and
    match it best (the number makes a D a B: DROWN read as BROWN), or a
    crossing light's every read that is an answer() of 4+ letters agreeing
    with `letters` must give it that letter: the word, not the glyph, is
    the evidence, so a crossing read of the same spoilt glyph as no word
    says nothing. Each settled letter counts in its crossing lights, until
    none settles."""
    letters, out = dict(letters), {}
    through = {}
    for key, cells in lts.items():
        for rc in cells:
            through.setdefault(rc, []).append(key)

    def agree(key, w):
        return all(letters.get(rc, ch) == ch and ch in allowed.get(rc, ()) for rc, ch in zip(lts[key], w))

    def words(key):
        return {w for w in printed.get(key, ()) if len(w) >= 4 and w.lower() in wordnet() and agree(key, w)}

    whole = {}

    def crossed(key, rc, ch):
        for k in through[rc]:
            if k not in whole:
                whole[k] = {w for w in printed.get(k, ()) if len(w) >= 4 and answer(w, printed[k])}
        return any({w[lts[k].index(rc)] for w in whole[k] if agree(k, w)} == {ch} for k in through[rc] if k != key)

    settled = True
    while settled:
        settled = False
        for key, cells in lts.items():
            if all(rc in letters for rc in cells):
                continue
            fit = {w for w in words(key)
                   if all(ch in models and best_match(glyphs[rc], models, numbered[rc], ch) or crossed(key, rc, ch)
                          for rc, ch in zip(cells, w) if rc in numbered and rc not in letters)}
            if len(fit) == 1:
                w = fit.pop()
                for rc, ch in zip(cells, w):
                    if rc not in letters:
                        letters[rc] = out[rc] = ch
                settled = True
    return out


def framings(gray, grid):
    """[(gray, ys, xs)]: the lattices a grid image may lie on: its largest
    patch of ink straightened() and ruled by rules(), and (a crop that is no
    clean frame: a column cut off, a caption touching) that patch's
    lattice() between its outer rules or fitted in it, evenly apart."""
    n = len(grid)
    box = trove_grid.largest_component(gray < trove_grid.otsu(gray))
    if box is None:
        raise ValueError("no ink in the image")
    tried = []
    patch = np.asarray(straightened(Image.fromarray(gray[box[1]:box[3] + 1, box[0]:box[2] + 1])))
    try:
        ys, xs = rules(patch, grid)
        steps = np.concatenate([np.diff(ys), np.diff(xs)])
        if steps.min() > 0.5 * np.median(steps):
            tried.append((patch, ys, xs))
    except ValueError:
        pass
    for tight in (True, False):
        try:
            tried.append((gray, *even(lattice(gray, n, tight), n)))
        except ValueError:
            pass
    if not tried:
        raise ValueError("no lattice in the image")
    return tried


#: How far under a matched lattice's block agreement (read_framed's `framing`) another framing's
#: may read and still be read whole with it: 0.03 is ~7 cells of a 15x15 grid, a frame's or a heavy
#: letter's worth; a framing that missed a row or column reads 0.1-0.2 under. Such a framing reads
#: only the cells whose rules lie within FRAMING_ALIGN of a cell's pitch of the matched lattice's.
FRAMING_SLACK, FRAMING_ALIGN = 0.03, 0.15


def contrast_lattice(gray, grid):
    """(x0, y0, pitch_x, pitch_y) at which `grid`'s light cells are brightest and its blocks darkest in image `gray`, each
    cell taken whole: a rule a fraction of a cell off carries paper into a block and black into a light, so the optimum
    is sharp. (fitted_lattice and block_agreement look at each cell's middle, which reads alike a third of a cell off.)
    The pitch is within 0.85-1.03 of the image's over the grid's cells; each axis in turn, twice."""
    n = len(grid)
    h, w = gray.shape
    light = np.array([[ch != "#" for ch in row[:n]] for row in grid[:n]])
    table = np.pad(gray.astype(np.float64).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    weight = np.where(light, 1.0 / light.sum(), -1.0 / max((~light).sum(), 1))

    def rules_at(offset, pitch, size):
        return np.clip(np.round(offset + pitch * np.arange(n + 1)).astype(int), 0, size)
    lat = [0.0, 0.0, w / n, h / n]
    for _ in range(2):
        for axis, size, across, t, wt in ((0, w, h, table, weight), (1, h, w, table.T, weight.T)):
            # The other axis's rules held: each of its cells' mean, summed from the picture's edge along this one, so
            # that every (offset, pitch) of this axis is scored at once.
            held = rules_at(lat[1 - axis], lat[3 - axis], across)
            run = (t[held[1:]] - t[held[:-1]]) / np.maximum(np.diff(held), 1)[:, None]
            cell_size = size / n
            pitches = np.arange(0.85, 1.03, 0.002) * cell_size
            offsets = [np.arange(-0.3 * cell_size, size - n * p + 0.3 * cell_size + 1, 1.0) for p in pitches]
            p = np.repeat(pitches, [len(o) for o in offsets])
            o = np.concatenate(offsets)
            at = rules_at(o[:, None], p[:, None], size)
            means = np.diff(run[:, at], axis=2) / np.maximum(np.diff(at), 1)
            best = np.lexsort((p, o, np.einsum("rc,rkc->k", wt, means)))[-1]
            lat[axis], lat[axis + 2] = o[best], p[best]
    return tuple(float(v) for v in lat)


def drifted_framing(gray, grid, framed):
    """[(gray, ys, xs)]: the lattice fitted to the grid's blocks (contrast_lattice), where it is
    sure (blocks_sure) and every lattice of `framed` lies over FRAMING_ALIGN of a cell off it; else []. block_agreement
    reads a lattice a third of a cell off as 1.0, its cells' paper still on the right side of the cut, while the
    letters are cut in half: telegraph-14345, a sharp picture, was read on lattices 0.3-0.4 cell off (45 of 152 cells
    surely, five filed words wrong; on the fitted lattice 137, 136 right). A crop with a margin, or a gutter in its
    frame, is not its grid frame to frame."""
    n = len(grid)
    lat = contrast_lattice(gray, grid)
    ys, xs = even(lat, n)
    if not blocks_sure(gray, grid, (ys, xs), block_agreement(gray, grid, (ys, xs))):
        return []
    box = None
    for g, fys, fxs in framed:
        ox = oy = 0
        if g is not gray:
            box = box or trove_grid.largest_component(gray < trove_grid.otsu(gray))
            ox, oy = box[0], box[1]
        off = max(np.abs(np.add(fys, oy) - ys).max(), np.abs(np.add(fxs, ox) - xs).max())
        if off <= FRAMING_ALIGN * min(lat[2], lat[3]):
            return []
    return [(gray, ys, xs)]


def aligned_framings(gray, grid, framed):
    """(framed, {index: cells}) of read_framed's lattices `framed` ([(gray, ys, xs)], the matched
    lattice first, in `gray`'s pixels): a framing whose blocks agree within FRAMING_SLACK of the
    matched lattice's is read whole; one further under cuts other cells where its rules drift off
    the grid's (a row missed: 13746's framings read 15 rows over 12), and reads only the cells whose
    four rules lie within FRAMING_ALIGN of the matched lattice's (its index's cells), or not at all.
    10-26: times-3938's 0.796 framing of a grid matched at 1.0 read 1-down ESTEEM on cells not the
    grid's (LETTER), and 1-across was fitted EASTCARD on its E (LASTCARD)."""
    n = len(grid)
    mys, mxs = framed[0][1], framed[0][2]
    top = block_agreement(gray, grid, (mys, mxs))
    reach = FRAMING_ALIGN * (mys[-1] - mys[0]) / n
    keep, only, box = [framed[0]], {}, None
    for g, ys, xs in framed[1:]:
        if block_agreement(g, grid, (ys, xs)) >= top - FRAMING_SLACK:
            keep.append((g, ys, xs))
            continue
        oy = ox = 0
        if g is not gray:
            # framings()' ruled patch: the largest ink of the image, cut out.
            if box is None:
                box = trove_grid.largest_component(gray < trove_grid.otsu(gray))
            ox, oy = box[0], box[1]
        rows = [r for r in range(n) if abs(ys[r] + oy - mys[r]) <= reach and abs(ys[r + 1] + oy - mys[r + 1]) <= reach]
        cols = [c for c in range(n) if abs(xs[c] + ox - mxs[c]) <= reach and abs(xs[c + 1] + ox - mxs[c + 1]) <= reach]
        if rows and cols:
            only[len(keep)] = {(r, c) for r in rows for c in cols}
            keep.append((g, ys, xs))
    return keep, only


def named_reads(lts, accepted, every, printeds):
    """{key: word} for lights not `accepted` that are no listed() word (a name, a run-together phrase:
    BANVILLE, SIRNATHANIEL) but whose every cell is read: the letter of an accepted crossing, else
    a sure letter (`every`), the two agreeing where both are read, and some recogniser read the light
    itself, whole, as exactly that word (`printeds`: each lattice's {key: whole reads}). The cell
    letters are each read once and the lights built from them, so the crossings agree by
    construction; a word of under three letters is left. Each light taken counts for its crossings."""
    have, out = dict(accepted), {}
    settled = True
    while settled:
        settled = False
        crossing = {rc: ch for key, w in have.items() for rc, ch in zip(lts[key], w)}
        for key, cells in lts.items():
            if key in have or len(cells) < 3:
                continue
            word, open_at = "", []
            for i, rc in enumerate(cells):
                sure = next((e[rc] for e in every if rc in e), None)
                ch = crossing.get(rc, sure)
                if ch is None or (sure and sure != ch):
                    break
                if sure is None:
                    open_at.append(i)  # a cell no read is sure of: the accepted crossing's letter stands
                word += ch
            else:
                # the whole read spells it, but at a cell the crossing alone settles (BRAVI for BRAVO)
                if any(len(w) == len(word) and all(w[i] == word[i] for i in range(len(word)) if i not in open_at)
                       for p in printeds for w in p.get(key, ())):
                    have[key] = out[key] = word
                    settled = True
                    break
    return out


def read_framed(image, grid, bounded=False, classify=False, lean=False, enums=None, framing=None, named=False, prove=False,
                fitted=()):
    """read_answers for an image that is the grid, read on each of its
    framings(). The lattice reading the most cells surely fits best (blocks
    read alike on a lattice half a cell off; letters do not): its accepted
    lights stand, and another lattice's stand too where every cell agrees
    with the letters read so far, its sure letters first (a few pixels
    apart, two lattices cut a heavy print's letters differently, and each
    reads lights the other misses). Its "blocks" is the best framing's
    block_agreement. With `bounded`, a grid whose blocks read below
    SURE_BLOCKS keeps only its bounded() lights. With `classify` (a Times
    print, which the cell classifier was trained on) and blocks read at
    SURE_BLOCKS, or a heavy print's every block found (blocks_sure), the classifier checks every accepted light (vetoed()) and
    decodes the rest (classified_reads()). A `framing` (x0, y0, pitch_x, pitch_y) found
    outside, file_archive_org_puzzles.matched_box's, is one more lattice, read like the rest.
    `fitted` (drifted_framing's [(gray, ys, xs)]) is filled()'s second reading alone: that lattice goes first, the others
    are held to it, it is the one classified, a word the readers' own letters do not bear is left out (outread), and no
    framing or probabilities of the crop are kept: the checks after a reading take the first reading's."""
    crop_key = _crop_key(image, grid)
    gray = np.asarray(Image.open(image).convert("L"))
    framed = framings(gray, grid)
    if framing is not None:
        # 10-26: framings() of a matched grid's crop missed 3 of 15 rows (times-13746: matched at
        # 1.0, framed at 0.738); the matched lattice itself is the grid's.
        framed = [(gray, *even(framing, len(grid)))] + framed
    framed = list(fitted) + framed
    if framing is not None or fitted:
        framed, only = aligned_framings(gray, grid, framed)
    else:
        only = {}
    lts = lights(grid)

    def within(read, i):
        # A framing far off the matched lattice reads only the lights on cells it cuts as it does.
        ok = only.get(i)
        if ok is None:
            return read
        acc, st, sure_at, printed = read
        whole = {k for k, cells in lts.items() if all(rc in ok for rc in cells)}
        return ({k: w for k, w in acc.items() if k in whole}, st, {rc: ch for rc, ch in sure_at.items() if rc in ok},
                {k: (v if k in whole else set()) for k, v in printed.items()})
    if lean:
        # Each lattice read costs ~480 recogniser runs (~25 s of CPU). The lattice whose blocks
        # fit best is read first, and when it accepts every light the others can add none (take()
        # and the rules only fill lights not accepted): they are not read.
        fits = [round(block_agreement(g, grid, (ys, xs)), 3) for g, ys, xs in framed]
        done, nlights = {}, len(lights(grid))
        for i in sorted(range(len(framed)), key=lambda i: -fits[i]):
            done[i] = within(read_lattice(*framed[i], grid, blocks=fits[i]), i)
            if len(done[i][0]) == nlights:
                break
        reads = [done[i] for i in sorted(done)]
        best = max(range(len(framed)), key=lambda i: fits[i])
        blocks, lat = fits[best], framed[best]
    else:
        reads = [within(read_lattice(g, ys, xs, grid), i) for i, (g, ys, xs) in enumerate(framed)]
        fits = [r[1]["blocks"] for r in reads]
        best = max(range(len(reads)), key=lambda i: reads[i][1]["blocks"])
        blocks, lat = reads[best][1]["blocks"], framed[best]
    # The classifier reads a heavy print's grid too (blocks_sure): every block found, a few
    # inked letters read as blocks; on the best-fitting framing that is so (sure_framing), the
    # best one when it is.
    at = 0 if fitted else sure_framing(framed, grid, fits)
    # A grey print's blocks, none sure by their paper: the framing whose blocks are its darkest cells blurred
    # (blurred_framing). Here only, not in sure_framing: framed_version (grid_ocr_cache) stays, and the
    # framing kept below is the one cell_probs takes.
    blurred = at is None and classify and (at := blurred_framing(framed, grid, fits)) is not None
    reads.sort(key=lambda r: -r[1]["cellsSure"])
    lts = lights(grid)
    accepted, stats, every, _ = reads[0]
    barred = enum_clashes(lts, enums)
    accepted = {k: w for k, w in accepted.items() if k not in barred}
    taken = {rc: ch for key, w in accepted.items() for rc, ch in zip(lts[key], w)}

    def take(key, word):
        cells = lts[key]
        if key not in accepted and key not in barred and not unsettled(word, [every.get(rc) for rc in cells]) \
                and sure_clashes(word, [every.get(rc) for rc in cells]) < CLASH_MAX and all(
                taken.get(rc, ch) == ch for rc, ch in zip(cells, word)):
            accepted[key] = word
            taken.update(zip(cells, word))
    for more, _, _, _ in reads[1:]:
        for key, word in more.items():
            take(key, word)
    for key, word in agreed_reads(lts, reads).items():
        take(key, word)
    everys, printeds = [r[2] for r in reads], [r[3] for r in reads]
    # Each light taken settles letters for its crossings: the rules run
    # again until none takes a light.
    while True:
        before = len(accepted)
        accepted.update(crossed_reads(lts, accepted, every))
        accepted.update(numbered_swaps(lts, accepted, everys))
        accepted.update(listed_reads(lts, accepted, everys))
        accepted.update(plain_swaps(lts, accepted, everys))
        accepted.update(whole_listed(lts, accepted, printeds))
        mended = {k: w for k, w in mended_reads(lts, accepted, printeds).items() if k not in barred}
        accepted.update(mended)
        for key in barred:
            accepted.pop(key, None)
        if len(accepted) == before and not mended:
            if not named:
                break
            names = named_reads(lts, accepted, [r[2] for r in reads], printeds)
            if not names:
                break
            accepted.update(names)
    # A grid no framing's blocks judge (neither sure nor blurred): the framing whose classifier letters are the
    # reading's own (lettered_framing). Here only, as blurred_framing: framed_version stays.
    lettered = None
    if at is None and classify:
        lettered = lettered_framing(framed, grid, {rc: ch for key, w in accepted.items() for rc, ch in zip(lts[key], w)})
        if lettered is not None:
            at = lettered[0]
    sure = at is not None
    clat = framed[at] if sure else lat
    # framings() and its fits are _crop_framed's own, but for a matched lattice put first: the
    # checks after the reading (cell_probs, crop_strips) take this framing, not framed again.
    seen = framing is None and not fitted and crop_key is not None and _crop_key(image, grid) == crop_key
    disk = grid_ocr_cache.framed_paths(image, grid) if seen else None
    if seen:
        _keep_framed(crop_key, clat if sure else None)
        # On disk too (grid_ocr_cache.keep_framing): a later unit whose reading solved() kept frames nothing.
        grid_ocr_cache.keep_framing(disk, clat if sure else None, sure and clat[0] is gray)
    # The lights a check below drops stay dropped (corroborated_reads takes none of them again).
    refused = set(barred)
    if bounded and blocks < SURE_BLOCKS:
        seen = blocks_read(lat[0], lat[1:], len(grid))
        before = set(accepted)
        accepted = {key: w for key, w in accepted.items()
                    if bounded_light(lts[key], key[1], seen, w, [p.get(key, ()) for p in printeds])}
        refused |= before - set(accepted)
    more, probs = {}, None
    if classify and sure and prove:
        # A print the classifier was not trained on (`prove`): it reads this grid only where its own top letters
        # agree with the lights already accepted (CLASS_TRUST), else nothing is classified.
        g, ys, xs = clat
        if lettered is None:
            probs = classified({rc: glyph(g, ys, xs, *rc) for cells in lts.values() for rc in cells})
        else:
            probs = lettered[1]
        if not trusted(lts, accepted, probs):
            classify = False
            probs = None
    if classify and sure:
        # The classifier reads the best-fitting sure lattice's cells: an accepted
        # light it surely reads otherwise is dropped, and the lights left are
        # decoded from its letters.
        g, ys, xs = clat
        probs = lettered[1] if lettered is not None else classified(
            {rc: glyph(g, ys, xs, *rc) for cells in lts.values() for rc in cells})
        if seen and not fitted:
            # cell_probs' very probabilities (the same framing's cells, in the same order).
            _CELL_PROBS_SEEN["last"] = ((crop_key, dict(probs)), *_CELL_PROBS_SEEN.get("last", ())[:CROP_FRAMED_KEPT - 1])
            grid_ocr_cache.keep_probs(disk, probs)
        dropped = vetoed(lts, accepted, probs)
        refused |= set(dropped)
        accepted = {k: w for k, w in accepted.items() if k not in dropped}
        more = classified_reads(lts, accepted, probs)
        accepted.update(more)
        stats = {**stats, "vetoed": len(dropped), "classified": len(more)}
        if blocks < SURE_BLOCKS:
            stats["heavy"] = True
        if at != best:
            stats["sureFraming"] = at
        if blurred:
            stats["blurred"] = True
        if lettered is not None:
            stats["lettered"] = True
        if enums is not None:
            fit = fitted_reads(lts, accepted, probs, enums)
            accepted.update(fit)
            stats["fitted"] = len(fit)
            # A name or run-together no word list holds, read twice over: every crossing accepted.
            named = unlisted_reads(lts, accepted, probs, enums)
            accepted.update(named)
            stats["unlisted"] = len(named)
    if sure and len(accepted) < len(lts):
        # The cell classifier is a second vote wherever the recogniser's reading of a light leaves a cell open,
        # trusted() or not (corroborated_reads): where the print is not one it was trained on only these cells'
        # letters are asked of it. The count is kept (0 too): the grid has been looked at.
        left = [key for key in lts if key not in accepted and key not in refused]
        found = {}
        if left:
            if probs is None:
                g, ys, xs = clat
                vote = classified({rc: glyph(g, ys, xs, *rc) for key in left for rc in lts[key]})
            else:
                vote = probs
            found = corroborated_reads(lts, accepted, every, printeds, vote, enums, refused)
            swapped = {f"{k[0]}-{k[1]}": [accepted[k], w] for k, w in found.items() if k in accepted and accepted[k] != w}
            accepted.update(found)
            if swapped:
                stats = {**stats, "swapped": swapped}
        stats = {**stats, "corroborated": len(found)}
    accepted = {k: w for k, w in accepted.items() if k not in barred}
    if fitted:
        # Every rule above has had its say: a word the readers' own letters do not bear is no fill.
        g, ys, xs = clat
        out, _ = outread_lights(lts, accepted, everys, printeds, probs,
                                lambda cells: classified({rc: glyph(g, ys, xs, *rc) for rc in cells}))
        accepted = {k: w for k, w in accepted.items() if k not in out}
    stats = {**stats, "blocks": blocks, "accepted": len(accepted), "lattices": len(reads)}
    short = [key for key in lts if key not in accepted]
    if enums is not None and classify and sure and 0 < len(short) <= STRIP_MAX:
        g, ys, xs = clat
        strips = {k: light_strip(g, ys, xs, lts[k]) for k in short}
        # With each cell's classifier probabilities: a word the VLM gives stands only where the
        # classifier finds each of its letters possible (VLM_FLOOR).
        stats["strips"] = {f"{k[0]}-{k[1]}": {"png": png, "p": [[round(float(x), 5) for x in probs[rc]] for rc in lts[k]]}
                           for k, png in strips.items() if png}
    elif enums is not None and sure and probs is None and 0 < len(short) <= STRIP_MAX:
        # No classifier probabilities (a print it was not trained on, not trusted()): the strip's second reader is the
        # recogniser's own whole reads of the light (strip_reads), which the VLM's letters must equal (read_agreed).
        g, ys, xs = clat
        whole = {k: strip_reads(printeds, k, len(lts[k])) for k in short if k not in refused}
        stats["readStrips"] = {f"{k[0]}-{k[1]}": {"png": png, "reads": w} for k, w in whole.items()
                               if w and (png := light_strip(g, ys, xs, lts[k]))}
    return accepted, stats


def strip_reads(printeds, key, size):
    """The whole reads (`printeds`: each lattice's {key: reads}) of light `key` that are `size` capital letters: the words a
    recogniser read the light as, from which a VLM reading of its strip may take its word (read_agreed)."""
    return sorted({w for p in printeds for w in p.get(key, ()) if len(w) == size and w.isalpha() and w.isupper()})


#: A print the classifier was not trained on is classified where its top letters equal the letters of the lights the
#: recogniser accepted in at least CLASS_TRUST of those cells, over at least CLASS_TRUST_CELLS cells (trusted()).
CLASS_TRUST, CLASS_TRUST_CELLS = 0.9, 40


def trusted(lts, accepted, probs):
    """Whether the classifier's top letters (`probs`) agree with the accepted lights' letters in CLASS_TRUST of their
    cells (at least CLASS_TRUST_CELLS): the grid's own measure of how well it reads this print."""
    cells = {rc: ch for k, w in accepted.items() for rc, ch in zip(lts[k], w) if rc in probs}
    if len(cells) < CLASS_TRUST_CELLS:
        return False
    return sum(AZ[int(np.argmax(probs[rc]))] == ch for rc, ch in cells.items()) >= CLASS_TRUST * len(cells)


#: A grid read but for at most this many lights (2: on 19 partial puzzles 5 cost 21 VLM asks
#: for one completion) keeps each one's strip of cells
#: (light_strip) in its stats, for the VLM to be asked the word of ("strips", with the classifier's probabilities; a
#: print with none: "readStrips", with the light's whole reads, strip_reads).
STRIP_MAX = 2
#: The share of a cell kept in from its rule in a strip (CELL_MARGIN's 12% cuts the
#: number's corner and the stroke of a letter the print crowds to the edge).
STRIP_MARGIN = 0.04
#: The height of a strip's cells, pixels.
STRIP_HIGH = 96


def light_strip(gray, ys, xs, cells):
    """The PNG (base64 text) of light `cells` on the rules (ys, xs) of `gray`: its cells in a
    row, in order, each STRIP_HIGH pixels high, a gap between them."""
    import base64
    import io
    parts = []
    for r, c in cells:
        a = between(gray, ys, xs, r, c, STRIP_MARGIN)
        if a.size == 0:
            return None
        w = max(1, round(a.shape[1] * STRIP_HIGH / a.shape[0]))
        parts.append(np.asarray(Image.fromarray(a).resize((w, STRIP_HIGH), Image.BICUBIC)))
        parts.append(np.full((STRIP_HIGH, 12), 255, np.uint8))
    row = np.pad(np.concatenate(parts[:-1], 1), ((12, 12), (12, 12)), constant_values=255)
    buf = io.BytesIO()
    Image.fromarray(row).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


#: A grid whose blocks read on some framing at this share of cells is the
#: puzzle's: every light read off it stands.
SURE_BLOCKS = 0.97


def cell_probs(image, grid):
    """{cell: 26 letter probabilities} of the cell classifier over every light's cell of
    solution-grid `image` (the crop read_framed reads), on the framing sure_framing picks:
    the probabilities read_framed's classify step reads (its `lean` lattice). None when no
    framing's blocks are sure (blocks_sure: read_framed classifies nothing then) or no lattice
    lies on the image. Outside read_framed (solution_key stays the reader's): the uncrossed
    check of file_archive_org_puzzles asks it only of the lights it would leave out. Those
    read_framed classified on this crop as it is (_CELL_PROBS_SEEN) are taken as they are."""
    key = _crop_key(image, grid)
    if key is not None:
        for k, probs in _CELL_PROBS_SEEN.get("last", ()):
            if k == key:
                return dict(probs)
    got = _crop_framed(image, grid)
    if got is None:
        return None
    # Kept on disk by the crop's bytes (grid_ocr_cache.keep_probs: read_framed's or an earlier check's).
    disk = grid_ocr_cache.framed_paths(image, grid) if key is not None else None
    kept = grid_ocr_cache.kept_probs(disk)
    if kept is not None:
        return kept
    g, ys, xs = got
    probs = classified({rc: glyph(g, ys, xs, *rc) for cells in lights(grid).values() for rc in cells})
    grid_ocr_cache.keep_probs(disk, probs)
    return probs


def _crop_framed(image, grid):
    """(gray, ys, xs) of the framing sure_framing picks on solution-grid crop `image` for `grid`
    (cell_probs' and crop_strips'), or None: the image unreadable or framings() raising ValueError, no
    lattice on it, or no framing's blocks sure. The last CROP_FRAMED_KEPT kept (_CROP_FRAMED) by the
    crop file's path, size and time and the grid: answers_only's checks and strip cuts
    (checked_answers, late_strips, candidate_reads each pass, clash_reads) ask it of one crop up to
    ~6 times a title, and framings() alone is ~3 s of CPU (10-26 live: a title's late_strips ~19 s,
    its checks 20-30 s, at load 37 on 28 cores). The same image and grid frame alike: no reading
    changes. read_framed keeps its own framing of the crop here (_keep_framed): the checks after a
    fresh reading frame nothing again."""
    key = _crop_key(image, grid)
    if key is not None:
        for k, got in _CROP_FRAMED.get("last", ()):
            if k == key:
                return got
    # Kept on disk by the crop's bytes (grid_ocr_cache.keep_framing: read_framed's or an earlier check's).
    disk = grid_ocr_cache.framed_paths(image, grid) if key is not None else None
    kept = grid_ocr_cache.kept_framing(disk, lambda: np.asarray(Image.open(image).convert("L")))
    if kept is not None:
        _keep_framed(key, kept[0])
        return kept[0]
    gray = None
    try:
        gray = np.asarray(Image.open(image).convert("L"))
        framed = framings(gray, grid)
    except (OSError, ValueError):
        framed = None
    got = None
    if framed:
        fits = [round(block_agreement(g, grid, (ys, xs)), 3) for g, ys, xs in framed]
        at = sure_framing(framed, grid, fits)
        if at is not None:
            got = framed[at]
    if key is not None:
        _keep_framed(key, got)
        if framed is not None:
            # An unreadable image or framings() raising is not kept: it may read another time.
            grid_ocr_cache.keep_framing(disk, got, got is not None and got[0] is gray)
    return got


def _crop_key(image, grid):
    """_crop_framed's key of crop file `image` for `grid`: its path, size and time, and the grid;
    None for an image that is no file."""
    try:
        st = os.stat(image)
        return (os.fspath(image), st.st_size, st.st_mtime_ns, tuple("".join(r) for r in grid))
    except (OSError, TypeError):
        return None


def _keep_framed(key, got):
    # One tuple, swapped whole: a worker thread reads it as one.
    _CROP_FRAMED["last"] = ((key, got), *_CROP_FRAMED.get("last", ())[:CROP_FRAMED_KEPT - 1])


#: {"last": ((key, framing or None), ...)}: _crop_framed's last CROP_FRAMED_KEPT crops, newest first.
_CROP_FRAMED = {}
CROP_FRAMED_KEPT = 4
#: {"last": ((key, {cell: probabilities}), ...)}: cell_probs of the last crops read_framed classified
#: (_crop_framed's keys), newest first.
_CELL_PROBS_SEEN = {}


def crop_strips(image, grid, keys):
    """{"12-across": {"png", "p"}} of lights `keys` ((number, direction)) of solution-grid `image`
    (the crop read_framed reads): read_framed's stats["strips"] for them (light_strip on the
    framing sure_framing picks, with each cell's classifier probabilities), cut after the
    reading. {} when read_framed would classify nothing (no framing's blocks_sure) or no lattice
    lies on the image. Outside read_framed (solution_key stays the reader's): answers_only asks it
    of the last lights its held file and reading leave blank whose strip read_framed did not cut
    (the reading was 3+ short, or its word was dropped after: misread_word, uncrossed)."""
    got = _crop_framed(image, grid)
    if got is None:
        return {}
    g, ys, xs = got
    lts = lights(grid)
    keys = [k for k in keys if k in lts]
    probs = _strip_probs(image, grid, got, list(dict.fromkeys(rc for k in keys for rc in lts[k])))
    out = {}
    for k in keys:
        png = light_strip(g, ys, xs, lts[k])
        if png:
            out[f"{k[0]}-{k[1]}"] = {"png": png, "p": [[round(float(x), 5) for x in probs[rc]] for rc in lts[k]]}
    return out


def _strip_probs(image, grid, framing, cells):
    """classified() of `cells` (in order: one batch) on crop_strips' `framing` of crop `image`, kept: the
    last STRIP_PROBS_KEPT batches in memory by _crop_key, and on disk beside cell_probs' file
    (grid_ocr_cache.strips_paths). Not cell_probs' own rows: the classifier's float32 rows move with
    the batch (10-26: 1-2 strips' rounded probabilities a crop differ), so only the same batch is
    taken. 10-26 live: one batch of ~16 cells ~5 s of process CPU (numpy's 28 BLAS threads on a tiny
    matrix), asked again by late_strips, each candidate_reads pass and clash_reads, and by each reread
    of a puzzle still short."""
    key = _crop_key(image, grid)
    mk = (key, tuple(cells))
    if key is not None:
        for k, probs in _STRIP_PROBS.get("last", ()):
            if k == mk:
                return probs
    disk = grid_ocr_cache.strips_paths(grid_ocr_cache.framed_paths(image, grid), cells) if key is not None else None
    probs = grid_ocr_cache.kept_probs(disk)
    if probs is None or list(probs) != list(cells):
        g, ys, xs = framing
        probs = classified({rc: glyph(g, ys, xs, *rc) for rc in cells})
        grid_ocr_cache.keep_probs(disk, probs)
    if key is not None:
        _STRIP_PROBS["last"] = ((mk, probs), *_STRIP_PROBS.get("last", ())[:STRIP_PROBS_KEPT - 1])
    return probs


#: {"last": (((_crop_key, cells), {cell: probabilities}), ...)}: _strip_probs' last batches, newest first.
_STRIP_PROBS = {}
STRIP_PROBS_KEPT = 8


def bounded_light(cells, direction, seen, word, wholes):
    """Whether a light read off a grid whose blocks read unsure stands: the
    cells either side of it read as blocks (or are off the grid), so the
    image has a light of its length there (another puzzle's grid ends its
    lights elsewhere; a heavy letter reading as a block inside one does
    not matter), and no lattice read the whole light as another listed word
    (a noisy print's B read as P: PASTILLE beside BASTILLE)."""
    dr, dc = (0, 1) if direction == "across" else (1, 0)
    (r0, c0), (r1, c1) = cells[0], cells[-1]
    ends = [(r0 - dr, c0 - dc), (r1 + dr, c1 + dc)]
    if not all(seen.get(rc, True) for rc in ends):
        return False
    return not any(w != word and listed(w) for read in wholes for w in read)


def agreed_reads(lts, reads):
    """{key: word} for lights two or more lattices (`reads`: read_lattice's)
    read surely in every cell as one word, the one listed() word among
    every lattice's whole reads of the light. A numbered cell's glyph match
    refuses REPINED, EGGDANCE, BASSANIO; a rival whole read that is a word
    (DOUR beside BOUR: with its number a D reads as a sure B) leaves the
    light unread."""
    out = {}
    for key, cells in lts.items():
        spelt = ["".join(every.get(rc, "?") for rc in cells) for _, _, every, _ in reads]
        words = {w for _, _, _, printed in reads for w in printed.get(key, ()) if listed(w)}
        if len(words) == 1 and spelt.count(next(iter(words))) >= 2:
            out[key] = words.pop()
    return out


def unsettled(word, sure):
    """Whether the lead lattice's `sure` letters (one per cell, None where
    unsure) leave another lattice's accepted `word` in doubt: they differ
    from it and, laid in place of its letters, still spell a listed() word
    (NONET read as NONER). Lead letters that spell no word (PB?VISO for
    PROVISO, NEWL?QK for NEWLOOK) are misreads that lattice's own cut made."""
    mine = "".join(ch or w for ch, w in zip(sure, word))
    return mine != word and bool(listed(mine))


#: A word another lattice reads for a light is refused where the lead lattice's sure letters (every cell it reads at
#: SURE_READS, none surely otherwise) differ from it in this many cells: two readers' sure letters against one
#: (telegraph-12890's 28-down: the lead lattice, blocks 1.0, read S, T, V, E surely; a lattice at blocks 0.8 read
#: PULE whole once, and unsettled() let it in because STVE is no word, its Y read V).
CLASH_MAX = 2


def sure_clashes(word, sure):
    """How many cells of `word` the lead lattice's `sure` letters (one per cell, None where unsure) read as another
    letter: a letter read surely there at least SURE_READS times."""
    return sum(1 for ch, w in zip(sure, word) if ch and ch != w)


def crossed_reads(lts, accepted, every):
    """{key: word} for lights not `accepted` whose every cell is read: the
    letter of an accepted light crossing it, else a sure letter (`every`)
    in a cell no light starts in, the two agreeing where both are read,
    and the word one listed() word. A numbered cell's own sure read is no
    letter (with its number a D reads as a sure B: DUCKINGSTOOL's D gave
    BUCKINGSTOOL), but an accepted crossing settles it (?MADEUS, ?LEANOR,
    TOI?E). Each light taken counts for its crossings, until none is
    taken."""
    numbered = {cells[0] for cells in lts.values()}
    have, out = dict(accepted), {}
    settled = True
    while settled:
        settled = False
        crossing = {rc: ch for key, w in have.items() for rc, ch in zip(lts[key], w)}
        for key, cells in lts.items():
            if key in have:
                continue
            word = ""
            for rc in cells:
                sure = every.get(rc) if rc not in numbered else None
                ch = crossing.get(rc, sure)
                if ch is None or (sure and sure != ch):
                    break
                word += ch
            else:
                if listed(word):
                    have[key] = out[key] = word
                    settled = True
                    break
    return out


def settled_reads(lts, accepted, everys, pick):
    """{key: word} for lights not `accepted` that a lattice read surely in
    every cell (`everys`, one {cell: letter} per lattice, surest first),
    where pick(word, cells, held) (held: the letters accepted lights lay)
    gives a word. The word must agree with every accepted light it
    crosses, and half or more of the lights crossing it must be accepted:
    a crop of another day's grid, or one cut a row off, reads few lights,
    and its sure letters a change from some word (TSQUARE, ACTIN). Each
    light taken counts for its crossings, until none is taken."""
    crossing = {key: [k for k, cs in lts.items() if k != key and set(cs) & set(cells)]
                for key, cells in lts.items()}
    have, out = dict(accepted), {}
    settled = True
    while settled:
        settled = False
        held = {rc: ch for key, w in have.items() for rc, ch in zip(lts[key], w)}
        for key, cells in lts.items():
            if key in have or 2 * sum(k in have for k in crossing[key]) < len(crossing[key]):
                continue
            for every in everys:
                if not all(rc in every for rc in cells):
                    continue
                word = pick("".join(every[rc] for rc in cells), cells, held)
                if word and all(held.get(rc, ch) == ch for rc, ch in zip(cells, word)):
                    have[key] = out[key] = word
                    settled = True
                    break
            if settled:
                break
    return out


def one_change(word):
    """[(i, word)]: the listed() words one letter's change in `word` makes."""
    return [(i, word[:i] + new + word[i + 1:]) for i, ch in enumerate(word) for new in AZ
            if new != ch and listed(word[:i] + new + word[i + 1:])]


def numbered_swaps(lts, accepted, everys):
    """settled_reads where a sure read is no listed() word and the one
    listed word any single letter's change makes changes a numbered cell:
    its clue number makes the sure read a misread (OVEREAT read as
    BVEREAT, IMPLORE as YMPLORE, STADDLESTONE as STABDLESTONE)."""
    numbered = {cells[0] for cells in lts.values()}

    def pick(word, cells, held):
        near = one_change(word)
        if len(near) == 1 and not listed(word) and cells[near[0][0]] in numbered:
            return near[0][1]
    return settled_reads(lts, accepted, everys, pick)


def listed_reads(lts, accepted, everys):
    """settled_reads where a sure read is a listed() word and no other
    letter in a numbered cell no accepted light crosses makes one: with
    its number a D reads as a sure B, so read_lattice's glyph match vetoes
    a numbered cell's sure letter (BINNER for DINNER, BOUR for DOUR, TRON
    for IRON), but a letter no rival word could take there stands (MOWGLI,
    REALLY, MUDINYOUREYE)."""
    numbered = {cells[0] for cells in lts.values()}

    def pick(word, cells, held):
        if listed(word) and not any(cells[i] in numbered and cells[i] not in held
                                    for i, _ in one_change(word)):
            return word
    return settled_reads(lts, accepted, everys, pick)


def plain_swaps(lts, accepted, everys):
    """settled_reads where a sure read is no listed() word and one letter's
    change, in any cell, makes exactly one listed word: a heavy print's
    sure misread (BEEIZEBUB, EVERYRODY, AOVENTURE)."""
    def pick(word, cells, held):
        near = one_change(word)
        if len(near) == 1 and not listed(word):
            return near[0][1]
    return settled_reads(lts, accepted, everys, pick)


def whole_listed(lts, accepted, printeds):
    """{key: word} for lights not `accepted` that a recogniser read whole,
    on any lattice (`printeds`: read_lattice's whole reads), as exactly one
    listed() word agreeing with every accepted light it crosses, where every
    letter change making another listed word lands in a cell an accepted
    crossing holds, and half or more of its crossings are accepted. A heavy
    print's cells are rarely each read surely, yet its lights are read
    whole (PATRONISE, PITCHER), and the crossings settle the letters a
    misread could change (HESTER for TESTER). Each light taken counts for
    its crossings, until none is taken."""
    crossing = {key: [k for k, cs in lts.items() if k != key and set(cs) & set(cells)]
                for key, cells in lts.items()}
    have, out = dict(accepted), {}
    settled = True
    while settled:
        settled = False
        held = {rc: ch for key, w in have.items() for rc, ch in zip(lts[key], w)}
        for key, cells in lts.items():
            if key in have or 2 * sum(k in have for k in crossing[key]) < len(crossing[key]):
                continue
            words = {w for p in printeds for w in p.get(key, ()) if listed(w)
                     and all(held.get(rc, ch) == ch for rc, ch in zip(cells, w))}
            if len(words) != 1:
                continue
            word = words.pop()
            if all(cells[i] in held for i, _ in one_change(word)):
                have[key] = out[key] = word
                settled = True
                break
    return out


def mended_reads(lts, accepted, printeds):
    """{key: word} for `accepted` lights whole_listed() reads otherwise with
    the light left out: its crossings, accepted, settle every letter a change
    could make another word of, and a recogniser read the light whole as
    that word. A light accepted by a run-together or a crossing's letters
    (BRAYADO, CHEAPTACK, FETAL beside PINUP) is a misread there."""
    out = {}
    for key, word in accepted.items():
        rest = {k: w for k, w in accepted.items() if k != key}
        mine = whole_listed(lts, rest, printeds).get(key)
        if mine and mine != word:
            out[key] = mine
    return out


def cells_square(ys, xs):
    """Whether rules at ys and xs can be a grid's, whose cells are square: no step, rows and columns together, at or under
    half the median (framings()' test of its ruled patch)."""
    steps = np.concatenate([np.diff(ys), np.diff(xs)])
    return bool(steps.min() > 0.5 * np.median(steps))


def read_lattice(gray, ys, xs, grid, blocks=None):
    """(accepted, stats, sure letters, {key: whole reads}) for a grid image
    whose rules lie at ys and xs: each light accepted when every cell is read (the
    recogniser's sure letter, or for a cell with a clue number or no sure
    read, matched_letters, whole_reads, and in a grid printing its numbers
    numbered_letters) and the word is known(). `blocks`: its block_agreement rounded to 3
    places when the caller has it (read_framed's lean fits), else worked out.

    A lattice whose cells are not near square (cells_square) is no grid's and nothing of it is read. framings() fits one
    in the largest patch of ink, which in a picture cut off above may be the frame's foot alone: 13 rows 1.9 px high beside
    columns 80 px wide (the Sunday Times's solution to 628, 12-22), a light's word image then up to 22,656 px wide at the
    recogniser's height, its attention's memory growing with the square of that: 4-12 GB a unit, killed by the kernel."""
    lts = lights(grid)
    if not cells_square(ys, xs):
        stats = {"lights": len(lts), "fullReads": 0, "accepted": 0, "cellsRead": 0, "cellsMatched": 0,
                 "cells": len({rc for c in lts.values() for rc in c}), "cellsSure": 0,
                 "blocks": blocks if blocks is not None else round(block_agreement(gray, grid, (ys, xs)), 3)}
        return {}, stats, {}, {}
    numbers = {cells[0]: n for (n, _), cells in lts.items()}
    marked = numbers_printed(gray, ys, xs, numbers, {rc for c in lts.values() for rc in c})

    def unmarked(r, c):
        a = between(gray, ys, xs, r, c).copy()
        if (r, c) in numbers:
            h, w = a.shape
            a[:round(NUMBER_HIGH * h), :round(NUMBER_WIDE[min(len(str(numbers[(r, c)])), 2)] * w)] = 255
        return a
    rendered = {}
    sure, full = read_lights(lts, lambda r, c: between(gray, ys, xs, r, c), rendered)
    read = {rc: ch for rc, ch in sure_letters(sure).items() if rc not in numbers}
    # A cell's letter must be one some full-length read gave it, plain or
    # with its number's corner blanked, and no letter read surely there may
    # be another: either way in a plain cell, blanked in a numbered one
    # (with its number a T reads as a sure Y, a D as a sure B). Where the
    # grid prints no numbers (numbers_printed) the blanked read only adds
    # letters: blanking a bare corner makes a D a sure J, an A a sure K.
    blanked, blanked_full = read_lights(lts, unmarked, rendered)
    rendered = None
    glyphs = {rc: glyph(gray, ys, xs, *rc) for cells in lts.values() for rc in cells}
    # Letter models come from the plain cells alone: a numbered cell's
    # glyph, laid first, shifts every model of its letter.
    models = letter_models(glyphs, read)
    if not marked:
        read.update(unnumbered_reads(sure_letters(sure), sure_letters(blanked), glyphs, read, numbers))
    allowed = {}
    for words in (full, blanked_full):
        for key, ws in words.items():
            for w in ws:
                for rc, ch in zip(lts[key], w):
                    allowed.setdefault(rc, set()).add(ch)
    for reads in (read, sure_letters(blanked) if marked else {}):
        for rc, ch in reads.items():
            allowed[rc] = allowed.get(rc, set()) & {ch}
    printed = {k: full.get(k, set()) | blanked_full.get(k, set()) for k in lts}
    matched = matched_letters(read, glyphs, numbers, lts, allowed, printed, models)
    letters = {**read, **matched}
    if marked:
        letters.update(numbered_letters(lts, letters, numbers, allowed, printed))
    letters.update(whole_reads(lts, letters, allowed, printed, numbers if marked else {}, glyphs, models))
    if marked:
        letters.update(numbered_letters(lts, letters, numbers, allowed, printed))
    # A light read_answers' plain reading accepts (every cell sure, the whole
    # word read) stands too where each numbered cell's sure letter is its
    # glyph's best match and no letter above says otherwise.
    every = sure_letters(sure)
    accepted = {}
    for key, cells in lts.items():
        if all(rc in letters for rc in cells):
            word = "".join(letters[rc] for rc in cells)
            if answer(word, printed[key]):
                accepted[key] = word
        if key not in accepted and all(rc in every for rc in cells):
            word = "".join(every[rc] for rc in cells)
            if word in full.get(key, ()) and sure_word(word) and all(
                    letters.get(rc, ch) == ch for rc, ch in zip(cells, word)) and all(
                    best_match(glyphs[rc], models, numbers[rc], ch) for rc, ch in zip(cells, word) if rc in numbers):
                accepted[key] = word
    accepted.update(swapped_reads(lts, every, full, accepted, letters))
    stats = {"lights": len(lts), "fullReads": len(full), "accepted": len(accepted),
             "cellsRead": len(read), "cellsMatched": len(matched), "cells": len(glyphs),
             "cellsSure": len(every),
             "blocks": blocks if blocks is not None else round(block_agreement(gray, grid, (ys, xs)), 3)}
    return accepted, stats, every, printed


#: The letters a heavy print's sure read gives for one another: the
#: recogniser reads FIRSTREFUSAL's F as a sure P, KIDNAPPER's K as an R,
#: and on 1990s Times prints ESCRITOIRE's R as an A.
CONFUSABLE = {"F": "PE", "P": "F", "E": "F", "K": "R", "R": "K", "D": "B", "B": "D",
              "I": "T", "T": "I", "C": "G", "G": "C", "A": "R"}


def swapped_reads(lts, every, full, accepted, letters):
    """{key: word} for lights read surely in every cell (`every`) and whole
    as no sure_word(), where the one listed() word any single letter's
    change makes is a CONFUSABLE swap: PIRSTREFUSAL is FIRSTREFUSAL,
    AGREETNG is AGREEING. A second word one letter away (BADDOCK: PADDOCK,
    HADDOCK, DADDOCK) leaves the light unread: the true letter need not be
    a confusable one. Each other cell must agree with `letters`, every
    light `accepted` through the changed cell must hold the new letter
    there, and one not accepted, read surely in full, must be no word with
    the old. Each light taken counts for its crossings, until none is
    taken."""
    through = {}
    for key, cells in lts.items():
        for i, rc in enumerate(cells):
            through.setdefault(rc, []).append((key, i))
    have, out = dict(accepted), {}

    def crossed(key):
        """Whether a crossing light read surely in full is a word as read."""
        return all(rc in every for rc in lts[key]) and sure_word("".join(every[rc] for rc in lts[key]))

    settled = True
    while settled:
        settled = False
        for key, cells in lts.items():
            if key in have or not all(rc in every for rc in cells):
                continue
            word = "".join(every[rc] for rc in cells)
            if word not in full.get(key, ()) or sure_word(word) or any(
                    letters.get(rc, ch) != ch for rc, ch in zip(cells, word)):
                continue
            near = [(i, new) for i, ch in enumerate(word) for new in AZ
                    if new != ch and listed(word[:i] + new + word[i + 1:])]
            if len(near) != 1:
                continue
            i, new = near[0]
            if new in CONFUSABLE.get(word[i], "") and all(
                    have[k][j] == new if k in have else not crossed(k) for k, j in through[cells[i]] if k != key):
                have[key] = out[key] = word[:i] + new + word[i + 1:]
                settled = True
    return out


# ------------------------------------------------------------ the cell classifier

#: A second reader of a printed Times solution grid's cells, independent of
#: RapidOCR's word recogniser: a small network trained on ~125k cells of
#: Times solution grids (1940s-90s, Gale and archive.org scans), each cell's
#: glyph() labelled by the answers read_framed accepted around it. The
#: recogniser reads a heavy print's glyphs as their neighbours (STONECROP as
#: STONECBAD, BREATHINGSPACE as BDEATHINGSPXCE), and each cell once, so no
#: crossing catches it; the classifier, trained on these prints, reads them.
CELL_MODEL = TOOLS / "data" / "solution_cells.npz"
#: The model's sha256, so a retrained model is another solution_key().
CELL_MODEL_SHA = "41c734a2d238f615f3853405c8dc4aa3ee58a620488f91f11aef16c496efbe8f"
_CELLS = []


def cell_model():
    """The classifier's weights {name: float32 array}, checked against CELL_MODEL_SHA."""
    if not _CELLS:
        data = CELL_MODEL.read_bytes()
        if hashlib.sha256(data).hexdigest() != CELL_MODEL_SHA:
            raise ValueError(f"{CELL_MODEL.name} is not the model CELL_MODEL_SHA names")
        import io
        with np.load(io.BytesIO(data)) as z:
            _CELLS.append({k: z[k].astype(np.float32) for k in z.files})
    return _CELLS[0]


def classified(glyphs):
    """{cell: 26 letter probabilities} for {cell: glyph()}: the mean of the
    network's softmax over the nine GLYPH crops within a pixel of the middle."""
    if not glyphs:
        return {}
    m = cell_model()
    keys = list(glyphs)
    # Cut to a byte first, as the training glyphs were stored.
    g = (np.stack([glyphs[k] for k in keys]) * 255).astype(np.uint8).astype(np.float32) / 255
    out = 0
    for dy in (GLYPH_SHIFT - 1, GLYPH_SHIFT, GLYPH_SHIFT + 1):
        for dx in (GLYPH_SHIFT - 1, GLYPH_SHIFT, GLYPH_SHIFT + 1):
            x = g[:, dy:dy + GLYPH, dx:dx + GLYPH].reshape(len(keys), -1) - 0.25
            h = np.maximum(0, x @ m["w1"] + m["b1"])
            h = np.maximum(0, h @ m["w2"] + m["b2"])
            z = h @ m["w3"] + m["b3"]
            z = np.exp(z - z.max(1, keepdims=True))
            out = out + z / z.sum(1, keepdims=True)
    return dict(zip(keys, out / 9))


_BY_LENGTH = {}


def listed_of(n):
    """(words, letter-index array) of the listed() words of `n` letters."""
    if not _BY_LENGTH:
        listed("A")
        words = {w.upper() for w in wordnet()} | _LISTED | set(corpus_words())
        by = {}
        for w in words:
            if w.isascii() and w.isalpha():
                by.setdefault(len(w), []).append(w)
        for k, ws in by.items():
            ws.sort()
            # A-Z as 0-25 off the words' bytes (a letter a str.index each took 11 s of CPU).
            letters = np.frombuffer("".join(ws).upper().encode("ascii"), np.uint8).reshape(len(ws), k)
            _BY_LENGTH[k] = (ws, (letters.astype(np.int16) - ord("A")).astype(np.int8))
    return _BY_LENGTH.get(n, ([], np.zeros((0, n), np.int8)))


#: A light is decoded as the listed() word its cells' probabilities make
#: likeliest only by CLASS_MARGIN (log odds) over every other listed word
#: the accepted crossings leave, each of its letters at least CLASS_FLOOR
#: likely in its cell. The margin was 1000 to 1, which took none of the lights the recogniser
#: left on 13 Times prints of 1974-81 whose answers Trove prints (EPSOM, OTTER, TATTOOED,
#: FROTHING, STARCH...): at 50 to 1 the 9 it takes are all right, and with each accepted light
#: removed in turn the classifier decodes 13 of the 14 it takes between 50 and 1000 to 1 as
#: accepted (the other, CLOTHING, is a light Trove's answer and the print dispute); at under 7 to 1 it
#: is wrong 5 times in 15.
CLASS_MARGIN, CLASS_FLOOR = np.log(50), 0.01


def decoded(cells, probs, held):
    """(word, margin) of the light on `cells` as decoded(): the likeliest
    listed() word agreeing with `held` ({cell: letter}), and its log-odds
    margin over the next; (None, 0) when no word agrees."""
    ws, arr = listed_of(len(cells))
    ok = np.ones(len(ws), bool)
    score = np.zeros(len(ws))
    for i, rc in enumerate(cells):
        if rc in held:
            ok &= arr[:, i] == AZ.index(held[rc])
        else:
            score += np.log(np.maximum(probs[rc][arr[:, i]], 1e-12))
    idx = np.nonzero(ok)[0]
    if not len(idx):
        return None, 0.0
    sc = score[idx]
    order = np.argsort(-sc)
    second = sc[order[1]] if len(order) > 1 else -np.inf
    return ws[idx[order[0]]], float(sc[order[0]] - second)


def classified_reads(lts, accepted, probs):
    """{key: word} for lights not `accepted` the classifier's `probs`
    ({cell: 26 probabilities}) decode by CLASS_MARGIN, each letter at least
    CLASS_FLOOR likely: the light with the widest margin is taken first and
    its letters hold for its crossings, until none decodes."""
    have, out, memo = dict(accepted), {}, {}
    while True:
        held = {rc: ch for k, w in have.items() for rc, ch in zip(lts[k], w)}
        best = None
        for key, cells in lts.items():
            if key in have or any(rc not in probs for rc in cells) or all(rc in held for rc in cells):
                continue
            pattern = tuple(held.get(rc) for rc in cells)
            if memo.get(key, (None,))[0] != pattern:
                memo[key] = (pattern, decoded(cells, probs, held))
            word, margin = memo[key][1]
            if word is None or margin < CLASS_MARGIN:
                continue
            # Every letter, a held crossing's too: an accepted light the
            # recogniser misread (TIRINGS for TIDINGS) pins no new light
            # (PREFERRER for PREFERRED) through a cell the classifier reads
            # otherwise.
            if any(probs[rc][AZ.index(ch)] < CLASS_FLOOR for rc, ch in zip(cells, word)):
                continue
            # A surname cmudict alone lists (TROEGER for TRIGGER) is no word to win a margin.
            if name_only(word) and not cells_sure(word, cells, probs, held):
                continue
            if best is None or margin > best[0]:
                best = (margin, key, word)
        if best is None:
            return out
        have[best[1]] = out[best[1]] = best[2]


#: fitted_reads takes a light the crossings and the classifier leave one fit:
#: each cell no accepted crossing holds is read by the classifier as one letter
#: at least FIT_TOP likely, the pieces of the light's enumeration are listed
#: words, and no other listed word of a piece's length agrees with the held
#: letters while each of its other letters is at least FIT_RIVAL likely in its
#: cell. (classified_reads wants a 1000-to-1 margin over every rival and no
#: phrase: a light of "4,4,3,3" is no listed word, and a rival one letter
#: off at 5% is a margin of 20 to 1 however sure the rest.)
FIT_TOP, FIT_RIVAL = 0.6, 0.05


def pieces_of(enum, n):
    """The lengths of the words of enumeration `enum` ("4,4,3,3", "5-4", "3,2-4")
    when they are two or more and add up to `n`, else [n]."""
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    return parts if len(parts) > 1 and sum(parts) == n else [n]


def light_enums(entries):
    """{(number, direction): enumeration} of the puzzle's `entries` that are one light's clue. A clue that spans lights
    ("group" in its entry: 22-down, 23-down, 24-down under "5,5,3,2") counts the words of all of them, so no one light
    of it has a count of its own: it gets none (enum_clashes would hold its whole phrase against one light's cells)."""
    return {(e["number"], e["direction"]): (None if len(e.get("group") or ()) > 1 else (e.get("clue") or {}).get("enumeration"))
            for e in entries}


def enum_clashes(lts, enums):
    """The lights of `lts` whose enumeration (`enums` {key: text}) has figures that do not add up to the light's cells
    ("3,3,5,3" on 11 cells: the grid's block pattern is not the print's, or the count is misread). A word of the
    wrong length for its own clue is no answer to it, whatever the grid's cells read: read_framed takes none."""
    out = set()
    for key, cells in lts.items():
        parts = [int(x) for x in re.findall(r"\d+", (enums or {}).get(key) or "")]
        if parts and sum(parts) != len(cells):
            out.add(key)
    return out


def piece_listed(word, multi):
    """Whether `word`, a piece of a light, is a word: listed(), and for a short piece of a
    phrase (the junk of cmudict: AW, EL) one of SHORT_WORDS or WordNet's three-letter lemmas."""
    if not multi or len(word) > 3:
        return listed(word)
    w = word.lower()
    return w in SHORT_WORDS or (len(w) == 3 and w in wordnet())


def enum_split_word(word, enum):
    """Whether `word` is the run-together of the words of enumeration `enum` ("3,5"): two or more pieces, each a
    word by piece_listed (a lemma or inflection, or for a short piece one of SHORT_WORDS or WordNet's
    three-letter lemmas) and no name cmudict alone lists. known() refuses a run-together piece of three letters
    or fewer (ODD + ONE, ODD + DATES), the light's own count says where it breaks; a word with one piece is
    known() or nothing (NUPTIAIS). Only a check of a word every cell of which was read: no letter comes from it."""
    sizes = pieces_of(enum, len(word))
    if len(sizes) < 2:
        return False
    at = 0
    for size in sizes:
        piece = word[at:at + size]
        at += size
        if not piece_listed(piece, True) or name_only(piece):
            return False
    return True


#: A light none of the rules above accepts is taken by corroborated_reads where the recogniser read the light
#: whole as exactly its word, a word by answer() or its enumeration (enum_split_word), and each cell the recogniser did
#: not read surely (or that holds a clue number, which can read as a letter) is also the cell classifier's top
#: letter: two readers name each letter, the dictionary only checks the word. The classifier need not be
#: trusted() (a print it was not trained on reads right in about 58% of the cells of 4,000 sure ones: FT, 29
#: grids), it is a vote on one cell, not a decoder. No other word the recogniser read whole may fit the letters
#: held and read surely (the classifier would then pick between two readings: 18% wrong, against 0.7% when none).


def corroborated_light(cells, held, sure, probs, wholes, enum, numbered):
    """The word corroborated_reads takes on `cells`, or None. `held`: letters of accepted crossings, `sure`:
    the recogniser's sure letters, `probs` the classifier's, `wholes` the words it read the light as whole,
    `numbered` the cells with a clue number."""
    if not wholes:
        return None
    word, fixed = [], []
    for rc in cells:
        top = AZ[int(np.argmax(probs[rc]))] if rc in probs else None
        if rc in held:
            ch = held[rc]
            if rc in sure and sure[rc] != ch and rc not in numbered:
                return None
            fixed.append(True)
        elif rc in sure and (rc not in numbered or rc not in probs or probs[rc][AZ.index(sure[rc])] >= CLASS_FLOOR):
            ch = sure[rc]
            fixed.append(True)
        elif top is None or (rc in sure and sure[rc] != top):
            return None
        else:
            ch = top
            fixed.append(False)
        word.append(ch)
    word = "".join(word)
    if word not in wholes:
        return None

    def worded(w):
        # A word read whole by the recogniser and checked by the dictionary: known(), the enumeration's own words
        # or a listed() word that is no surname only cmudict holds.
        return answer(w, wholes) or enum_split_word(w, enum) or (listed(w) and not name_only(w))
    if not worded(word):
        return None
    for w in wholes:
        if w != word and len(w) == len(word) and all(not f or a == b for f, a, b in zip(fixed, w, word)) and worded(w):
            return None
    return word


def corroborated_reads(lts, accepted, sure, printeds, probs, enums=None, refused=()):
    """{key: word} for lights not `accepted` (nor in `refused`: dropped by a check) that corroborated_light takes,
    one at a time: its letters hold for its crossings. `probs` is the classifier's {cell: 26 probabilities}
    (a cell not in it has no second vote), `enums` {key: enumeration}."""
    have, out = dict(accepted), {}
    numbered = {cells[0] for cells in lts.values()}
    enums = enums or {}
    while True:
        held = {rc: ch for k, w in have.items() for rc, ch in zip(lts[k], w)}
        for key, cells in lts.items():
            if key in have or key in refused:
                continue
            wholes = set().union(*(p.get(key, ()) for p in printeds))
            word = corroborated_light(cells, held, sure, probs, wholes, enums.get(key), numbered)
            if word:
                have[key] = out[key] = word
                break
        else:
            fix = swapped_read(lts, have, sure, printeds, probs, enums, refused, numbered)
            if not fix:
                return out
            have.update(fix)
            out.update(fix)


def swapped_read(lts, have, sure, printeds, probs, enums, refused, numbered):
    """{crossing: word, light: word} when a light none of corroborated_light's rules takes is read once its one clashing
    crossing is read again, else None. The crossing's accepted word is taken off the grid and read by the same rule
    (corroborated_light on the letters of every other crossing): a word that rule returns other than the accepted
    one stands in its place and the light is then read by the same rule on it. So both words are whole reads of the
    recogniser, listed or enumerated words, fit every other crossing's letters and every sure cell, and each is the
    only such word of its light (never replaced: an accepted word that rule itself returns, or that no whole read
    of the crossing's rivals). Exactly one crossing may do it, else nothing changes (the light stays blank).
    12-15, 48 short FT grids: the accepted FLANLESS (FLAWLESS), RAYE (RAVE), COMPARE (COMPERE) held a light blank."""
    at = {}
    for key, cells in lts.items():
        for rc in cells:
            at.setdefault(rc, []).append(key)

    def letters(skip, extra=None):
        got = {}
        for k, w in have.items():
            if k != skip:
                got.update(zip(lts[k], w))
        if extra:
            got.update(zip(lts[extra[0]], extra[1]))
        return got

    def wholes_of(key):
        return set().union(*(p.get(key, ()) for p in printeds))
    for key, cells in lts.items():
        if key in have or key in refused or not wholes_of(key):
            continue
        found = []
        for other in sorted({k for rc in cells for k in at[rc] if k != key and k in have}):
            alt = corroborated_light(lts[other], letters(other), sure, probs, wholes_of(other), (enums or {}).get(other),
                                     numbered)
            if not alt or alt == have[other]:
                continue
            word = corroborated_light(cells, letters(other, (other, alt)), sure, probs, wholes_of(key),
                                      (enums or {}).get(key), numbered)
            if word:
                found.append({other: alt, key: word})
        if len(found) == 1:
            return found[0]
    return None


def fit_rivals(word, cells, probs, held):
    """The listed() words of `word`'s length other than it that agree with `held` and are at
    least FIT_RIVAL likely in each cell held does not hold."""
    ws, arr = listed_of(len(word))
    ok = np.ones(len(ws), bool)
    for i, rc in enumerate(cells):
        if rc in held:
            ok &= arr[:, i] == AZ.index(held[rc])
        else:
            ok &= probs[rc][arr[:, i]] >= FIT_RIVAL
    return [ws[i] for i in np.nonzero(ok)[0] if ws[i] != word]


def fitted(cells, probs, held, enum):
    """(word, least top probability) of the light on `cells` as fitted_reads takes it, or None."""
    if any(rc not in probs for rc in cells):
        return None
    if any(rc in held and probs[rc][AZ.index(held[rc])] < CLASS_FLOOR for rc in cells):
        return None
    unheld = [rc for rc in cells if rc not in held]
    top = {rc: int(np.argmax(probs[rc])) for rc in unheld}
    if any(probs[rc][top[rc]] < FIT_TOP for rc in unheld):
        return None
    if not unheld and any(probs[rc][AZ.index(held[rc])] < FIT_RIVAL for rc in cells):
        return None
    word = "".join(held[rc] if rc in held else AZ[top[rc]] for rc in cells)
    sizes = pieces_of(enum, len(cells))
    multi = len(sizes) > 1
    at = 0
    for size in sizes:
        piece, span = word[at:at + size], cells[at:at + size]
        at += size
        if not piece_listed(piece, multi):
            return None
        if name_only(piece) and not cells_sure(piece, span, probs, held):
            return None
        if any(rc not in held for rc in span) and fit_rivals(piece, span, probs, held):
            return None
    return word, min([float(probs[rc][top[rc]]) for rc in unheld], default=1.0)


def fitted_reads(lts, accepted, probs, enums=None):
    """{key: word} for lights not `accepted` that fitted() takes, the surest first; its letters
    hold for its crossings, until none is taken. `enums` is {key: enumeration text}."""
    have, out = dict(accepted), {}
    enums = enums or {}
    while True:
        held = {rc: ch for k, w in have.items() for rc, ch in zip(lts[k], w)}
        best = None
        for key, cells in lts.items():
            if key in have:
                continue
            got = fitted(cells, probs, held, enums.get(key))
            if got and (best is None or got[1] > best[0]):
                best = (got[1], key, got[0])
        if best is None:
            return out
        have[best[1]] = out[best[1]] = best[2]


#: unlisted_reads takes a light no listed() word fills (a name, a phrase run together: ARCOT,
#: INVERESK, ST SWITHINS DAY) only where every letter is read twice over: each cell the classifier
#: reads as the light's letter at least UNLISTED_TOP likely, every cell another light crosses held
#: by an accepted crossing (so only unchecked cells stand on the classifier alone, and there no other
#: letter is even CLASS_FLOOR likely: RUSIIC for RUSTIC, T at 0.014, on a 2007 print), its length the
#: enumeration's, and no listed word (of the light, or of a piece of its enumeration) one unchecked
#: letter away from it: BALINITY, which a 1973 print's recogniser and VLM both read for SALINITY.
UNLISTED_TOP = 0.9


def one_away(word, cells, held):
    """Whether a listed() word of `word`'s length agrees with `held` ({cell: letter}) and differs
    from `word` in exactly one cell `held` does not hold."""
    ws, arr = listed_of(len(word))
    if not len(ws):
        return False
    mine = np.array([AZ.index(ch) for ch in word], np.int8)
    ok = np.ones(len(ws), bool)
    diff = np.zeros(len(ws), np.int16)
    for i, rc in enumerate(cells):
        if rc in held:
            ok &= arr[:, i] == mine[i]
        else:
            diff += arr[:, i] != mine[i]
    return bool((ok & (diff == 1)).any())


def unlisted(cells, probs, held, enum, crossed):
    """The word unlisted_reads takes on `cells`, or None. `crossed` is the cells another light
    crosses, `held` the accepted lights' letters."""
    if any(rc not in probs for rc in cells) or any(rc in crossed and rc not in held for rc in cells):
        return None
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    if not parts or sum(parts) != len(cells):
        return None
    top = [int(np.argmax(probs[rc])) for rc in cells]
    if any(probs[rc][t] < UNLISTED_TOP for rc, t in zip(cells, top)):
        return None
    # An unchecked cell stands on the classifier alone: no other letter even CLASS_FLOOR likely there.
    if any(rc not in held and np.sort(probs[rc])[-2] >= CLASS_FLOOR for rc in cells):
        return None
    word = "".join(AZ[t] for t in top)
    if any(held.get(rc, ch) != ch for rc, ch in zip(cells, word)):
        return None
    if all(rc in held for rc in cells) or one_away(word, cells, held):
        return None
    at = 0
    for size in (parts if len(parts) > 1 else ()):
        span = cells[at:at + size]
        if one_away(word[at:at + size], span, held):
            return None
        at += size
    return word


def unlisted_reads(lts, accepted, probs, enums):
    """{key: word} for lights not `accepted` that unlisted() takes, each against the accepted
    lights alone (a light it takes holds no cell for another). `enums` is {key: enumeration}."""
    held = {rc: ch for k, w in accepted.items() for rc, ch in zip(lts[k], w)}
    count = {}
    for cells in lts.values():
        for rc in cells:
            count[rc] = count.get(rc, 0) + 1
    out = {}
    for key, cells in lts.items():
        if key in accepted:
            continue
        word = unlisted(cells, probs, held, (enums or {}).get(key), {rc for rc in cells if count[rc] > 1})
        if word:
            out[key] = word
    return out


#: The log odds by which the classifier must read an accepted light's cells
#: as another listed() word, or (for a word not listed: a run-together)
#: as its own likeliest letters, and by which a crossing light not accepted
#: must decode (decoded(), the other accepted lights held) to a letter
#: contradicting it, for the light to be dropped (vetoed). Either alone drops
#: correct lights (a light's own cells: UNION, SINAI, RECOUNTS on a 1974
#: print, up to e^38; a crossing alone: up to a sole fit), both together
#: none of 993 on 44 model-solved prints (5 of the recogniser's 25 misreads
#: dropped), each puzzle scored by a model that never saw it.
VETO_MARGIN = np.log(100)


def likelihood(cells, probs, word):
    """The log likelihood of `word` in `cells` by the classifier's `probs`."""
    return float(sum(np.log(max(probs[rc][AZ.index(ch)], 1e-12)) for rc, ch in zip(cells, word)))


def vetoed(lts, accepted, probs):
    """The keys of `accepted` lights the classifier reads otherwise, each on
    its own cells, by VETO_MARGIN: as another listed() word (a 1970s Gale
    print's recogniser accepted BISHER for FISHER, BLIP for CLIP, HOWLER for
    BOWLER), or, for a word not listed (a run-together: A + TILTS for STILTS,
    BASSING + BUT for PASSINGOUT), as its likeliest letter in each cell; and
    some crossing light not accepted decodes, the other accepted lights held,
    by VETO_MARGIN to a letter in a shared cell other than the light's."""
    out = set()
    where = {}
    for key, cells in lts.items():
        for i, rc in enumerate(cells):
            where.setdefault(rc, []).append((key, i))
    for key, word in accepted.items():
        cells = lts[key]
        if any(rc not in probs for rc in cells):
            continue
        own = likelihood(cells, probs, word)
        if listed(word):
            rival, _ = decoded(cells, probs, {})
            if not rival or rival == word or likelihood(cells, probs, rival) - own < VETO_MARGIN:
                continue
        elif sum(float(np.log(max(probs[rc].max(), 1e-12))) for rc in cells) - own < VETO_MARGIN:
            continue
        held = {rc: ch for k, w in accepted.items() if k != key for rc, ch in zip(lts[k], w)}
        for i, rc in enumerate(cells):
            crossed = [(k, j) for k, j in where[rc] if k != key and k not in accepted
                       and all(c in probs for c in lts[k])]
            if any(w2 and w2[j] != word[i] and mg >= VETO_MARGIN
                   for (k, j) in crossed for w2, mg in [decoded(lts[k], probs, held)]):
                out.add(key)
                break
    return out


def outread(word, cells, sures, top, wholes):
    """Whether `word`, however a rule came by it, is left blank because the readers' own letters do not bear it. `sures`
    {cell: letters any lattice read surely there}, `top` {cell: the cell classifier's likeliest letter}, `wholes` the
    words the light was read whole as.
    - No cell of it holds a letter either reader names there: a dictionary picked it out of weak reads (FETE, read whole
      once beside FEEE, FTSE, FZTE and no cell read surely; print ELSE).
    - Cells read surely, never as the word's letter, where the classifier does not name it either, and the dictionary
      does not settle them: another listed() word holds every other letter of it (SEEN over a sure M: KEEN, TEEN;
      print MENU). PAVEMENT over a sure Y stands, no other word holding its other seven. In a light with no cell
      surely read at all, a letter the classifier does not name is doubted the same way.
    - A cell read surely as another letter, and the recogniser read the light whole as another listed() word that
      agrees with every sure letter but not as this one: the classifier alone does not outvote it (LULL decoded over
      sure P, U, M, with PUMP read whole).
    Measured on grids with answers known apart from the reader: the commit that added this."""
    held = [sures.get(rc) or () for rc in cells]
    if not any(ch in s or top.get(rc) == ch for rc, ch, s in zip(cells, word, held)):
        return True
    # A light with no cell surely read at all: every letter the classifier does not name is as doubtful.
    against = {i for i, (ch, s) in enumerate(zip(word, held)) if (s and ch not in s)
               or (not any(held) and top.get(cells[i]) != ch)}
    if not against:
        return False
    unnamed = {i for i in against if top.get(cells[i]) != word[i]}
    if unnamed:
        ws, arr = listed_of(len(word))
        fit = np.ones(len(ws), bool)
        for i, ch in enumerate(word):
            if i not in unnamed:
                fit &= arr[:, i] == AZ.index(ch)
        if any(ws[i] != word for i in np.nonzero(fit)[0]):
            return True
    # The word itself read whole, and named by the classifier wherever a sure read is against it: two readers give it
    # (DAZZLE over a sure B, with BAZZLE read whole too). LULL was read whole by none: the classifier's decode alone.
    if not unnamed and word in wholes:
        return False
    return any(w != word and len(w) == len(word) and listed(w) and all(not s or ch in s for ch, s in zip(w, held))
               for w in wholes)


def outread_lights(lts, accepted, everys, printeds, probs, glyphs_of):
    """({key: word} of `accepted` that outread() leaves blank, `probs` with every cell it asked). `everys` and `printeds`
    are each lattice's sure letters and whole reads; the classifier is asked (`glyphs_of`(cells) -> {cell: 26
    probabilities}) only for a light some cell of which is read surely as another letter, or none as its own."""
    sures = {}
    for every in everys:
        for rc, ch in every.items():
            sures.setdefault(rc, set()).add(ch)
    probs = dict(probs or {})
    doubted = [key for key, word in accepted.items()
               if any(rc in sures and ch not in sures[rc] for rc, ch in zip(lts[key], word))
               or not any(ch in sures.get(rc, ()) for rc, ch in zip(lts[key], word))]
    need = {rc for key in doubted for rc in lts[key] if rc not in probs}
    if need:
        probs.update(glyphs_of(sorted(need)))
    top = {rc: AZ[int(np.argmax(p))] for rc, p in probs.items()}
    return {key: accepted[key] for key in doubted
            if outread(accepted[key], lts[key], sures, top,
                       {w for p in printeds for w in p.get(key, ())})}, probs


def fill_blanks(lts, answers, more):
    """{key: word} of a second reading's `more` that fills a light `answers` (the first reading, which stands) leaves blank.
    A fill agrees with every answer it crosses; two fills that disagree on a cell are both left out; and a fill stands only
    where a crossing answer, the first reading's or another fill, is read and agrees: with nothing across it, no second
    light says it."""
    held = {}
    for key, word in answers.items():
        for rc, ch in zip(lts[key], word):
            held.setdefault(rc, set()).add(ch)
    new = {k: w for k, w in more.items()
           if k not in answers and all(held.get(rc, {ch}) == {ch} for rc, ch in zip(lts[k], w))}
    put = {}
    for key, word in new.items():
        for rc, ch in zip(lts[key], word):
            put.setdefault(rc, set()).add(ch)
    new = {k: w for k, w in new.items() if all(len(put[rc]) == 1 for rc in lts[k])}
    read = [*answers, *new]
    return {k: w for k, w in new.items() if any(j != k and set(lts[k]) & set(lts[j]) for j in read)}


def filled(image, grid, answers, stats, bounded=False, classify=False, lean=False, enums=None, prove=False, keep=None):
    """(answers, stats) of reading `answers` ({(number, direction): word}, `stats`) of solution-grid crop `image` with
    lights it left blank filled off the lattice fitted to the grid's blocks (drifted_framing), where every lattice of the
    crop's framings lies off it; the other arguments are read_answers'. A reading that took every light is returned as it
    is, the picture not opened. The answers given are never changed (fill_blanks). With fills, stats gain "filled"
    ({"12-across": word}) and "blocks" is the better of the two readings'. `keep`(key, word), where given, says which of
    the second reading's words may fill at all."""
    lts = lights(grid)
    if all(key in answers for key in lts):
        return answers, stats
    try:
        gray = np.asarray(Image.open(image).convert("L"))
        fitted = drifted_framing(gray, grid, framings(gray, grid))
    except (OSError, ValueError):
        return answers, stats
    if not fitted:
        return answers, stats
    with grid_ocr_cache.crop_scope(image):
        more, other = read_framed(image, grid, bounded, classify, lean, enums, prove=prove, fitted=fitted)
    new = fill_blanks(lts, answers, {k: w for k, w in more.items() if keep is None or keep(k, w)})
    if not new:
        return answers, stats
    answers = {**answers, **new}
    named = {f"{n}-{d}": w for (n, d), w in new.items()}
    stats = {**stats, "accepted": len(answers), "filled": named, "blocks": max(stats.get("blocks", 0), other["blocks"])}
    for strips in ("strips", "readStrips"):
        if strips in stats:
            stats[strips] = {k: v for k, v in stats[strips].items() if k not in named}
    return answers, stats


def read_answers(image, grid, tight=False, bounded=False, classify=False, lean=False, enums=None, framing=None,
                 named=False, prove=False):
    """({(number, direction): answer} accepted, stats) for a solution image
    and the puzzle's grid (rows of "#" and ".").

    With `tight` (the image is the grid, frame to frame) it is read_framed
    (`bounded`, `classify` and `framing` passed on).
    Else cells are read by read_lights and sure_letters. A light is accepted when every one of its cells is read, some
    recogniser read the light itself as exactly that word, and the word is
    known(). The recogniser's outputs on `image` (a file) are kept by grid_ocr_cache."""
    with grid_ocr_cache.crop_scope(image):
        return _read_answers(image, grid, tight, bounded, classify, lean, enums, framing, named, prove)


def _read_answers(image, grid, tight, bounded, classify, lean, enums, framing, named=False, prove=False):
    if tight:
        return read_framed(image, grid, bounded, classify, lean, enums, framing, named, prove)
    gray = np.asarray(Image.open(image).convert("L"))
    lat = lattice(gray, len(grid), tight)
    lts = lights(grid)
    sure, full = read_lights(lts, lambda r, c: cell(gray, lat, r, c))
    read = sure_letters(sure)
    accepted = {}
    for key, cells in lts.items():
        if all(rc in read for rc in cells):
            word = "".join(read[rc] for rc in cells)
            if word in full.get(key, ()) and sure_word(word):
                accepted[key] = word
    stats = {"lights": len(lts), "fullReads": len(full), "accepted": len(accepted),
             "cellsRead": len(read), "cells": len({rc for c in lts.values() for rc in c}),
             # Cells read surely from both directions, and how many of them clash.
             "sureCrossings": sum(1 for v in sure.values()
                                  if {"across", "down"} <= {r[0] for rs in v.values() for r in rs}),
             "sureClashes": sum(1 for v in sure.values() if len(v) > 1),
             "blocks": round(block_agreement(gray, grid, lat), 3)}
    return accepted, stats


_WORDS = None
_LEMMAS = None
_LEXICON = None
#: The only words under four letters a run-together answer may contain:
#: WordNet's others are mostly abbreviations (RU + GE would pass RUGE).
SHORT_WORDS = {"a", "i", "am", "an", "as", "at", "be", "by", "do", "go", "he", "if",
               "in", "is", "it", "me", "my", "no", "of", "on", "or", "so", "to", "up",
               "us", "we", "all", "and", "any", "are", "but", "can", "for", "get", "had",
               "has", "her", "him", "his", "how", "man", "men", "new", "not", "now",
               "old", "one", "out", "own", "pen", "put", "red", "run", "say", "see",
               "set", "she", "the", "too", "two", "way", "who", "why", "you"}


#: The regular inflections known() adds to a lemma, by the part of speech WordNet gives it
#: (tools/data/wordnet_pos.json.gz, tools/build_wordnet_pos.py): a noun takes a plural, a verb -s -ed -ing -er,
#: an adjective or adverb -er -est (no plural: it made ADORNEDS and LAIDS words). Every ending on every lemma made BULLBAT (a noun) BULLBATER, a word a
#: recogniser misread of PULLBAKER passed on.
ENDINGS = {"n": ("s",), "v": ("s", "ed", "ing", "er"), "a": ("er", "est"), "r": ("er", "est")}
#: The endings that inflect only a lemma ending in e (wise: wised, wiser,
#: wisest), by part of speech. On any other lemma they make a misread a word: WOOF + R passed
#: WOOER read as WOOFR.
E_ENDINGS = {"n": (), "v": ("d", "r"), "a": ("r", "st"), "r": ("r", "st")}
#: The endings after which a plural takes -es (box, bush, church, potato).
ES_AFTER = ("s", "x", "z", "ch", "sh", "o")


#: A lemma in consonant + y: its plural, third person, past and comparatives change the y to i (lady: ladies, carry:
#: carried, carrier, happy: happier, happiest); only its -ing keeps the y. After a vowel the y stays (boys, played, player).
Y_AFTER_CONSONANT = re.compile(r"[^aeiouy]y$")


def inflected(lemma, pos):
    """The regular inflections of `lemma` (letters only) for the parts of speech `pos` (letters of "nvar"):
    a noun's plural, a verb's -s -ed -ing -er, an adjective's or adverb's -er -est, with the spelling rules
    of e, -es and y: a lemma in consonant + y takes -ies -ied -ier -iest (OLIGOPOLYS, STUDYED, HAPPYER are no
    words), one in vowel + y the plain ending (boys, played)."""
    out = set()
    soft_y = bool(Y_AFTER_CONSONANT.search(lemma))
    for p in pos:
        for end in ENDINGS[p]:
            if soft_y and end != "ing":
                out.add(lemma[:-1] + ("ies" if end == "s" else "i" + end))
            else:
                out.add(lemma + end)
        if lemma.endswith("e"):
            out.update(lemma + end for end in E_ENDINGS[p])
            if p == "v":
                out.update((lemma[:-1] + "ing", lemma[:-1] + "ed"))
        if p in "nv" and lemma.endswith(ES_AFTER):
            out.add(lemma + "es")
        if soft_y and p == "v":
            out.add(lemma[:-1] + "ied")
    return out


def possessive_ys(lemmas):
    """The lemmas that are a possessive, no plural: consonant + ys of a lemma whose -ies plural is a lemma too
    (LADYS, BABYS, PARTYS, SKYS: WordNet holds "lady's" so). KENNEDYS and STANDBYS, with no -ies plural, stay."""
    return {w for w in lemmas if len(w) > 3 and w.endswith("ys") and Y_AFTER_CONSONANT.search(w[:-1])
            and w[:-1] in lemmas and w[:-2] + "ies" in lemmas}


def answer(word, reads):
    """Whether a light's letters may be filed: one known() word, or words of
    three letters or more run together that a recogniser read the light as
    whole (`reads`). A misread letter leaves junk run-togethers: HALLEY
    read as A + ALLEY, ADDISON as A + DO + IS + ON."""
    if not known(word):
        return False
    w = word.lower()
    if w in wordnet():
        return True
    ends = {0}
    for i in range(3, len(w) + 1):
        if any(j in ends and w[j:i] in wordnet() for j in range(i - 2)):
            ends.add(i)
    return word in reads and len(w) in ends


def wordnet():
    """The words known() builds on: WordNet's lemmas, their regular
    inflections and SHORT_WORDS, loaded on first use."""
    global _WORDS, _LEMMAS
    if _WORDS is None:
        with gzip.open(TOOLS / "data" / "wordnet.json.gz", "rt", encoding="utf-8") as f:
            lemmas = {re.sub(r"[^a-z]", "", w.lower()) for w in json.load(f)["words"]}
        with gzip.open(TOOLS / "data" / "wordnet_pos.json.gz", "rt", encoding="utf-8") as f:
            parts = json.load(f)
        _LEMMAS = (lemmas - possessive_ys(lemmas)) | SHORT_WORDS
        _WORDS = set(_LEMMAS)
        for raw, pos in parts.items():
            w = re.sub(r"[^a-z]", "", raw.lower())
            if len(w) > 2:
                _WORDS.update(inflected(w, pos))
    return _WORDS


def known(word):
    """Whether an answer is WordNet's (a lemma or a regular inflection of one),
    or up to four words run together, each of four letters or more unless it
    is one of SHORT_WORDS, and each a lemma or an inflection lexicon() lists:
    BATER, a regular one of "bate" no dictionary has, made BULLBATER two words. A misread letter rarely leaves a
    word: RUSE read as RUGE is caught here."""
    words = wordnet()
    w = word.lower()
    if w in words:
        return True
    joins = joinable()
    parts = {0: 0}   # prefix length -> fewest words that spell it
    for i in range(1, len(w) + 1):
        best = min((parts[j] + 1 for j in parts if j < i and w[j:i] in joins
                    and (i - j > 3 or w[j:i] in SHORT_WORDS)),
                   default=None)
        if best is not None and best <= 4:
            parts[i] = best
    return len(w) in parts


_JOINS = None


def joinable():
    """The words known() runs together: WordNet's lemmas and SHORT_WORDS, and the inflections lexicon() lists."""
    global _JOINS
    if _JOINS is None:
        words, have = wordnet(), lexicon()
        _JOINS = {w for w in words if w in _LEMMAS or w.upper() in have}
    return _JOINS


def lexicon():
    """tools/data/lexicon.tsv's words, upper case."""
    global _LEXICON
    if _LEXICON is None:
        with open(TOOLS / "data" / "lexicon.tsv", encoding="utf-8") as f:
            _LEXICON = {line.split("\t", 1)[0] for line in f if not line.startswith("#")}
    return _LEXICON


_LISTED = None


def sure_word(word):
    """Whether a light read surely in every cell and whole as `word` may be
    filed: a known() word, or one of tools/data/lexicon.tsv's (UKACD, the
    British cryptic word list: REDINGOTE, OLOROSO, WHODUNNIT are no
    WordNet words), cmudict's (names: HILARY, GLADYS, OSRIC) or
    corpus_words()' (phrases: HOLIERTHANTHOU, LEFTOFF, GOBETWEEN). A letter
    misread surely still leaves no word there (PIRSTREFUSAL, AGREETNG). Glyph-matched letters stay with known(): a
    wider list gives a guessed letter more words to land on."""
    return known(word) or listed(word)


def listed(word):
    """Whether `word` is one listed word, no run-together: WordNet's (a lemma
    or a regular inflection), tools/data/lexicon.tsv's, cmudict's or
    corpus_words()'."""
    global _LISTED
    if _LISTED is None:
        with gzip.open(TOOLS / "data" / "cmudict.txt.gz", "rt", encoding="utf-8") as f:
            _LISTED = lexicon() | {line.split("\t", 1)[0].upper() for line in f if not line.startswith("#")}
    known("A")
    return word.lower() in wordnet() or word.upper() in _LISTED or word.upper() in corpus_words()


def name_only(word):
    """Whether `word` is listed() by cmudict alone, no dictionary's word: ~60,000 of its 122,000
    are surnames and spellings of names (TROEGER, which the classifier decoded at 50 to 1 for a
    1974 print's TRIGGER, its I and G misread). Such a word stands on the evidence a word no list
    holds needs (unlisted_reads'), not on a margin over listed rivals."""
    listed("A")
    w = word.upper()
    return w in _LISTED and w not in (_LEXICON or ()) and word.lower() not in wordnet() and w not in corpus_words()


#: {length: {sorted letters: [listed_of words]}}: clue_wordplay's anagram index, built a length at a time.
_ANAGRAMS = {}


def clue_words(text):
    """The words of clue `text` in capitals, letters only, its trailing enumeration ("(4,6)") left off."""
    text = re.sub(r"\(\s*[\d,\-\s.]+\s*\)\s*$", "", text or "")
    return [x for x in (re.sub(r"[^A-Z]", "", w.upper()) for w in re.findall(r"[A-Za-z][A-Za-z'’\-]*", text)) if x]


def clue_wordplay(text, n):
    """{word: how} of the listed_of(`n`) words clue `text`'s letters spell: "anagram", the letters of two or
    more of its words in a row (a word's own letters, its definition's as often as its fodder, give SHRUB
    for "Drop clean brush"), not as they stand; "hidden", letters in a row across a word break, not whole
    words; "reversed", those read backwards."""
    words, _ = listed_of(n)
    if n not in _ANAGRAMS:
        by = {}
        for w in words:
            by.setdefault("".join(sorted(w)), []).append(w)
        _ANAGRAMS[n] = (by, set(words))
    by, have = _ANAGRAMS[n]
    toks = clue_words(text)
    out = {}
    for i in range(len(toks)):
        run = toks[i]
        for j in range(i + 1, len(toks)):
            run += toks[j]
            if len(run) > n:
                break
            if len(run) == n:
                for w in by.get("".join(sorted(run)), ()):
                    if w != run:
                        out.setdefault(w, "anagram")
    joined, ends = "", []
    for x in toks:
        joined += x
        ends.append(len(joined))
    starts = {0, *ends[:-1]}
    for a in range(len(joined) - n + 1):
        b = a + n
        if not any(a < k < b for k in ends) or (a in starts and b in ends):
            continue
        for w, how in ((joined[a:b], "hidden"), (joined[a:b][::-1], "reversed")):
            if w in have:
                out.setdefault(w, how)
    return out


def clue_spells(word, text):
    """How clue `text` spells `word` (capitals) as clue_wordplay spells listed words, for one given word, listed
    or not: "anagram", the letters of two or more of its words in a row, not as they stand; "hidden", letters in
    a row across a word break, not whole words; "reversed", those read backwards; else None."""
    n = len(word)
    if not n:
        return None
    toks = clue_words(text)
    key = sorted(word)
    for i in range(len(toks)):
        run = toks[i]
        for j in range(i + 1, len(toks)):
            run += toks[j]
            if len(run) > n:
                break
            if len(run) == n and run != word and sorted(run) == key:
                return "anagram"
    joined, ends = "", []
    for x in toks:
        joined += x
        ends.append(len(joined))
    starts = {0, *ends[:-1]}
    for a in range(len(joined) - n + 1):
        b = a + n
        if not any(a < k < b for k in ends) or (a in starts and b in ends):
            continue
        if joined[a:b] == word:
            return "hidden"
        if joined[a:b][::-1] == word:
            return "reversed"
    return None


#: word_spells: the fewest letters of a word one clue word anagrams; of one hidden or reversed inside a longer clue word.
ONE_WORD_ANAGRAM, ONE_WORD_HIDDEN = 3, 4


def word_spells(word, text):
    """How one word of clue `text` spells `word` (capitals) where clue_spells needs two or more or a word break:
    "anagram1", one clue word's letters, not as they stand (ARCOT "Displaced Croat", ODETS "dotes on cooking",
    MOYNE "Money is hidden in Ireland"); "inword", in a row inside a longer clue word (HATTA "Looking-glass messenger
    from Manhattan", ASSUR "City first in the assurance business"); "revword", so read backwards; else None.
    clue_wordplay leaves these out (a clue word's own anagram is its definition's as often as its fodder: SHRUB
    for "brush"), but for a word another reader already spells (spelt_word: the VLM's strip) it is the setter's
    fodder. ONE_WORD_ANAGRAM and ONE_WORD_HIDDEN letters or more."""
    n = len(word)
    if n < ONE_WORD_ANAGRAM:
        return None
    key = sorted(word)
    for tok in clue_words(text):
        if len(tok) == n and tok != word and sorted(tok) == key:
            return "anagram1"
    if n < ONE_WORD_HIDDEN:
        return None
    for tok in clue_words(text):
        if len(tok) > n and word in tok:
            return "inword"
        if len(tok) > n and word[::-1] in tok:
            return "revword"
    return None


#: vouched_fit: a blank light is taken as the past answer (corpus_words, filed_words) its crossings leave, the
#: classifier's likeliest by VOUCHED_MARGIN log odds of those it allows: at least VOUCHED_KNOWN letters crossed,
#: every open letter VOUCHED_FLOOR likely, none read surely (VOUCHED_SURE) as another letter, and one read at
#: VOUCHED_SEEN or more. The reading of a heavy or faded print is too weak for clue_reads' CLUE_MARGIN, but the
#: crossings and the list of answers already given leave one word. 10-29 (r35), held out on the lights of 205
#: Times puzzles of 1939-42 left 2-6 short (each light's crossings from the other held lights, its own puzzle's
#: answers off the list unless a typed puzzle holds them too): 3,676 taken, 26 differing from the held word
#: (BOW WINDOW over the held file's HOW WINDOW, CROSIERS over CROZIERS: variants, not misreads); on their 205
#: puzzles' blank lights 150 taken, 30 puzzles left one short, 4 whole.
VOUCHED_KNOWN, VOUCHED_MARGIN, VOUCHED_FLOOR, VOUCHED_SEEN, VOUCHED_SURE = 2, np.log(100), 0.01, 0.5, 0.9
_VOUCHED = {}


def vouched_of(n):
    """(words, letter-index array) of the corpus_words() and filed_words() answers of `n` letters (one word, letters
    only), kept until either set is another."""
    c, f = corpus_words(), filed_words()
    kept = _VOUCHED.get("sets")
    if kept is None or kept[0] is not c or kept[1] is not f:
        by = {}
        for w in set(c) | set(f):
            if w.isascii() and w.isalpha():
                by.setdefault(len(w), []).append(w)
        _VOUCHED.clear()
        _VOUCHED.update(sets=(c, f), by=by, arr={})
    if n not in _VOUCHED["arr"]:
        ws = sorted(_VOUCHED["by"].get(n, ()))
        _VOUCHED["arr"][n] = (ws, np.array([[AZ.index(ch) for ch in w] for w in ws], dtype=np.int8).reshape(len(ws), n))
    return _VOUCHED["arr"][n]


def vouched_fit(cells, pattern, probs, enum=None):
    """The past answer (vouched_of) a blank light on `cells` takes where its crossings give `pattern` (? open), by
    the classifier's `probs` ({cell: 26 letter probabilities}): an enumeration of one word of the light's length,
    VOUCHED_KNOWN or more letters crossed, the fitting words that the classifier allows (VOUCHED_FLOOR every open
    letter, none a surely read other, one VOUCHED_SEEN) led by VOUCHED_MARGIN over the next; else None."""
    n = len(pattern)
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    known = n - pattern.count("?")
    if len(parts) != 1 or parts[0] != n or len(cells) != n or known < VOUCHED_KNOWN or known == n:
        return None
    opened = [i for i, p in enumerate(pattern) if p == "?"]
    try:
        P = np.array([[float(x) for x in probs[cells[i]]] for i in opened])
    except (KeyError, IndexError, TypeError, ValueError):  # a cell with no probabilities
        return None
    if P.ndim != 2 or P.shape[1] != len(AZ):
        return None
    ws, arr = vouched_of(n)
    ok = np.ones(len(ws), bool)
    for i, ch in enumerate(pattern):
        if ch != "?":
            ok &= arr[:, i] == AZ.index(ch)
    idx = np.nonzero(ok)[0]
    if not len(idx):
        return None
    letters = arr[idx][:, opened].astype(int)
    pr = P[np.arange(len(opened))[None, :], letters]
    other = (letters != P.argmax(1)[None, :]) & (P.max(1) >= VOUCHED_SURE)[None, :]
    good = (pr.min(1) >= VOUCHED_FLOOR) & ~other.any(1) & (pr.max(1) >= VOUCHED_SEEN)
    if not good.any():
        return None
    score = np.where(good, np.log(np.maximum(pr, 1e-6)).sum(1), -np.inf)
    order = np.argsort(-score, kind="stable")
    if len(order) > 1 and not score[order[0]] - score[order[1]] > VOUCHED_MARGIN:
        return None
    return ws[idx[order[0]]]


#: one_fit: a blank light is taken as the one word of the dictionary (wordnet) and the past answers (filed_words) that
#: its crossings and enumeration leave, at least half its letters crossed and ONE_FIT_MIN long; the caller adds an
#: independent check (the clue's definition). _ONE_FIT holds the sets it was made of and {(length, place, letter):
#: words} of them.
ONE_FIT_MIN = 4
_ONE_FIT = {}


def one_fit_of(n, place=None, letter=None):
    """The words of `n` letters (upper case, letters only) of wordnet() and filed_words(), sorted, those with `letter`
    at index `place` where given; kept until either set is another."""
    w, f = wordnet(), filed_words()
    kept = _ONE_FIT.get("sets")
    if kept is None or kept[0] is not w or kept[1] is not f:
        _ONE_FIT.clear()
        _ONE_FIT.update(sets=(w, f), by={})
        for x in sorted(set(f) | {x.upper() for x in w}):
            if x.isascii() and x.isalpha():
                _ONE_FIT["by"].setdefault((len(x), None, None), []).append(x)
                for i, ch in enumerate(x):
                    _ONE_FIT["by"].setdefault((len(x), i, ch), []).append(x)
    return _ONE_FIT["by"].get((n, place, letter), [])


def one_fit(pattern, enum=None, drop=()):
    """The one word of one_fit_of's lexicon, less the words of `drop`, that fits `pattern` (the light's crossed
    letters, ? open) with an enumeration of one word of its length, at least half its letters crossed and one open;
    None where none or two fit."""
    n = len(pattern)
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    known = [i for i, ch in enumerate(pattern) if ch != "?"]
    if n < ONE_FIT_MIN or parts != [n] or len(known) == n or 2 * len(known) < n or not all(pattern[i].isalpha() for i in known):
        return None
    rx = re.compile(pattern.replace("?", "[A-Z]"))
    fits = [w for w in one_fit_of(n, known[0], pattern[known[0]]) if w not in drop and rx.fullmatch(w)]
    return fits[0] if len(fits) == 1 else None


#: printed_fit: a blank light is taken as the one word of the lexicon (WordNet's lemmas, letters only, and the past
#: answers of corpus_words) that its crossings and enumeration leave, where PRINTED_KNOWN or more of its letters are
#: crossed and every one is the print's (the caller passes only those), and that word is a past answer. No other
#: lemma or past answer fits. 11-09 (r47, failure_shapes2/r47/ho2.py "B2"): held out on 3,500 complete Times files'
#: lights with 1 and 3 of each puzzle's lights hidden, 5,824 fills, 0 wrong. _PRINTED_FIT holds the sets it was made
#: of and {(length, place, letter): words} of them.
PRINTED_KNOWN = 2
_PRINTED_FIT = {}


def lemma_words():
    """WordNet's lemmas that are letters, spaces and hyphens only, upper case with those cut (ICECREAM); a set."""
    if "lemmas" not in _PRINTED_FIT:
        with gzip.open(TOOLS / "data" / "wordnet.json.gz", "rt", encoding="utf-8") as f:
            names = json.load(f)["words"]
        _PRINTED_FIT["lemmas"] = {w.replace(" ", "").replace("-", "").upper() for w in names
                                  if w.replace(" ", "").replace("-", "").isalpha() and w.isascii()}
    return _PRINTED_FIT["lemmas"]


def printed_fit_of(n, place=None, letter=None):
    """The words of `n` letters of lemma_words() and corpus_words(), those with `letter` at index `place` where
    given; kept until the corpus set is another."""
    past = corpus_words()
    if _PRINTED_FIT.get("past") is not past:
        by = {}
        for x in lemma_words() | {w for w in past if w.isascii() and w.isalpha()}:
            by.setdefault((len(x), None, None), []).append(x)
            for i, ch in enumerate(x):
                by.setdefault((len(x), i, ch), []).append(x)
        _PRINTED_FIT.update(past=past, by=by)
    return _PRINTED_FIT["by"].get((n, place, letter), [])


def printed_fit(pattern, enum=None):
    """The one word that fits `pattern` (upper case letters of the print's own crossings, ? open) with enumeration
    `enum` (one or several words, their lengths adding up to the light's), at least PRINTED_KNOWN letters crossed
    and one open, that is the only fit of printed_fit_of's lexicon and a past answer (corpus_words); else None."""
    n = len(pattern)
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    known = [i for i, ch in enumerate(pattern) if ch != "?"]
    if not parts or sum(parts) != n or len(known) < PRINTED_KNOWN or len(known) == n \
            or not all(pattern[i].isalpha() and pattern[i].isupper() for i in known):
        return None
    rx = re.compile(pattern.replace("?", "[A-Z]"))
    fits = [w for w in printed_fit_of(n, known[0], pattern[known[0]]) if rx.fullmatch(w)]
    return fits[0] if len(fits) == 1 and fits[0] in corpus_words() else None


#: (words: {lemma: [synset ids]}, synsets: [(gloss, hypernyms, instance hypernyms, neighbours, generic)])
#: of tools/data/wordnet.json.gz, for definition_linked; loaded on first use.
_SYNSETS = []
#: definition_linked: how far up the hypernyms each side climbs, and the most senses an answer may have
#: (a word of many senses links to almost any definition).
DEFINITION_DEPTH, DEFINITION_SENSES = 2, 8


def _wordnet_synsets():
    if not _SYNSETS:
        with gzip.open(TOOLS / "data" / "wordnet.json.gz", "rt", encoding="utf-8") as f:
            data = json.load(f)
        _SYNSETS.append((data["words"], data["synsets"]))
    return _SYNSETS[0]


def definition_linked(word, clue, names=False):
    """Whether answer `word` is linked in WordNet to clue text `clue`'s definition: one of its first or last
    one to three words (a phrase, or its plural, -ed or -ing form) shares a synset with the answer's senses,
    either side within DEFINITION_DEPTH hypernyms and a neighbour of the other's, or the two share a
    neighbour. The answer must be a lemma (or its plural) of at most DEFINITION_SENSES senses, counting none
    that is only an instance (a proper name) unless `names` (ETNA a volcano, IRAN in the Middle East); an end
    that opens the word (its first four letters) is not its definition. 10-26, held out on Times grids' known
    lights that clue_wordplay's one fitting word spelt: 1,656 right, 0 wrong (CHAMP, NOISE, LEWES all
    unlinked). Telling a true answer from a listed word one letter off it, alone, it is wrong 1 in 20 (10-27,
    400 held Times files: 14,528 right, 726 wrong; with names 15,383 and 752): THYME for THEME, ALDER for
    ELDER, the definition at the other end."""
    words, rows = _wordnet_synsets()

    def senses(phrase, inflected):
        for k in (phrase, phrase.replace(" ", "_"), phrase.replace(" ", "")):
            if k in words:
                return set(words[k])
        if inflected:
            for k in (re.sub(r"'s$", "", phrase), re.sub(r"s$", "", phrase), re.sub(r"es$", "", phrase),
                      re.sub(r"ies$", "y", phrase), re.sub(r"ed$", "", phrase), re.sub(r"ed$", "e", phrase),
                      re.sub(r"ing$", "", phrase), re.sub(r"ing$", "e", phrase)):
                if k != phrase and k in words:
                    return set(words[k])
        return set()

    def up(ids):
        out, edge = set(ids), set(ids)
        for _ in range(DEFINITION_DEPTH):
            nxt = set()
            for i in edge:
                nxt |= set(rows[i][1]) | set(rows[i][2])
            nxt -= out
            out |= nxt
            edge = nxt
        return out

    def near(ids):
        out = set(ids)
        for i in ids:
            out |= set(rows[i][3])
        return out

    w = word.lower()
    a = set(words.get(w, ()))
    if not a and w.endswith("s"):
        a = set(words.get(w[:-1], ())) or set(words.get(w[:-2], ()))
    if not names:
        a = {i for i in a if not (rows[i][2] and not rows[i][1])}
    if not a or len(a) > DEFINITION_SENSES:
        return False
    around = near(up(a))
    toks = [x.strip("'-") for x in re.findall(r"[a-z][a-z'\-]*", re.sub(r"\(\s*[\d,\-\s.]+\s*\)\s*$", "",
                                                                         (clue or "").lower()))]
    toks = [x for x in toks if x]
    for k in (1, 2, 3):
        if len(toks) < k:
            break
        for phrase in (" ".join(toks[:k]), " ".join(toks[-k:])):
            flat = re.sub(r"[ '\-]", "", phrase)
            if flat[:4] in w or w[:4] in flat:
                continue
            b = senses(phrase, True)
            if b and (around & b or near(up(b)) & a or near(a) & near(b)):
                return True
    return False


def cells_sure(word, cells, probs, held):
    """Whether each cell of `cells` that `held` ({cell: letter}) does not hold reads its letter of
    `word` at least UNLISTED_TOP likely."""
    return all(rc in held or probs[rc][AZ.index(ch)] >= UNLISTED_TOP for rc, ch in zip(cells, word))


#: clue_reads (a clue-constrained read of a Times grid 6+ lights short): a light is taken as the
#: likeliest candidate (fit_candidates) by CLUE_MARGIN log odds over the next, each cell no taken
#: crossing holds at least CLUE_FLOOR likely, none the classifier reads as another letter at CLUE_SURE.
#: Candidates are the listed words of each piece of the light's enumeration within CLUE_TOL of the
#: best piece, CLUE_CAP of them at most. 10-25, held out 5-fold on the known lights of 192 Times
#: puzzles 6+ short: 2,460 taken, 0 wrong by their clues (12 differ from the held file: its OCR's
#: MEACURE, BANDORA, BUM for RUM...).
CLUE_MARGIN, CLUE_FLOOR, CLUE_SURE = np.log(1000), 0.05, 0.9
CLUE_TOL, CLUE_CAP = np.log(1e4), 400


def _piece_candidates(cells, probs, held, multi):
    """[(word, log score)] of listed words for the piece on `cells`, agreeing with `held`, within
    CLUE_TOL of the best, best first (a short piece of a phrase: piece_listed's words only)."""
    ws, arr = listed_of(len(cells))
    if not len(ws):
        return []
    if multi and len(cells) <= 3:
        ok = np.array([piece_listed(w, True) for w in ws], bool)
    else:
        ok = np.ones(len(ws), bool)
    score = np.zeros(len(ws))
    for i, rc in enumerate(cells):
        if rc in held:
            ok &= arr[:, i] == AZ.index(held[rc])
        else:
            score += np.log(np.maximum(probs[rc][arr[:, i]], 1e-12))
    idx = np.nonzero(ok)[0]
    if not len(idx):
        return []
    sc = score[idx]
    keep = idx[sc >= sc.max() - CLUE_TOL]
    keep = keep[np.argsort(-score[keep], kind="stable")][:CLUE_CAP]
    return [(ws[i], float(score[i])) for i in keep]


def fit_candidates(cells, probs, held, enum):
    """[(word, log score)] of the light on `cells`: its enumeration's pieces' candidates
    (_piece_candidates) run together, within CLUE_TOL of the best, best first, CLUE_CAP at most."""
    sizes = pieces_of(enum, len(cells))
    multi = len(sizes) > 1
    out, at = [("", 0.0)], 0
    for s in sizes:
        span = cells[at:at + s]
        at += s
        if all(rc in held for rc in span):
            pl = [("".join(held[rc] for rc in span), 0.0)]
        else:
            pl = _piece_candidates(span, probs, held, multi)
        if not pl:
            return []
        nxt = [(a + w, x + y) for a, x in out for w, y in pl]
        best = max(x for _, x in nxt)
        out = sorted([c for c in nxt if c[1] >= best - CLUE_TOL], key=lambda c: -c[1])[:CLUE_CAP]
    return out


def clue_fit_ok(word, cells, probs, held, enum):
    """Whether `word` may stand on `cells`: each cell `held` does not hold at least CLUE_FLOOR
    likely and read as no other letter at CLUE_SURE, and a piece only a name list holds read
    surely (cells_sure)."""
    for rc, ch in zip(cells, word):
        if rc in held:
            continue
        p = probs[rc]
        if p[AZ.index(ch)] < CLUE_FLOOR or (p.max() >= CLUE_SURE and int(np.argmax(p)) != AZ.index(ch)):
            return False
    at = 0
    for size in pieces_of(enum, len(cells)):
        if name_only(word[at:at + size]) and not cells_sure(word[at:at + size], cells[at:at + size], probs, held):
            return False
        at += size
    return True


def clue_reads(lts, accepted, probs, enums):
    """({key: word} taken, {key: candidates} of each light left open) of grid lights `lts` past the
    `accepted` ones ({key: word}), by the classifier's `probs` and the clues' enumerations `enums`
    ({key: text}). Each open light's candidates (fit_candidates, on the taken letters) are pruned by
    its open crossings' (a letter no candidate of the crossing has there goes, unless the two share
    none: then a truth lies outside a list); the light whose best candidate leads by CLUE_MARGIN
    and fits (clue_fit_ok) is taken, the widest margin first, its letters held, until none is."""
    have, out = dict(accepted), {}
    while True:
        held = {rc: ch for k, w in have.items() for rc, ch in zip(lts[k], w)}
        C = {}
        for key, cells in lts.items():
            if key in have or any(rc not in probs for rc in cells):
                continue
            if any(rc in held and probs[rc][AZ.index(held[rc])] < CLASS_FLOOR for rc in cells):
                continue
            C[key] = fit_candidates(cells, probs, held, enums.get(key))
        where = {}
        for key in C:
            for i, rc in enumerate(lts[key]):
                where.setdefault(rc, []).append((key, i))
        changed = True
        while changed:
            changed = False
            for occ in where.values():
                if len(occ) < 2:
                    continue
                (a, i), (b, j) = occ[0], occ[1]
                if not C[a] or not C[b]:
                    continue
                both = {w[i] for w, _ in C[a]} & {w[j] for w, _ in C[b]}
                if not both:
                    continue
                na = [c for c in C[a] if c[0][i] in both]
                nb = [c for c in C[b] if c[0][j] in both]
                if len(na) < len(C[a]) or len(nb) < len(C[b]):
                    C[a], C[b] = na, nb
                    changed = True
        best = None
        for key, cs in C.items():
            if not cs:
                continue
            w, s = cs[0]
            m = s - cs[1][1] if len(cs) > 1 else np.inf
            if m < CLUE_MARGIN or not clue_fit_ok(w, lts[key], probs, held, enums.get(key)):
                continue
            if best is None or m > best[0]:
                best = (m, key, w)
        if best is None:
            return out, C
        have[best[1]] = out[best[1]] = best[2]


#: The repo whose committed puzzles/ corpus_words() reads (tests point it at
#: a scratch git tree), and the channels and solution origins it trusts: a
#: person typed these answers. An OCR read of a page (newspaper, book) or a
#: model's solve is left out, so a misread filed once never vouches for
#: itself. Clue words are left out too: a typo in a clue (the Guardian's
#: "Ecstacy" in cryptic-23537) vouched for a misread ECSTASY.
CORPUS_ROOT = TOOLS.parent
CORPUS_CHANNELS = ("publisher", "wayback", "blog", "authored")
CORPUS_ORIGINS = ("published", "writeup", "authored")
_CORPUS = {}
_PUZZLE_FILE = re.compile(r"puzzles/[^/]+/[^/]+/[^/]+-[0-9]+\.json")


def _corpus_answers(body):
    """The answers, space-separated, a puzzle file's bytes give
    corpus_words()."""
    pz = json.loads(body)
    if ((pz.get("source") or {}).get("retrievedFrom") not in CORPUS_CHANNELS
            or (pz.get("solutions") or {}).get("origin") not in CORPUS_ORIGINS):
        return ""
    return " ".join(sorted({re.sub(r"[^A-Z]", "", e["solution"].upper())
                            for e in pz.get("entries") or [] if e.get("solution")} - {""}))


def corpus_words():
    """The answers of CORPUS_ROOT's committed puzzle files from a CORPUS_CHANNELS source with a
    CORPUS_ORIGINS solution, upper case. Each file's words are cached by its
    git blob in the git common dir, so a run parses only the files changed
    since the last, and the set itself by the blobs it was made of; outside
    a git checkout the set is empty."""
    key = str(CORPUS_ROOT)
    if key in _CORPUS:
        return _CORPUS[key]
    git = ["git", "-C", str(CORPUS_ROOT)]
    listed = subprocess.run(git + ["ls-files", "-s", "-z", "--", "puzzles"], capture_output=True, text=True,
                            check=False)
    common = subprocess.run(git + ["rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, check=False)
    if listed.returncode or common.returncode:
        _CORPUS[key] = frozenset()
        return _CORPUS[key]
    blobs = {rec.split("\t", 1)[0].split()[1] for rec in listed.stdout.split("\0")
             if "\t" in rec and _PUZZLE_FILE.fullmatch(rec.split("\t", 1)[1])}
    store = Path(common.stdout.strip()) / "ct-corpus-answers.pickle"
    merged = store.with_name("ct-corpus-answers.txt")
    digest = hashlib.sha1(" ".join(sorted(blobs)).encode()).hexdigest()
    try:
        with open(merged, encoding="utf-8") as f:
            if f.readline().strip() == digest:
                _CORPUS[key] = frozenset(f.read().split())
                return _CORPUS[key]
    except OSError:
        pass
    try:
        with open(store, "rb") as f:
            cached = pickle.load(f)
    except (OSError, EOFError, pickle.UnpicklingError):
        cached = {}
    fresh = sorted(blobs - cached.keys())
    if fresh:
        out = subprocess.run(git + ["cat-file", "--batch"], input="\n".join(fresh).encode() + b"\n",
                             capture_output=True, check=True).stdout
        pos = 0
        while pos < len(out):
            nl = out.index(b"\n", pos)
            sha, _, size = out[pos:nl].split()
            cached[sha.decode()] = _corpus_answers(out[nl + 1:nl + 1 + int(size)])
            pos = nl + 2 + int(size)
    if fresh or cached.keys() - blobs:
        cached = {b: cached[b] for b in blobs}
        with tempfile.NamedTemporaryFile("wb", dir=store.parent, delete=False) as f:
            pickle.dump(cached, f)
        os.replace(f.name, store)
    _CORPUS[key] = frozenset(" ".join(cached[b] for b in blobs).split())
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=store.parent, delete=False) as f:
        f.write(digest + "\n" + "\n".join(sorted(_CORPUS[key])))
    os.replace(f.name, merged)
    return _CORPUS[key]


#: {CORPUS_ROOT: filed_words()'s set}
_FILED = {}


def _filed_answers(body):
    """The answers, space-separated, of a puzzle file's bytes, whatever its source and origin (filed_words)."""
    try:
        pz = json.loads(body)
    except ValueError:
        return ""
    return " ".join(sorted({re.sub(r"[^A-Z]", "", (e.get("solution") or "").upper())
                            for e in pz.get("entries") or [] if isinstance(e, dict)} - {""}))


def filed_words():
    """The answers of every committed puzzle file of CORPUS_ROOT, upper case, whatever its channel or
    solution origin: corpus_words() and the answers the readers filed off printed pages too (an OCR'd
    grid's, a model's). A misread filed once is here, so it vouches for no read alone; the VLM's strip
    reply that two readers spell alike and that another puzzle's answer spells too stands on it
    (file_archive_org_puzzles.filed_word). Cached as corpus_words() is, by blob, in the git common dir."""
    key = str(CORPUS_ROOT)
    if key in _FILED:
        return _FILED[key]
    git = ["git", "-C", str(CORPUS_ROOT)]
    listed = subprocess.run(git + ["ls-files", "-s", "-z", "--", "puzzles"], capture_output=True, text=True,
                            check=False)
    common = subprocess.run(git + ["rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, check=False)
    if listed.returncode or common.returncode:
        _FILED[key] = frozenset()
        return _FILED[key]
    blobs = {rec.split("\t", 1)[0].split()[1] for rec in listed.stdout.split("\0")
             if "\t" in rec and _PUZZLE_FILE.fullmatch(rec.split("\t", 1)[1])}
    store = Path(common.stdout.strip()) / "ct-filed-answers.pickle"
    merged = store.with_name("ct-filed-answers.txt")
    digest = hashlib.sha1(" ".join(sorted(blobs)).encode()).hexdigest()
    try:
        with open(merged, encoding="utf-8") as f:
            if f.readline().strip() == digest:
                _FILED[key] = frozenset(f.read().split())
                return _FILED[key]
    except OSError:
        pass
    try:
        with open(store, "rb") as f:
            cached = pickle.load(f)
    except (OSError, EOFError, pickle.UnpicklingError):
        cached = {}
    fresh = sorted(blobs - cached.keys())
    if fresh:
        for sha, body in zip(fresh, gitio.blobs(fresh, repo=CORPUS_ROOT), strict=True):
            if body is None:
                raise FileNotFoundError(f"git holds no blob {sha} of the committed puzzles")
            cached[sha] = _filed_answers(body)
    if fresh or cached.keys() - blobs:
        cached = {b: cached[b] for b in blobs}
        with tempfile.NamedTemporaryFile("wb", dir=store.parent, delete=False) as f:
            pickle.dump(cached, f)
        os.replace(f.name, store)
    _FILED[key] = frozenset(" ".join(cached[b] for b in blobs).split())
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=store.parent, delete=False) as f:
        f.write(digest + "\n" + "\n".join(sorted(_FILED[key])))
    os.replace(f.name, merged)
    return _FILED[key]


#: clue_repeat: a blank light whose clue (its text and count) another committed puzzle prints too takes that
#: puzzle's answer where it fits the crossings (CLUE_REPEATED). The Times, like every cryptic, sets the same clue
#: again over the years, and its answer stands: 10-29 (r36), held out on 28,452 Times lights whose clue another
#: puzzle's file holds (12+ letters of clue, the light's own half of its letters crossed), the one answer the
#: other files' fits leave is the held word 55,468 times of 55,677 (209 differ, most the other file's or the held
#: file's own misread: DECENT/RECENT, ODER/ADER, JABBER/YABBER). CLUE_REPEAT_MIN: the shortest clue (letters and
#: digits only) it trusts; CLUE_REPEAT_KNOWN: the letters a light must have crossed.
CLUE_REPEAT_MIN, CLUE_REPEAT_KNOWN = 12, 2
_CLUES = {}


def clue_key(text, enum):
    """The key of a clue for clue_repeat: its text's lower-case letters and digits (12+ of them; else None) and the
    counts of its enumeration, as a short hash."""
    flat = re.sub(r"[^a-z0-9]", "", (text or "").lower())
    if len(flat) < CLUE_REPEAT_MIN:
        return None
    return hashlib.sha1((flat + "|" + ",".join(re.findall(r"\d+", enum or ""))).encode()).hexdigest()[:14]


def _clue_tokens(body):
    """The entries of a puzzle file's bytes as space-separated "id|clue key|ANSWER|trust" tokens (ANSWER empty for a
    blank light; trust T for an answer a person typed, as corpus_words trusts, else f), for filed_clues."""
    try:
        pz = json.loads(body)
    except ValueError:
        return ""
    trust = ((pz.get("source") or {}).get("retrievedFrom") in CORPUS_CHANNELS
             and (pz.get("solutions") or {}).get("origin") in CORPUS_ORIGINS)
    out = []
    for e in pz.get("entries") or []:
        if not isinstance(e, dict) or not isinstance(e.get("clue"), dict):
            continue
        k = clue_key(e["clue"].get("text"), e["clue"].get("enumeration"))
        if k:
            out.append("%s|%s|%s|%s" % (pz.get("id"), k, re.sub(r"[^A-Z]", "", (e.get("solution") or "").upper()),
                                         "T" if trust else "f"))
    return " ".join(out)


def filed_clues():
    """{clue key: [(puzzle id, answer, trusted)]} of the committed puzzle files of CORPUS_ROOT, for the clues some
    file leaves a light blank on (clue_repeat asks only those), every file's answers to them; parsed by blob and
    kept in the git common dir as filed_words is."""
    key = str(CORPUS_ROOT)
    if key in _CLUES:
        return _CLUES[key]
    git = ["git", "-C", str(CORPUS_ROOT)]
    listed = subprocess.run(git + ["ls-files", "-s", "-z", "--", "puzzles"], capture_output=True, text=True,
                            check=False)
    common = subprocess.run(git + ["rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, check=False)
    if listed.returncode or common.returncode:
        _CLUES[key] = {}
        return _CLUES[key]
    blobs = {rec.split("\t", 1)[0].split()[1] for rec in listed.stdout.split("\0")
             if "\t" in rec and _PUZZLE_FILE.fullmatch(rec.split("\t", 1)[1])}
    store = Path(common.stdout.strip()) / "ct-clue-tokens.pickle"
    merged = store.with_name("ct-clue-answers.txt")
    digest = hashlib.sha1(" ".join(sorted(blobs)).encode()).hexdigest()
    try:
        with open(merged, encoding="utf-8") as f:
            if f.readline().strip() == digest:
                found = {}
                for line in f:
                    k, _, rest = line.rstrip("\n").partition(" ")
                    found[k] = [tuple(x.split("|")) for x in rest.split(" ") if x]
                _CLUES[key] = {k: [(p, a, t == "T") for p, a, t in v] for k, v in found.items()}
                return _CLUES[key]
    except OSError:
        pass
    try:
        with open(store, "rb") as f:
            cached = pickle.load(f)
    except (OSError, EOFError, pickle.UnpicklingError):
        cached = {}
    fresh = sorted(blobs - cached.keys())
    if fresh:
        for sha, body in zip(fresh, gitio.blobs(fresh, repo=CORPUS_ROOT), strict=True):
            if body is None:
                raise FileNotFoundError(f"git holds no blob {sha} of the committed puzzles")
            cached[sha] = _clue_tokens(body)
    if fresh or cached.keys() - blobs:
        cached = {b: cached[b] for b in blobs}
        with tempfile.NamedTemporaryFile("wb", dir=store.parent, delete=False) as f:
            pickle.dump(cached, f)
        os.replace(f.name, store)
    wanted = set()
    for b in blobs:
        for tok in cached[b].split():
            pid, k, ans, _ = tok.split("|")
            if not ans:
                wanted.add(k)
    by = {}
    for b in blobs:
        for tok in cached[b].split():
            pid, k, ans, tr = tok.split("|")
            if ans and k in wanted:
                by.setdefault(k, []).append((pid, ans, tr))
    _CLUES[key] = {k: [(p, a, t == "T") for p, a, t in v] for k, v in by.items()}
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=store.parent, delete=False) as f:
        f.write(digest + "\n")
        for k, v in sorted(by.items()):
            f.write(k + " " + " ".join("|".join(x) for x in v) + "\n")
    os.replace(f.name, merged)
    return _CLUES[key]


def clue_repeat(text, enum, pattern, puzzle_id=None):
    """The answer another committed puzzle gives a clue of the same text and count (clue_key) that fits the crossings
    `pattern` (? open) of a blank light, where all the files' fits leave one answer, CLUE_REPEAT_KNOWN or more
    letters crossed, another puzzle's than `puzzle_id`'s, and it is a typed answer (a published or written-up
    puzzle's) or two puzzles' read answers alike, listed or a past answer (corpus_words); else None."""
    n = len(pattern)
    known = n - pattern.count("?")
    k = clue_key(text, enum)
    if not k or known < CLUE_REPEAT_KNOWN or known == n:
        return None
    fits = {}
    for pid, ans, trusted in filed_clues().get(k, ()):
        if pid != puzzle_id and len(ans) == n and all(p == "?" or p == c for p, c in zip(pattern, ans)):
            seen = fits.setdefault(ans, [set(), False])
            seen[0].add(pid)
            seen[1] = seen[1] or trusted
    if len(fits) != 1:
        return None
    word, (ids, trusted) = next(iter(fits.items()))
    if not (trusted or len(ids) >= 2):
        return None
    sizes = pieces_of(enum, n)
    if word not in corpus_words() and not all(piece_listed(word[sum(sizes[:i]):sum(sizes[:i + 1])], len(sizes) > 1)
                                              for i in range(len(sizes))):
        return None
    return word


# ------------------------------------------------------------ pairing

def _day(text):
    m = re.search(r"\w+day (\d{1,2} \w+ \d{4})", text)
    try:
        return datetime.date(*time.strptime(m.group(1), "%d %B %Y")[:3]) if m else None
    except ValueError:
        return None


_ARTICLES = {}


def _read_article(d):
    """(print day or None, is a solution) read from an article dir, or None
    when meta.json is unreadable."""
    try:
        title = json.loads((d / "meta.json").read_text()).get("title", "")
    except (OSError, ValueError):
        return None
    first = (d / "ocr.txt").read_text(encoding="utf-8", errors="replace")[:400]
    day = _day(first.splitlines()[0] if first else "")
    return day, "solution" in title.lower().split(" - trove")[0]


def _articles_index_path(cache):
    """The index file of `cache`'s articles, one for each kind of key _listed gives: a process that stats the disk
    would replace every entry of one that reads the memos, and each later process would read 15,000 articles again."""
    key = hashlib.sha1(str(cache).encode()).hexdigest()[:10]
    stat = "" if _off_memos(cache) else "-stat"
    return Path.home() / ".cache" / "cryptic-teacher" / f"trove-articles-{key}{stat}.json"


def _off_memos(cache):
    """Whether _listed lists `cache` off the SSD memos."""
    return media_manifest.on_media(cache) and media_manifest.complete(media_manifest.TROVE_TITLES)


def _listed(cache):
    """[(article dir, index key, solution or None)] for each cached article
    with a grid image. On the media disk, once trove-titles is complete,
    from the SSD memos (titles; trove-inputs' files string holds the grid's
    presence and every file's size and mtime): nothing on the disk is
    listed or statted, bar an article trove-inputs lacks, taken off the
    disk once and appended (file_trove_puzzles._inputs_off_disk). Else the
    cache is listed and statted."""
    if _off_memos(cache):
        import file_trove_puzzles
        titles = media_manifest.memo(media_manifest.TROVE_TITLES, "article", "title")
        inputs = file_trove_puzzles.trove_inputs()
        for name in sorted(a for a in titles if a):
            held = inputs.get(name, {})
            if "files" not in held:
                held = file_trove_puzzles._inputs_off_disk(cache / name, held)
            if "grid.jpg:-" not in held["files"]:
                yield cache / name, held["files"], "solution" in (titles[name] or "").lower().split(" - trove")[0]
        return
    for d in sorted(cache.iterdir()) if cache.exists() else ():
        try:
            if not (d / "grid.jpg").exists():
                continue
            key = [(d / "meta.json").stat().st_mtime_ns, (d / "ocr.txt").stat().st_mtime_ns]
        except OSError:
            continue
        yield d, key, None


def _articles(cache):
    """[(print day, article dir, is a solution)] for every cached article with
    a grid image, read once a process. What each dir held is kept in a file
    keyed by its files (_listed), so a process reads only the new or changed
    ones."""
    if cache in _ARTICLES:
        return _ARTICLES[cache]
    out = _ARTICLES[cache] = []
    index_path = _articles_index_path(cache)
    try:
        old = json.loads(index_path.read_text())
    except (OSError, ValueError):
        old = {}
    new = {}
    for d, key, solution in _listed(cache):
        got = old.get(d.name)
        if got and len(got) == 3 and got[0] == key:
            read = (datetime.date.fromisoformat(got[1]) if got[1] else None, got[2])
        else:
            read = _read_article(d)
            if read is None:
                continue
        if solution is not None:
            read = (read[0], solution)
        new[d.name] = [key, read[0].isoformat() if read[0] else None, read[1]]
        if read[0]:
            out.append((read[0], d, read[1]))
    if new != old:
        try:
            index_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = index_path.with_name(f"{index_path.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(new))
            os.replace(tmp, index_path)
        except OSError:
            pass
    return out


def lag_allowed(ocr_head, lag, puzzle_day):
    """Whether a solution article's own words allow a puzzle `lag` days earlier."""
    low = re.sub(r"\s+", " ", ocr_head.lower())
    if "published today" in low:
        return lag == 0
    m = re.search(r"published on\W*(monday|tuesday|wednesday|thursday|friday|saturday|sunday)", low)
    if m:
        return 0 < lag <= 7 and puzzle_day.strftime("%A").lower() == m.group(1)
    return 0 <= lag <= 9


def fits(gray, grid, rivals):
    """(how well the solution image `gray` fits `grid` (block_agreement), [how
    well it fits each rival puzzle image's grid]), or None when no lattice
    fits the image. `rivals` are the images (paths or files) of the other
    puzzles printed in the solution's window."""
    try:
        lat = lattice(gray, len(grid))
    except ValueError:
        return None
    mine = block_agreement(gray, grid, lat)
    rival = []
    for image in rivals:
        g, _ = trove_grid.read_grid(image)
        if g and len(g) == len(grid) and g != list(grid):
            rival.append(block_agreement(gray, g, lat))
    return mine, rival


def fits_anywhere(solution, grid, rivals):
    """fits() of the solution image file and the rival image files, run on the
    desktop when tools/ocr_remote.py can (the lattice search and each
    rival's grid read are ~1-10 s of numpy and pure Python a solution
    candidate, and the images are the only thing sent), else here in a
    local_slot(). A listed article can lack its picture: a solution with
    none is None, a rival with none is no rival."""
    import ocr_remote
    if not Path(solution).is_file():
        return None
    rivals = [p for p in rivals if Path(p).is_file()]
    blobs = [Path(p).read_bytes() for p in (solution, *rivals)]
    got = ocr_remote.call("solution_fits", [list(r) if not isinstance(r, str) else r for r in grid],
                          [len(b) for b in blobs], data=b"".join(blobs))
    if got is None or "fit" not in got[0]:
        with ocr_remote.local_slot():
            return fits(np.asarray(Image.open(solution).convert("L")), grid, rivals)
    fit = got[0]["fit"]
    return None if fit is None else (fit[0], list(fit[1]))


def fits_there(data, grid, sizes):
    """({"fit": fits() or None}, b"") of the solution image and rival images
    packed in `data` (their `sizes` in order), run on the desktop (CALLS)."""
    import io
    images, at = [], 0
    for size in sizes:
        images.append(io.BytesIO(data[at:at + size]))
        at += size
    gray = np.asarray(Image.open(images[0]).convert("L"))
    return {"fit": fits(gray, grid, images[1:])}, b""


def find_solution(puzzle_dir, grid, day, cache=CACHE, articles=None):
    """(solution article dir, None) for a puzzle article, or (None, why)."""
    articles = articles if articles is not None else _articles(cache)
    tried = []
    for sday, d, is_solution in articles:
        lag = (sday - day).days
        if not is_solution or not 0 <= lag <= 9:
            continue
        head = (d / "ocr.txt").read_text(encoding="utf-8", errors="replace")[:600]
        if not lag_allowed(head, lag, day):
            continue
        # The solution must fit this puzzle's grid better than every other
        # puzzle printed in its window.
        window = [p / "grid.jpg" for pday, p, p_sol in articles
                  if not (p_sol or p == puzzle_dir or not 0 <= (sday - pday).days <= 9
                          or not lag_allowed(head, (sday - pday).days, pday))]
        fit = fits_anywhere(d / "grid.jpg", grid, window)
        if fit is None:
            continue
        mine, rivals = fit
        tried.append((mine, d))
        if mine >= PAIR_MIN and all(mine - r >= PAIR_MARGIN for r in rivals):
            return d, None
    if not tried:
        return None, "no solution article in the cache for it"
    return None, f"no solution grid matches its blocks (best {max(tried, key=lambda t: t[0])[0]:.2f})"


# ------------------------------------------------------------ the next page's printed solution

#: The pixels a cell is enlarged to before a solution zone is read: the grid images the reader was built on are
#: ~40 px a cell (fetch_trove's --grid-width 600 on a 15x15). tools/fetch_trove.py cuts a page's text zones at
#: ZONE_WIDTH (~220 px: ~16 px a cell); the first zone read (12-10, article 118181561, 15x15) gave 19 of 30 lights
#: at 3x (50 px), 12 at 2x. A zone_full.png (a bigger cut, ~30-40 px) is enlarged only as far as it needs.
ZONE_CELL = 40
#: "Yesterday's solution", "Yesterday's Australian cryptic": the Canberra Times from 1982 prints one under a grid in
#: the next day's crossword article; the words between "Yesterday's" and the noun are what names the puzzle.
#: The OCR may misread one letter of "yesterday" ("Yesierday's solution", 116373599).
_YESTERDAY = "|".join("yesterday"[:i] + "[a-z]" + "yesterday"[i + 1:] for i in range(len("yesterday")))
YESTERDAY_HEADING = re.compile(rf"(?:{_YESTERDAY}).?s\s+((?:[a-z]+\s+){{0,3}}?)(solutions?|cryptic|crossword|quick|puzzle)\b", re.I)
#: Words of such a heading that name no puzzle.
HEADING_PLAIN = {"solution", "solutions", "crossword", "puzzle", "the", "and"}
#: The days before an article the pairing looks back over: find_solution's own.
ZONE_WINDOW = 9
#: The version of the zone reader a ledger row's `zoneReader` records: bumped when a change to how a zone image is framed or
#: judged may turn a failed read into a filed one, so file_trove_puzzles.due_reason reads the failures again, once each
#: (2: zone_frame takes a grid cut taller than itself, a column's clue lines above it and its caption under it; 3: pairs.tsv
#: rows of a lag other than one are no pairs, and wide_zone looks through the full-scale images of the next two days' articles, the window of rivals being WIDE_WINDOW days either side;
#: 4: zone_lattice finds the cells of a grid printed inside a thick frame and a white gutter, or in small blocks with no rules between
#: the cells: the frame's outer rules (lattice(tight=True)) put them a part of a cell out, and a paper cut at BLOCK_PAPER misjudged the blocks;
#: 5: zone_frame no longer cuts a zone to a patch of ink that is not square, and a heading with one letter of "yesterday" misread is one).
ZONE_READER = 5


def zone_heading(ocr):
    """The words of an article's "Yesterday's ..." heading that name a puzzle (lowercase; () for a bare "Yesterday's
    solution"), or None when it prints none."""
    m = YESTERDAY_HEADING.search(re.sub(r"\s+", " ", ocr))
    if not m:
        return None
    words = (m.group(1) + " " + m.group(2)).lower().split()
    return tuple(w for w in words if w not in HEADING_PLAIN)


def zone_dirs(aid, cache=CACHE):
    """[where an article's solution grids at full scale are kept, where its clue zones are]: <cache's parent>/
    trove-solutions/<id> (fetch_trove's `solutions` output) first, then <cache>-clues/<id>."""
    cache = Path(cache)
    return [cache.parent / "trove-solutions" / str(aid), cache.parent / f"{cache.name}-clues" / str(aid)]


def listed_images(aid, cache=CACHE):
    """[the full-scale images article `aid`'s readable solution_full.json lists], in the first of zone_dirs that has
    one. The json is written last, so it is the whole of what was fetched (any other zone*_full.png is a rejected
    crop); its "images" are paths relative to its own dir, some "../<other id>/zone<N>_full.png" (the same crop
    shared): resolved, and left out unless the file stands inside that dir's root (trove-solutions, or the clue
    zones' dir)."""
    for where in zone_dirs(aid, cache):
        try:
            listed = json.loads((where / "solution_full.json").read_text()).get("images") or ()
        except (OSError, ValueError, AttributeError):
            continue
        root = where.parent.resolve()
        out = [(where / e).resolve() for e in listed if isinstance(e, str)]
        return [p for p in out if root in p.parents and p.is_file()]
    return []


def full_zone(aid, index, cache=CACHE):
    """The full-scale cut zone<index>_full.png of article `aid`'s zone `index` (listed_images), else None."""
    name = f"zone{index}_full.png"
    return next((p for p in listed_images(aid, cache) if p.name == name), None)


_PAIRS = {}


def pair_lag(cols):
    """The days between a pairs.tsv line's puzzle and its article (its "lag<N>" fourth field), 1 when it has none (the
    first lines of the file, written at a lag of one); None for a fourth field that is not a lag."""
    if len(cols) < 4 or not cols[3].strip():
        return 1
    m = re.fullmatch(r"lag(\d+)", cols[3].strip())
    return int(m.group(1)) if m else None


def solution_pairs(cache=CACHE):
    """{puzzle id: id of the article whose grid is its printed solution} from trove-solutions/pairs.tsv (tools/fetch_trove.py
    pairs each puzzle with the next day's article of its own series, English cryptic, Australian cryptic or Quick, and
    appends "<puzzle id>\t<article id>\t<date>\tlag<N>" a line, N days between the two; no fourth field is a lag of one).
    Read as data: a line without two tab-separated fields is skipped, a later line for a puzzle stands, a missing file is
    no pairs; re-read when the file grows or changes. A line of any lag is a pair (a field that is no lag is not): the
    article of a row is looked in alone, whatever the day count, the same block checks standing, so a host of a longer lag
    is tried once instead of never (12-11: 82 lag-two hosts were fetched and never read, the window search listing only
    hosts printing a "Yesterday's" heading). A puzzle with several lines keeps the nearest article, the later of equal lags."""
    path = Path(cache).parent / "trove-solutions" / "pairs.tsv"
    try:
        st = path.stat()
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        return {}
    if _PAIRS.get(path, (None,))[0] != stamp:
        pairs, lags = {}, {}
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                cols = line.split("\t")
                lag = pair_lag(cols)
                if len(cols) >= 2 and cols[0].strip() and cols[1].strip().isdigit() and lag is not None \
                        and lag <= lags.get(cols[0].strip(), lag):
                    pairs[cols[0].strip()] = cols[1].strip()
                    lags[cols[0].strip()] = lag
        except OSError:
            return {}
        _PAIRS[path] = (stamp, pairs)
    return _PAIRS[path][1]


def pair_seen(puzzle_id, cache=CACHE):
    """What a zone read of puzzle `puzzle_id` sees of its pair: "<article id> <when its images were fetched>", so a crop
    fetched again (replaced in place under its name) is a new one; "" with no pair, or one whose images are not fetched
    (no readable solution_full.json naming a fetch time). Kept until pairs.tsv changes: the fetch rewrites its line."""
    aid = solution_pairs(cache).get(puzzle_id)
    if not aid:
        return ""
    path = Path(cache).parent / "trove-solutions" / "pairs.tsv"
    key = (_PAIRS.get(path, (None,))[0], aid)
    if key not in _FETCHED:
        fetched = ""
        try:
            fetched = json.loads((zone_dirs(aid, cache)[0] / "solution_full.json").read_text()).get("fetched") or ""
        except (OSError, ValueError, AttributeError):
            pass
        for old in [k for k in _FETCHED if k[0] != key[0]]:
            del _FETCHED[old]
        _FETCHED[key] = f"{aid} {fetched}" if fetched else ""
    return _FETCHED[key]


def zone_hosts(puzzle_dir, day, cache=CACHE, articles=None):
    """[ids of the articles whose "Yesterday's ..." zones an unpaired puzzle of `day` is looked for in]: find_solution_zone's
    own window (a lag of 1..ZONE_WINDOW days), those printing such a heading."""
    articles = articles if articles is not None else _articles(cache)
    return sorted(d.name for sday, d, is_solution in articles
                  if not (is_solution or d == Path(puzzle_dir) or not 1 <= (sday - day).days <= ZONE_WINDOW)
                  and zone_heading_of(d) is not None)


def zone_heading_of(d):
    """zone_heading of article dir `d`'s OCR, None when it prints none or cannot be read."""
    try:
        return zone_heading((d / "ocr.txt").read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None


#: hosts_seen's answers: {article id: (when asked, what is seen)}, asked again after HOST_TTL s (the queue's plan asks of
#: every short unpaired puzzle each time it plans).
_HOST_SEEN = {}
HOST_TTL = 120


def host_seen(aid, cache=CACHE):
    """What of article `aid` a zone read sees: when its full-scale images were fetched (solution_full.json) and how many
    zone images are held (trove-solutions/<id> and the clue zones' dir), so a crop that arrives later is a change."""
    now = time.monotonic()
    got = _HOST_SEEN.get((str(cache), aid))
    if got and now - got[0] < HOST_TTL:
        return got[1]
    fetched = ""
    try:
        fetched = json.loads((zone_dirs(aid, cache)[0] / "solution_full.json").read_text()).get("fetched") or ""
    except (OSError, ValueError, AttributeError):
        pass
    held = 0
    for where in zone_dirs(aid, cache):
        try:
            held += sum(1 for e in os.scandir(where) if e.name.startswith("zone") and e.name.endswith(".png"))
        except OSError:
            pass
    seen = f"{aid}:{fetched}/{held}"
    _HOST_SEEN[(str(cache), aid)] = (now, seen)
    return seen


def hosts_seen(hosts, cache=CACHE):
    """host_seen of each of `hosts`, space-joined ("" for none): the ledger's `zoneHosts`."""
    return " ".join(host_seen(h, cache) for h in hosts)


def hosts_moved(seen, cache=CACHE):
    """Whether any host a read recorded (`seen`, hosts_seen's text) has other images now than it saw."""
    return bool(seen) and hosts_seen([e.split(":")[0] for e in seen.split()], cache) != seen


#: pair_seen's answers: {(pairs.tsv's stamp, article id): what is seen}.
_FETCHED = {}

#: The days either side of a puzzle's article that the full-scale solution images are looked through (wide_zone): the paper
#: prints the previous day's solution, but a pairing by series and lag has been a day or three out (12-10), and an image
#: matches the puzzle it is the solution of, whichever article holds it.
WIDE_WINDOW = 12
#: The lags (days from the puzzle to the host article) wide_zone takes an image at. Measured 12-10 on 595 listed images, 279
#: with one sure unrivalled match: 267 at a lag of 1 and 4 at 2 (Saturday puzzles in Monday's article, a Wednesday one in
#: Friday's: the letters of 710109 and 861119 answer their clues), but the 9 at -10, -1, 0 and 4 were a grid shape reused by
#: another day's puzzle (871123's 4 over a puzzle it already holds answers for), so a lag outside this is no match.
WIDE_LAGS = (1, 2)
#: Where wide_zone's hosts are listed from, how long that listing is kept and the answers of host_images: {str(cache): (when,
#: [article ids])}, {(str(cache), article id): (when, what the host's solution_full.json lists)}, and the hosts by day:
#: {str(cache): (the articles, the names, [(print day, dir)])}.
_WIDE_NAMES = {}
_WIDE_IMAGES = {}
_WIDE_DAYS = {}
_DAY_OF = {}


def host_images(aid, cache=CACHE):
    """(fetched, how many images) article `aid`'s readable solution_full.json lists, ("", 0) when it has none: the first of
    zone_dirs that holds the json, as listed_images, but a read of the json alone (no stat of an image), kept HOST_TTL s."""
    now = time.monotonic()
    got = _WIDE_IMAGES.get((str(cache), aid))
    if got and now - got[0] < HOST_TTL:
        return got[1]
    seen = ("", 0)
    for where in zone_dirs(aid, cache):
        try:
            j = json.loads((where / "solution_full.json").read_text())
            seen = (str(j.get("fetched") or ""), len([e for e in j.get("images") or () if isinstance(e, str)]))
            break
        except (OSError, ValueError, AttributeError):
            continue
    _WIDE_IMAGES[(str(cache), aid)] = (now, seen)
    return seen


def host_names(cache=CACHE):
    """The ids of the articles with a dir in trove-solutions (one listing of that dir, kept HOST_TTL s)."""
    now = time.monotonic()
    got = _WIDE_NAMES.get(str(cache))
    if got and now - got[0] < HOST_TTL:
        return got[1]
    try:
        names = set(os.listdir(Path(cache).parent / "trove-solutions"))
    except OSError:
        names = set()
    _WIDE_NAMES[str(cache)] = (now, names)
    return names


def wide_hosts(puzzle_dir, day, cache=CACHE, articles=None):
    """[(print day, article dir)] of the articles other than `puzzle_dir` printed WIDE_LAGS days after `day` that hold
    full-scale solution images (host_images), a lag of one first. Reads the dir listing
    of trove-solutions and one small json for each host in the window: nothing of the many articles that hold none."""
    articles = articles if articles is not None else _articles(cache)
    names = host_names(cache)
    if not names:
        return []
    got = _WIDE_DAYS.get(str(cache))
    if got is None or got[0] is not articles or got[1] is not names:
        got = _WIDE_DAYS[str(cache)] = (articles, names, sorted((sday, d) for sday, d, _ in articles if d.name in names))
    puzzle_dir = Path(puzzle_dir)
    near = [(sday, d) for sday, d in got[2]
            if d != puzzle_dir and (sday - day).days in WIDE_LAGS and host_images(d.name, cache)[1]]
    return sorted(near, key=lambda h: ((h[0] - day).days, h[1].name))


def wide_seen(puzzle_dir, day, cache=CACHE, articles=None):
    """What a read of the full-scale images of the articles WIDE_LAGS days after `day` sees, to tell later that one arrived or was
    fetched again: "<article id>:<when fetched>/<images>" of each wide_hosts host, space-joined; "-" for none."""
    return " ".join(f"{d.name}:{host_images(d.name, cache)[0]}/{host_images(d.name, cache)[1]}"
                    for _, d in sorted(wide_hosts(puzzle_dir, day, cache, articles), key=lambda h: h[1].name)) or "-"


def wide_moved(seen, aid, cache=CACHE, articles=None):
    """Whether the images WIDE_LAGS days after the print day of article `aid` are other than a read recorded (`seen`,
    wide_seen's text; "" for a read that recorded none, which stands, as does an article with no print day)."""
    if not seen:
        return False
    articles = articles if articles is not None else _articles(cache)
    got = _DAY_OF.get(str(cache))
    if got is None or got[0] is not articles:
        got = _DAY_OF[str(cache)] = (articles, {d.name: sday for sday, d, _ in articles})
    day = got[1].get(str(aid))
    return day is not None and wide_seen(Path(cache) / str(aid), day, cache, articles) != seen


def article_title(d):
    """The title of article dir `d`'s meta.json, "" when it cannot be read."""
    try:
        return json.loads((d / "meta.json").read_text()).get("title", "")
    except (OSError, ValueError):
        return ""


def zone_index(path):
    """N of a zone image path zone<N>.png or zone<N>_full.png."""
    return int(Path(path).stem[4:].split("_")[0])


def solution_zones(d, cache=CACHE):
    """([(zone image path, the heading's naming words)], how many such zones' images are not cached) of article
    dir `d`: its square zones other than the puzzle's own grid (the solution grid a crossword article prints under
    "Yesterday's solution"), cut by fetch_trove.fetch_zones into <cache>-clues/<id>/zone<N>.png (N the zone's place
    in meta.json), when the article prints such a heading; the full-scale cut (full_zone) stands in for the zone's image
    when it has one (and for a missing one). Square as fetch_trove.grid_zone takes a grid: 300 px wide, 3:4 to 4:3."""
    try:
        meta = json.loads((d / "meta.json").read_text())
        heading = zone_heading((d / "ocr.txt").read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return [], 0
    if heading is None:
        return [], 0
    where = zone_dirs(d.name, cache)[1]
    found, missing = [], 0
    for i, z in enumerate(meta.get("zones") or ()):
        if z == meta.get("grid") or z["w"] < 300 or not 0.75 <= z["w"] / z["h"] <= 1.33:
            continue
        small = where / f"zone{i}.png"
        got = full_zone(d.name, i, cache) or (small if small.exists() else None)
        if got:
            found.append((got, heading))
        else:
            missing += 1
    return found, missing


def zone_gray(path, n):
    """The zone image enlarged to ZONE_CELL px a cell of an n x n grid (never made smaller), cut to the grid's frame (its
    largest patch of ink, when that spans half the image each way: a cut with a margin, or a column rule beside the grid,
    has no frame of its own for lattice(tight=True) to find), as the gray array the readers take."""
    im = Image.open(path).convert("L")
    f = max(1.0, ZONE_CELL * n / im.width)
    if f > 1:
        im = im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS)
    gray = np.asarray(im)
    box = zone_frame(gray)
    if box:
        gray = gray[box[1]:box[3] + 1, box[0]:box[2] + 1]
    return gray


def zone_frame(gray):
    """(x0, y0, x1, y1) of the grid in a zone image, or None when none is found: the largest patch of ink that is square
    (0.85-1.18, as whole_ink takes a grid) and spans half the image's width. A zone cut taller than its grid holds the clue
    lines above it and the caption "Yesterday's solution" under it, and lattice(tight=True) would take the text's lines for
    the frame. A patch that is not square is no grid: a grid's ink may fall in two halves, each spanning half the image both
    ways (122424181's zone6), and the image is then read whole."""
    ink = gray < trove_grid.otsu(gray)
    for _, (x0, y0, x1, y1) in trove_grid.patches(ink)[:ZONE_PATCHES]:
        if 2 * (x1 - x0) >= gray.shape[1] and 0.85 <= (x1 - x0) / max(1, y1 - y0) <= 1.18:
            return x0, y0, x1, y1
    return None


#: How many of a zone image's largest ink patches zone_frame looks through for the grid.
ZONE_PATCHES = 6


_ZONE_RIVALS = {}


def zone_grid(image):
    """The grid read from the puzzle image file `image` (trove_grid.read_grid), once a process; None when unread
    or when the listed article has no such file."""
    if image not in _ZONE_RIVALS:
        _ZONE_RIVALS[image] = trove_grid.read_grid(image)[0] if Path(image).is_file() else None
    return _ZONE_RIVALS[image]


def cut_misses(paper, grid):
    """The fewest of `grid`'s cells on the wrong side of one cut of their open paper (`paper`: cell_paper's shares as an n x n
    array): blocks over it or lights under it. blocks_ranked asks for none (every block under every light); a small or grey
    block in a print with no rules between its cells has a share over a light's by a cell or two."""
    n = paper.shape[0]
    isb = np.array([[ch == "#" for ch in row[:n]] for row in grid[:n]]).ravel()
    if not isb.any() or isb.all():
        return isb.size
    by_paper = isb[np.argsort(paper.ravel(), kind="stable")]
    lights_below = np.concatenate([[0], np.cumsum(~by_paper)])
    blocks_above = by_paper.sum() - np.concatenate([[0], np.cumsum(by_paper)])
    return int((lights_below + blocks_above).min())


def paper_integral(gray, pitch):
    """The summed-area table of `gray`'s open paper (cell_paper's: Otsu's cut, patches narrower than a speck opened away, the
    speck a twelfth of the cell `pitch`), so the share of paper in a box is four lookups: lattice_papers, over the thousands of
    lattices fitted_lattice tries."""
    paper = (gray >= trove_grid.otsu(gray)).astype(np.uint8)
    paper = opened(paper, max(2, round(pitch / 12))).astype(np.float64)
    return np.pad(paper.cumsum(0).cumsum(1), ((1, 0), (1, 0)))


def lattice_papers(table, shape, n, lat):
    """cell_paper's shares as an n x n array on lattice `lat` (x0, y0, pitch_x, pitch_y), read off `table` (paper_integral of
    an image of `shape`); None when a cell lies off the image."""
    x0, y0, pw, ph = lat
    k = np.arange(n)
    xa, xb = (np.floor(x0 + (k + m) * pw).astype(int) for m in (0.15, 0.85))
    ya, yb = (np.floor(y0 + (k + m) * ph).astype(int) for m in (0.15, 0.85))
    if min(xa.min(), ya.min()) < 0 or xb.max() > shape[1] or yb.max() > shape[0] or (xb <= xa).any() or (yb <= ya).any():
        return None
    total = table[np.ix_(yb, xb)] - table[np.ix_(ya, xb)] - table[np.ix_(yb, xa)] + table[np.ix_(ya, xa)]
    return total / np.outer(yb - ya, xb - xa)


#: How far a zone's grid may stand in from the frame's outer rules (lattice(tight=True)), in cells, and the step of its pitch
#: (as a share of the outer span's): a thick frame and the white gutter inside it take up to a cell each side (12-11: in 124 of
#: 230 Canberra zones, a frame 10-12 px and a gutter 10-25 px beside 35 px cells put the outer lattice a half cell out), so the
#: cells' pitch is between (n - 2) / n of the outer span's and all of it. Each axis is fitted ZONE_LATTICE_ROUNDS times in turn.
ZONE_INSET, ZONE_PITCH_STEP, ZONE_LATTICE_ROUNDS = 1.0, 0.01, 3


def fitted_lattice(gray, grid, start):
    """The lattice (x0, y0, pitch_x, pitch_y) near `start` (the frame's outer rules) at which `grid`'s blocks and lights part
    furthest in open paper in the zone image `gray`: the fewest cells on the wrong side of one cut (cut_misses), then the widest
    gap between the blocks' and the lights' mean paper (swept_lattice). None when no lattice has every cell on the image."""
    n = len(grid)
    isb = np.array([[ch == "#" for ch in row[:n]] for row in grid[:n]])
    table = paper_integral(gray, min(start[2], start[3]))

    def score(lat):
        paper = lattice_papers(table, gray.shape, n, lat)
        return None if paper is None else (-cut_misses(paper, grid), float(paper[~isb].mean() - paper[isb].mean()))
    got = swept_lattice(score, start, n)
    return got and got[1]


def swept_lattice(score, start, n):
    """(the best score, its lattice) of the n x n lattices near `start` that `score` (a lattice's, greater the better; None for one
    that is not all on the image) rates highest, None when `start` itself has no score. Each axis in turn: its first rule
    from the outer rule to ZONE_INSET cells in, its pitch from (n - 2) / n of the outer span's to all of it."""
    best, lat = score(start), list(start)
    if best is None:
        return None
    for _ in range(ZONE_LATTICE_ROUNDS):
        for at, pitch in ((0, 2), (1, 3)):
            moved = list(lat)
            for ratio in np.arange((n - 2) / n, 1 + ZONE_PITCH_STEP / 2, ZONE_PITCH_STEP):
                for inset in np.arange(0, ZONE_INSET + 0.015, 0.03):
                    cand = list(lat)
                    cand[pitch] = start[pitch] * ratio
                    cand[at] = start[at] + inset * start[pitch]
                    got = score(cand)
                    if got is not None and got > best:
                        best, moved = got, cand
            lat = moved
    return best, tuple(lat)


def zone_sure(gray, grid, lat, agreement):
    """Whether lattice `lat` of the zone image `gray` is surely `grid`'s: blocks_sure, or its blocks and lights part but for
    BLURRED_MISS cells on one cut of their paper (cut_misses). A print whose blocks are small or ragged, or whose letters are
    fat, has paper in a block over a light's at BLOCK_PAPER's cut though the two sets part but for a cell or two."""
    if blocks_sure(gray, grid, lat, agreement):
        return True
    n = len(grid)
    paper = cell_paper(gray, lat, n)
    return None not in paper.values() and cut_misses(
        np.array([[paper[(r, c)] for c in range(n)] for r in range(n)]), grid) <= BLURRED_MISS


_ZONE_LATTICES = {}


def zone_lattice(gray, grid):
    """(lattice, its block agreement, whether it is surely `grid`'s: zone_sure) in the framed zone image `gray`: the frame's
    outer rules (lattice(tight=True)) when they are sure, else the fitted lattice (fitted_lattice) when that is, else
    whichever of the two agrees better. Kept for the last 64 images asked: one process reads one zone against a handful of
    grids. ValueError when the image has no frame."""
    key = (hashlib.sha1(gray.tobytes()).digest(), tuple(grid))
    if key not in _ZONE_LATTICES:
        if len(_ZONE_LATTICES) > 64:
            _ZONE_LATTICES.clear()
        outer = lattice(gray, len(grid), tight=True)
        got = [(outer, block_agreement(gray, grid, outer))]
        sure = zone_sure(gray, grid, outer, got[0][1])
        if not sure:
            fit = fitted_lattice(gray, grid, outer)
            if fit is not None:
                got.append((fit, block_agreement(gray, grid, fit)))
                if zone_sure(gray, grid, fit, got[1][1]):
                    sure, got = True, got[1:]
        _ZONE_LATTICES[key] = (*(got[0] if sure else max(got, key=lambda g: g[1])), sure)
    return _ZONE_LATTICES[key]


def zone_fits(gray, grid, rivals):
    """((block agreement of the framed solution image `gray` with `grid`, whether the lattice is surely `grid`'s
    (zone_sure), [(the same pair for each rival image's grid)])), or None when no frame is found. The lattice is
    zone_lattice's: between the frame's outer rules, or where a thick frame and its gutter leave the cells. The
    agreement alone is 0.98-1.0 for the right grid of a light print, but a heavy print inks letters in a score of
    lights, which read as blocks (12-10: 1988 and 1985 prints, agreement 0.81 and 0.95, every held block found):
    blocks_sure is the rule the reader already holds for that. `rivals` are image files of the other puzzles
    printed in the window; a rival's grid is read once a process."""
    def fit(g):
        try:
            _, got, sure = zone_lattice(gray, g)
            return got, sure
        except ValueError:
            return None
    mine = fit(grid)
    if mine is None:
        return None
    rival = []
    for image in rivals:
        g = zone_grid(image)
        if g and len(g) == len(grid) and g != list(grid):
            got = fit(g)
            if got is not None:
                rival.append(got)
    return mine, rival


#: A light of a solution grid holds a letter, so its paper share is under this; an unfilled grid's lights hold at most a clue
#: number's corner (measured 12-10: filled grids' lights 0.35-0.83 at the median, blank puzzle grids' 0.95-1.0).
FILLED_PAPER = 0.9


def zone_filled(gray, grid):
    """Whether the framed solution image `gray` has letters in `grid`'s lights: over half of them hold ink (an unfilled
    grid, listed by mistake, is the puzzle again: it yields no answers, not guesses)."""
    try:
        paper = cell_paper(gray, zone_lattice(gray, grid)[0], len(grid))
    except ValueError:
        return False
    lights = [p for (r, c), p in paper.items() if grid[r][c] != "#" and p is not None]
    return bool(lights) and sum(p < FILLED_PAPER for p in lights) * 2 > len(lights)


def zone_names(heading, title):
    """Whether article title `title` holds every word the heading names ("australian cryptic" names an
    "Australian cryptic 1368"; a bare "solution" names any)."""
    low = title.lower()
    return all(w in low for w in heading)


def zone_window(articles, puzzle_dir, grid, day, sday):
    """([grid image files of the puzzles whose solution a zone printed in the article of day `sday` might be, instead of
    puzzle `puzzle_dir`'s of day `day`], whether the zone cannot be told to be its by its grid: another puzzle has the very
    grid). The host prints "Yesterday's solution": a puzzle printed the day before it, so when that is `day` (a lag of one)
    only the puzzles of `day` are rivals (zone_fits asks whether one fits as surely), and one of them with the same grid
    (the other series, on its own day) leaves the zone anybody's of the two. At a longer lag the paper printed another day's
    solution than `puzzle_dir`'s, the one of the day before the host, if the grid were not the puzzle's; the paper repeats
    a grid shape over days (canberra-841129 of 11-29 took the grid of the 12-06 article, the solution of the 12-05
    puzzle: answers that fit none of its clues; 8 more filed so, 12-10), so any puzzle in the window with the same grid, the host's own day's among them,
    leaves it unsettled, and one with another grid that fits as surely is a rival, as before."""
    window = [(pday, p / "grid.jpg") for pday, p, p_sol in articles
              if not (p_sol or p == puzzle_dir or not 0 <= (sday - pday).days <= ZONE_WINDOW)]
    twins = [pday for pday, image in window if zone_grid(image) == list(grid)]
    if (sday - day).days == 1:
        return [image for pday, image in window if pday == day], day in twins
    return [image for _, image in window], bool(twins)


def wide_window(articles, puzzle_dir, grid, sday):
    """([grid image files of the puzzles an image of the article of day `sday` might be the solution of instead of puzzle
    `puzzle_dir`'s: every other puzzle article within WIDE_WINDOW days either side], whether one of them has the very grid
    `grid`). No day is taken for the puzzle the image is the solution of, so unlike zone_window's lag of one any puzzle of
    the grid's shape in the window leaves the image unsettled, and one of another grid that fits as surely is a rival."""
    window = [p / "grid.jpg" for pday, p, p_sol in articles
              if not (p_sol or p == puzzle_dir or abs((sday - pday).days) > WIDE_WINDOW)]
    return window, any(zone_grid(image) == list(grid) for image in window)


def wide_zone(puzzle_dir, grid, day, title, cache=CACHE, articles=None):
    """((image path, host article dir) or None, how many images fit the blocks but have a twin grid in the window, the best
    block agreement tried) of the full-scale images (listed_images) of the articles WIDE_LAGS days after `day` (wide_hosts): for
    when the article pairs.tsv gives, or the next days' articles, give no sure match. An image is puzzle `puzzle_dir`'s only
    when its blocks are surely the grid's (zone_fits: blocks_sure) and it holds letters (zone_filled), no other puzzle in
    the window around its article has the very grid, and none of another grid fits as surely (wide_window): the blocks
    alone must tell the puzzles apart, else it is refused. A host's heading ("Yesterday's Australian cryptic") must name
    the puzzle's series, as in find_solution_zone."""
    articles = articles if articles is not None else _articles(cache)
    shared, best = 0, 0.0
    for sday, d in wide_hosts(puzzle_dir, day, cache, articles):
        heading = zone_heading_of(d)
        if heading and not zone_names(heading, title):
            continue
        for path in listed_images(d.name, cache):
            gray = zone_gray(path, len(grid))
            fit = zone_fits(gray, grid, [])
            if fit is None:
                continue
            best = max(best, fit[0][0])
            if not fit[0][1] or not zone_filled(gray, grid):
                continue
            window, twin = wide_window(articles, puzzle_dir, grid, sday)
            if twin:
                shared += 1
                continue
            if not any(sure for _, sure in zone_fits(gray, grid, window)[1]):
                return (path, d), shared, best
    return None, shared, best


def pair_hosts(pair, puzzle_dir, day, articles):
    """The ids of the articles a paired puzzle's zone is looked for in: its pairs.tsv article `pair`, and, where that article is
    printed two or more days after `day`, the articles printed the day after (the paper's "Yesterday's solution" is the day
    before's: a pair row of a longer lag points at an article printing another day's, 273 of 1,224 pair articles are shared by
    several puzzles). Every check a zone must pass stands for each of them (find_solution_zone)."""
    puzzle_dir = Path(puzzle_dir) if puzzle_dir else None
    pair_day = next((sday for sday, d, _ in articles if d.name == pair), None)
    out = {pair}
    if pair_day is not None and (pair_day - day).days >= 2:
        out |= {d.name for sday, d, is_solution in articles if not is_solution and d != puzzle_dir and (sday - day).days == 1}
    return out


def pair_zones(d, cache=CACHE):
    """([(image path, the heading's naming words)], how many zone images are not cached) of article dir `d` looked in for a
    paired puzzle: the full-scale images its readable solution_full.json lists (listed_images), else its square zones
    (solution_zones: only the small trove-clues cuts of a "Yesterday's solution" heading are held for 24 of the 187 recheck's Canberra pages)."""
    listed = listed_images(d.name, cache)
    if listed:
        return [(p, ()) for p in listed], 0
    return solution_zones(d, cache)


def pair_widened(puzzle_id, day, cache=CACHE, articles=None):
    """Whether a zone read of paired puzzle `puzzle_id` of day `day` looks at images (pair_hosts, pair_zones) that its read before
    pair_hosts looked at none of: the pair article's own square zones with no listed images, or the day-after articles' images
    where the pair is two or more days on. Cached files only (meta.json, ocr.txt, solution_full.json), no image decoded."""
    pair = solution_pairs(cache).get(puzzle_id)
    if not pair:
        return False
    articles = articles if articles is not None else _articles(cache)
    here = {d.name: d for _, d, _ in articles}
    return any(name in here and (name != pair or not listed_images(name, cache)) and pair_zones(here[name], cache)[0]
               for name in pair_hosts(pair, None, day, articles))


def pair_widened_row(puzzle_id, aid, cache=CACHE, articles=None):
    """pair_widened of the puzzle `puzzle_id` of article `aid` (its print day found as wide_moved finds it); False for an article
    with no print day."""
    articles = articles if articles is not None else _articles(cache)
    got = _DAY_OF.get(str(cache))
    if got is None or got[0] is not articles:
        got = _DAY_OF[str(cache)] = (articles, {d.name: sday for sday, d, _ in articles})
    day = got[1].get(str(aid))
    return day is not None and pair_widened(puzzle_id, day, cache, articles)


def find_solution_zone(puzzle_dir, grid, day, cache=CACHE, articles=None, puzzle_id=None):
    """((zone image path, host article dir), None, missing) for a puzzle article whose solution is a grid printed in
    a later crossword article (solution_zones) whose framed lattice is surely its blocks' (zone_fits: blocks_sure) while no other
    puzzle printed in the host's window is (a Solution article's pairing, find_solution, asks PAIR_MIN and PAIR_MARGIN of loose fits)
    and no other puzzle has its very grid where that leaves the zone unsettled (zone_window); else
    (None, why, how many zone images the hosts in the window lack). A puzzle with a row in pairs.tsv (solution_pairs,
    `puzzle_id`) is looked for in that article, at whatever lag (and, at a lag of two or more, in the day after's articles: pair_hosts), its listed
    images (else its square zones: pair_zones) the zones; the same
    checks (blocks_sure, filled, no rival as sure) stand. Else the search above. When neither gives a sure match (or the
    puzzle has no pair and no zone of the next days' articles is cached), the full-scale images of every article within
    WIDE_LAGS days after it are tried (wide_zone), its rivals those within WIDE_WINDOW days of the host, under the strictest rival rule."""
    articles = articles if articles is not None else _articles(cache)
    pair = solution_pairs(cache).get(puzzle_id) if puzzle_id else None
    puzzle_dir = Path(puzzle_dir)
    title = article_title(puzzle_dir)
    tried, missing, shared = [], 0, 0
    hosts = pair_hosts(pair, puzzle_dir, day, articles) if pair else ()
    for sday, d, is_solution in sorted(articles, key=lambda a: a[0]):
        lag = (sday - day).days
        if pair:
            if is_solution or d.name not in hosts:
                continue
            zones, lacking = pair_zones(d, cache)
        else:
            if is_solution or d == puzzle_dir or not 1 <= lag <= ZONE_WINDOW:
                continue
            zones, lacking = solution_zones(d, cache)
        missing += lacking
        for path, heading in zones:
            if not zone_names(heading, title):
                continue
            gray = zone_gray(path, len(grid))
            fit = zone_fits(gray, grid, [])
            if fit is None:
                continue
            tried.append(fit[0][0])
            if not fit[0][1] or not zone_filled(gray, grid):
                continue
            window, twin = zone_window(articles, puzzle_dir, grid, day, sday)
            if twin:
                shared += 1
                continue
            mine, rivals = zone_fits(gray, grid, window)
            if not any(sure for _, sure in rivals):
                return (path, d), None, missing
    wide, wide_shared, wide_best = wide_zone(puzzle_dir, grid, day, title, cache, articles)
    if wide:
        return wide, None, missing
    shared += wide_shared
    if wide_best:
        tried.append(wide_best)
    if not tried:
        return None, (f"its paired article {pair} holds no listed solution image" if pair
                      else "no solution zone in the cache for it"), missing
    if shared:
        return None, f"a solution zone fits its blocks, but another puzzle in the window has its grid ({shared} zone(s))", missing
    return None, f"no solution zone matches its blocks (best {max(tried):.2f})", missing


def read_zone_answers(path, grid):
    """(accepted {(number, direction): word}, stats) of the solution zone image at `path`, read at ZONE_CELL px a cell on
    the framed lattice (read_answers' `tight`), the lattice zone_lattice found one more framing (`framing`): on the desktop when
    tools/ocr_remote.py can (one of older code refuses the keyword, so it is read here), else here in a local_slot():
    read_answers_anywhere's route."""
    import io
    import ocr_remote
    buf = io.BytesIO()
    gray = zone_gray(path, len(grid))
    Image.fromarray(gray).save(buf, format="PNG")
    data = buf.getvalue()
    framing = [float(v) for v in zone_lattice(gray, grid)[0]]
    corpus = "\n".join(sorted(corpus_words()))
    key = hashlib.sha1(corpus.encode()).hexdigest()
    rows = ["".join(r) for r in grid]
    got = ocr_remote.call("solution_answers", rows, key, data=data, tight=True, framing=framing)
    if got is not None and got[0].get("need"):
        got = ocr_remote.call("solution_answers", rows, key, corpus, data=data, tight=True, framing=framing)
    if got is None or "accepted" not in got[0]:
        with ocr_remote.local_slot():
            why = available()
            if why:
                raise RuntimeError(why)
            return read_answers(io.BytesIO(data), grid, tight=True, framing=framing)
    found, stats = got[0]["accepted"], got[0]["stats"]
    return {(n, d): a for n, d, a in found}, stats


def answers_for(puzzle_dir, grid, day, cache=CACHE, articles=None, puzzle_id=None):
    """({"<n>-<direction>": answer}, info) for a puzzle article: the accepted
    reads of its paired solution grid. Empty when anything is missing."""
    why = installed()
    if why:
        return {}, {"ocr": why}
    sol, why = find_solution(Path(puzzle_dir), grid, day, cache, articles)
    if sol is None:
        # No Solution article: from 1982 the paper prints the solution as a grid in the next crossword article.
        zone, zwhy, missing = find_solution_zone(Path(puzzle_dir), grid, day, cache, articles, puzzle_id)
        pair = {"zonePair": pair_seen(puzzle_id, cache)} if puzzle_id else {}
        if zone is None:
            hosts = {} if pair.get("zonePair") else {"zoneHosts": hosts_seen(zone_hosts(puzzle_dir, day, cache, articles), cache)}
            return {}, {"ocr": why, "zone": zwhy, **pair, **{k: v for k, v in hosts.items() if v},
                        "zoneWide": wide_seen(puzzle_dir, day, cache, articles),
                        **({"zoneMissing": missing} if missing else {})}
        accepted, stats = read_zone_answers(zone[0], grid)
        return ({f"{n}-{d}": a for (n, d), a in accepted.items()},
                {"ocr": f"solution zone of article {zone[1].name}", "zoneHost": zone[1].name, "zoneImage": str(zone[0]), **pair, **stats})
    accepted, stats = read_answers_anywhere(sol / "grid.jpg", grid)
    return ({f"{n}-{d}": a for (n, d), a in accepted.items()},
            {"ocr": f"solution article {sol.name}", **stats})


def installed():
    """None when the recogniser's packages are here, else why not: available()
    without loading the models (the desktop may read the answers)."""
    import importlib.util
    for name in ("onnxruntime", "rapidocr_onnxruntime"):
        if importlib.util.find_spec(name) is None:
            return f"rapidocr-onnxruntime is not installed (No module named '{name}')"
    return None


def read_answers_anywhere(image, grid):
    """read_answers(image, grid) run on the desktop when tools/ocr_remote.py can
    (the models' sessions and the cells' reads cost this host 300 MB and
    ~10 s of CPU an article; the same code and models read the same
    answers), else here in a local_slot()."""
    import ocr_remote
    data = Path(image).read_bytes()
    corpus = "\n".join(sorted(corpus_words()))
    key = hashlib.sha1(corpus.encode()).hexdigest()
    rows = ["".join(r) for r in grid]
    got = ocr_remote.call("solution_answers", rows, key, data=data)
    if got is not None and got[0].get("need"):
        got = ocr_remote.call("solution_answers", rows, key, corpus, data=data)
    if got is None or "accepted" not in got[0]:
        with ocr_remote.local_slot():
            why = available()
            if why:
                raise RuntimeError(why)
            return read_answers(image, grid)
    found, stats = got[0]["accepted"], got[0]["stats"]
    return {(n, d): a for n, d, a in found}, stats


#: The corpus_words() set the desktop's process holds, and its key.
_REMOTE_CORPUS = None


def answers_there(data, grid, key, corpus=None, tight=False, framing=None):
    """({"accepted": [[number, direction, word]], "stats"}, b"") of
    read_answers(the image in `data`, grid) run on the desktop (CALLS), where
    there is no git checkout of the corpus: the client's corpus_words()
    (`corpus`, its words a line each, sent once a process, then held by its
    sha1 `key`) stands in. {"need": True} when this process holds none."""
    global _REMOTE_CORPUS
    import io
    if corpus is not None:
        _CORPUS[str(CORPUS_ROOT)] = frozenset(corpus.split())
        _REMOTE_CORPUS = key
    if _REMOTE_CORPUS != key:
        return {"need": True}, b""
    accepted, stats = read_answers(io.BytesIO(data), grid, tight=tight, framing=framing)
    return {"accepted": [[n, d, a] for (n, d), a in accepted.items()], "stats": stats}, b""


# ------------------------------------------------------------ the corpus

def fill(puzzle, answers):
    """Write the accepted answers into a puzzle's empty entries; returns how many."""
    done = 0
    for e in puzzle["entries"]:
        a = answers.get(f"{e['number']}-{e['direction']}")
        if a and not e.get("solution") and len(a) == e["length"]:
            e["solution"] = a
            done += 1
    return done


def puzzle_grid(puzzle):
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    g = [["#"] * cols for _ in range(rows)]
    for e in puzzle["entries"]:
        x, y = e["position"]["x"], e["position"]["y"]
        for _ in range(e["length"]):
            g[y][x] = "."
            x, y = x + (e["direction"] == "across"), y + (e["direction"] == "down")
    return ["".join(r) for r in g]


def fill_corpus(cache=CACHE, write=True, ledger=None):
    """Fill the held canberra puzzles' empty answers from their solution grids.
    The ledger (<cache>/ocr_answers.jsonl) names the solution article each
    puzzle was read from, so a puzzle is read once; one still unpaired is
    tried again, since its solution may arrive with a later fetch."""
    import puzzle_integrity  # it imports the write path, so not at the top
    from puzzle_write import write_puzzle_file
    from puzzle_io import read_puzzle_file
    ledger = Path(ledger or cache / "ocr_answers.jsonl")
    done = {}
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            row = json.loads(line)
            done[row["id"]] = row
    articles = _articles(cache)
    total = 0
    for path in puzzle_paths.puzzle_files("canberra"):
        p = read_puzzle_file(path)
        if p["id"] in done or all(e.get("solution") for e in p["entries"]):
            continue
        aid = p["source"]["url"].rstrip("/").split("/")[-1]
        day = datetime.date.fromisoformat(p["date"])
        answers, info = answers_for(cache / aid, puzzle_grid(p), day, cache, articles, p["id"])
        n = fill(p, answers)
        print(f"{p['id']}: {n} answers read; {json.dumps(info)}")
        if write:
            if n:
                try:
                    write_puzzle_file(path, p)
                except puzzle_integrity.RefusedWrite as e:
                    print(f"{p['id']}: skipped, {e}")
                    continue
            if info.get("ocr", "").startswith(("solution article", "solution zone")):
                done[p["id"]] = {"id": p["id"], "filled": n, **info}
        total += n
    if write:
        ledger.write_text("".join(json.dumps(r) + "\n" for r in done.values()))
    print(f"{total} answers read off solution grids")
    return total


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=CACHE)
    ap.add_argument("--show", metavar="ID", help="a puzzle article: print its accepted reads")
    ap.add_argument("--fill", action="store_true", help="fill the canberra files' empty answers")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.show:
        d = a.cache / a.show
        g, why = trove_grid.read_grid(d / "grid.jpg")
        if not g:
            print(f"cannot read the puzzle grid: {why}")
            return 1
        day = _day((d / "ocr.txt").read_text(encoding="utf-8", errors="replace").splitlines()[0])
        answers, info = answers_for(d, g, day, a.cache)
        print(json.dumps(info))
        for k, v in answers.items():
            print(f"  {k}: {v}")
        return 0
    if a.fill:
        fill_corpus(a.cache, write=not a.dry_run)
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
