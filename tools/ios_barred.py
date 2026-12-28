#!/usr/bin/env python3
"""The Independent on Sunday's Beelzebub grid: a 12x12 barred prize puzzle (no blocks) the blocked-grid reader
(trove_grid) cannot read, its SIZES having no 12 and its cells walled by thin rules all round ("the white cells span
12 rows and 12 columns", ~325 pages of 1990-2000 refused "no reading parses").

    python3 tools/ios_barred.py CROP.png [...]     # print each grid's rows

read_grid(path) reads the crop round the grid (as file_archive_org_puzzles cuts it) with listener_grid's rules, bars
and thickness: rows in the puzzle format ("r" a bar right of the cell, "b" below, "+" both, "." neither), or (None,
why). The grid is accepted when it is 12x12 with no block and its bars lie 180-degree symmetric (BAR_SYMMETRY of
them, as Beelzebub sets them: 11-13 page 1996-03-10 reads 0.95), the two checks standing for a second reader: a
stray rule read for a bar has no mirror.

The bars are then set as pairs. Beelzebub's are 180-degree symmetric, so a cell side and its mirror are one bar,
read from both: a side thick and its mirror thin (a stray rule, a number's ink beside the rule: 1996-03-10 read 5
such, its 3-letter downs at 29-33 numbered ahead of the lists' 29-32 across) is no bar. A pair thick on both sides
is a bar, thin on both none; the few between (UNSURE) are decided by the clue lists when read_grid is given
`wanted` (fit_rows): the bar set whose lights lie on the listed clue numbers and lengths, mirror pairs flipped one
at a time while that agrees better.
"""
import sys

import numpy as np
from PIL import Image

import listener_grid as lg
import reconstruct_grid as rg

#: Cells a side of the Beelzebub grid.
CELLS = 12
#: The share of the bars (and their mirrors) that lie 180-degree symmetric for the grid to stand.
BAR_SYMMETRY = 0.8
#: Under BAR_SYMMETRY the grid still stands from this share of raw symmetry, its mirror-paired bars (fit_rows) symmetric
#: and lighting PAIRED_LIGHTS lights (11-14 census: 29 pages read 0.63-0.80 raw, 30-38 lights paired, 27-36 clues listed).
PAIRED_SYMMETRY = 0.6
PAIRED_LIGHTS = (28, 40)
#: A cell side is a bar at this many times the grid's thin rule (listener_grid.BAR_RATIO), and unsure between
#: UNSURE_LOW (no side of its pair that thick) and UNSURE_HIGH (both sides at least that thick: a bar sure).
UNSURE_LOW, UNSURE_HIGH = 1.25, 2.5
#: A listed clue's light that lies on the grid with another length is worth this share of one that fits, and a
#: light no clue is listed for costs this much (the lists may be short a clue, never many).
LENGTH_OFF, UNLISTED = 0.3, 0.5


def sides_of(rows):
    """{(r, c, "r"|"b")} of the bars the puzzle-format `rows` hold."""
    return {(r, c, s) for r, row in enumerate(rows) for c, ch in enumerate(row)
            for s in "rb" if ch == "+" or ch == s}


def mirror_of(side, n=CELLS):
    """The side 180 degrees round the grid from `side` (r, c, "r"|"b")."""
    r, c, s = side
    return (n - 1 - r, n - 2 - c, s) if s == "r" else (n - 2 - r, n - 1 - c, s)


def symmetry(rows):
    """The share of the bars of `rows` (their mirrors too) that lie 180-degree symmetric, 1.0 for a grid with none."""
    n = len(rows)
    sides = sides_of(rows)
    mirror = {mirror_of(s, n) for s in sides}
    both = sides | mirror
    return len(sides & mirror) / len(both) if both else 1.0


def rows_of(bars, n=CELLS):
    """Puzzle-format rows of the cell sides `bars`."""
    out = []
    for r in range(n):
        row = ""
        for c in range(n):
            right, below = (r, c, "r") in bars, (r, c, "b") in bars
            row += "+" if right and below else "r" if right else "b" if below else "."
        out.append(row)
    return out


def pair_ratios(found):
    """{the first of a side and its mirror: (the thinner's, the thicker's)} widths in thin rules, from a
    listener_grid grid `found`."""
    thin = max(found["thin"], 1.0)
    ratio = {k: v / thin for k, v in found["sides"].items()}
    out = {}
    for k, v in ratio.items():
        m = mirror_of(k)
        out[min(k, m)] = tuple(sorted((v, ratio.get(m, 0.0))))
    return out


def wanted_of(parsed):
    """[(numbers, direction, length or None)] of the clues of a parsed list ({"across": [...], "down": [...]},
    file_archive_org_puzzles.parse): a clue whose number reads one of several ways has them all, a linked clue
    (several numbers) is left out, a length is its one count's letters (None for no count or two readings)."""
    out = []
    for direction, clues in (parsed or {}).items():
        for c in clues:
            tokens = c.get("tokens") or []
            if len(tokens) != 1 or not tokens[0]:
                continue
            counts = {sum(int(x) for x in "".join(ch if ch.isdigit() else " " for ch in e).split()) for e in c.get("enums") or ()}
            out.append((frozenset(tokens[0]), direction, counts.pop() if len(counts) == 1 else None))
    return out


def agreement(rows, wanted):
    """How well the lights of `rows` lie on the listed clues `wanted` (wanted_of): a light of a listed clue's
    number and direction scores 1 at its length, LENGTH_OFF at another, one no clue is listed for costs UNLISTED."""
    lengths = {light: len(cells) for light, cells in rg.light_cells(rows).items()}
    score = 0.0
    listed = set()
    for numbers, direction, length in wanted:
        own = [(n, direction) for n in numbers]
        listed.update(own)
        got = [lengths[light] for light in own if light in lengths]
        if got:
            score += 1.0 if length is None or length in got else LENGTH_OFF
    for light in lengths:
        if light not in listed:
            score -= UNLISTED
    return score


def cut_clue(rows, side, wanted):
    """(length the clue lists, the lengths of the two pieces a bar at `side` (r, c, "r"|"b") would cut the light to, the
    light's length) for the light of puzzle-format `rows` that runs across `side`, or None when no listed clue of one count
    stands on it."""
    r, c, s = side
    direction = "across" if s == "r" else "down"
    two = {(r, c), (r, c + 1)} if s == "r" else {(r, c), (r + 1, c)}
    for (n, d), cells in rg.light_cells(rows).items():
        if d == direction and two <= set(cells):
            for numbers, dd, length in wanted:
                if dd == d and n in numbers and length is not None:
                    k = cells.index((r, c)) + 1
                    return length, (k, len(cells) - k), len(cells)
    return None


def confirmed_bars(found, bars, wanted, lay, best):
    """`bars` (mirror-pair keys) with each thin pair added whose two sides are both counted by the print: the 180-degree
    mirror of a bar is one more bar, so a pair not drawn (a rule printed thin one side or both: 865's 13 across, 135's 14 and
    31 across) is a bar when the clue listed at each of its two sides names exactly the length of one of the two pieces the bar
    would cut its light to (the light running on past it otherwise) and the lights lie on the lists better with it (agreement). One misread count
    (a "(0)" for 10, a neighbour's number) is no such pair: its mirror clue does not say the same."""
    n = len(found["rows"])
    ratios = pair_ratios(found)
    while True:
        rows = lay(bars)
        added = []
        for r in range(n):
            for c in range(n):
                for s in "rb":
                    p = (r, c, s)
                    m = mirror_of(p, n)
                    if p >= m or min(p, m) in bars or not (0 <= m[0] < n and 0 <= m[1] < n) \
                            or (s == "r" and c + 1 >= n) or (s == "b" and r + 1 >= n) \
                            or (s == "r" and m[1] + 1 >= n) or (s == "b" and m[0] + 1 >= n):
                        continue
                    cuts = [cut_clue(rows, side, wanted) for side in (p, m)]
                    if all(x and x[0] != x[2] and x[0] in x[1] and x[0] > 1 for x in cuts):
                        added.append((sum(ratios.get(p, (0.0, 0.0))), p))
        # Where the print fits more than one cut (14 across's 6 of 7 cells: after its 6th cell or its 1st), the pair whose
        # rules read thickest is the bar.
        for _, p in sorted(added, reverse=True):
            score = agreement(lay(bars | {p}), wanted)
            if score > best + 1e-9:
                bars, best = bars | {p}, score
                break
        else:
            return bars


def fit_rows(found, wanted=None):
    """The rows of listener_grid grid `found` with its bars set as mirror pairs (module docstring); with
    `wanted` the unsure pairs flipped where the lights agree better with the listed clues."""
    pairs = pair_ratios(found)
    bars = {p for p, (low, _) in pairs.items() if low >= lg.BAR_RATIO}
    if wanted:
        unsure = [p for p, (low, high) in pairs.items() if high >= UNSURE_LOW and low < UNSURE_HIGH]
        n = len(found["rows"])

        def lay(chosen):
            return rows_of({s for p in chosen for s in (p, mirror_of(p, n))}, n)

        best = agreement(lay(bars), wanted)
        while unsure:
            tries = [(agreement(lay(bars ^ {p}), wanted), -abs(sum(pairs[p]) / 2 - lg.BAR_RATIO), p) for p in unsure]
            score, _, p = max(tries)
            if score <= best + 1e-9:
                break
            bars ^= {p}
            best = score
        bars = confirmed_bars(found, bars, wanted, lay, best)
    n = len(found["rows"])
    return rows_of({s for p in bars for s in (p, mirror_of(p, n))}, n)


#: A frame this far from square (long side over short) is no grid of Beelzebub's; one under EVEN_SMALLEST px a side is a thumbnail.
EVEN_SQUARE = 1.15
EVEN_SMALLEST = 240


def evened(gray, g):
    """listener_grid grid `g` re-read on an even 12x12 lattice over its outer frame (the lattice's, else its box), or
    None when the frame is no square of a grid's size. 11-15 census: 38 of 40 Independent on Sunday crops of 1990-2004
    whose rules listener_grid counted 11x12, 12x11, 8x12 or not at all read so, their bars 0.8+ symmetric."""
    if g.get("lattice"):
        ys, xs = g["lattice"]
        y0, y1, x0, x1 = (int(round(v)) for v in (ys[0], ys[-1], xs[0], xs[-1]))  # lattice edges may be floats
    else:
        x0, y0, x1, y1 = (int(round(v)) for v in g["box"])
    h, w = y1 - y0, x1 - x0
    if min(h, w) < EVEN_SMALLEST or max(h, w) > EVEN_SQUARE * min(h, w):
        return None
    ink = gray < max(lg.trove_grid.otsu(gray), 1)
    sub = ink[y0:y1, x0:x1]
    dark = lg.darkness(gray[y0:y1, x0:x1])
    ry = [round(i * h / CELLS) for i in range(CELLS + 1)]
    rx = [round(i * w / CELLS) for i in range(CELLS + 1)]
    rows, sides, thin = lg.read_box(sub, dark, ry, rx)
    return {"box": (x0, y0, x1, y1), "rows": rows, "why": None, "filled": 0.0, "sides": sides, "thin": thin,
            "lattice": ([y + y0 for y in ry], [x + x0 for x in rx])}


#: FRAME_BOX (Independent on Sunday Beelzebub pages whose located box was a row or column short, 1990-94: 44 of 61 open
#: rows): the grid is a square of 12 cells on a lattice of thin rules a pitch apart, so a located box that is not square is
#: a clipped one (the title's foot cutting the top row of a grid that stands beside the title, a footed() trim at the grid's
#: last row). Its rules (a pixel row or column of the band that FRAME_RULE of it is inked) give the pitch (the median gap
#: between neighbouring rules) and the lattice: the 13 lines a pitch apart that most lie on a rule, the 12 pitches
#: covering the located box. A frame needs FRAME_HITS of the 13 lines on a rule on one axis (the other stands on the
#: box's own span, centred); None when the box already is that frame.
FRAME_RULE = 0.5
FRAME_HITS = 10
FRAME_TOL = 4
FRAME_PITCH = (30, 200)
FRAME_SAME = 6


def _rule_starts(profile, offset):
    """The page positions (the middle of each run of rows or columns) where `profile` (a share of ink) tops FRAME_RULE."""
    runs = []
    for i in np.flatnonzero(profile > FRAME_RULE):
        if runs and i - runs[-1][-1] <= 3:
            runs[-1].append(i)
        else:
            runs.append([i])
    return [offset + sum(r) / len(r) for r in runs]


def _lattice_start(rules, lo, hi, pitch):
    """(lines on a rule, start) of the 13-line lattice of `pitch` most of whose lines lie on a rule of `rules` and whose
    12 pitches cover [lo, hi] to half a pitch, or None."""
    best = None
    for r in rules:
        for k in range(CELLS + 1):
            s = r - k * pitch
            if s > lo + pitch / 2 or s + CELLS * pitch < hi - pitch / 2:
                continue
            hits = sum(any(abs(x - (s + j * pitch)) <= FRAME_TOL for x in rules) for j in range(CELLS + 1))
            key = (hits, -abs(s + CELLS * pitch / 2 - (lo + hi) / 2))
            if best is None or key > best[0]:
                best = (key, s)
    return (best[0][0], best[1]) if best else None


def frame_box(img, box):
    """The 12 x 12 square of rules `box` (x0, y0, x1, y1, on PIL page `img`) is a part of, or None when the rules do not
    show one (FRAME_HITS) or `box` already is it (to FRAME_SAME px a side). The band searched is a quarter of the box's
    longer side wider than it all round."""
    pad = int(0.25 * max(box[2] - box[0], box[3] - box[1]))
    x0, y0 = max(0, box[0] - pad), max(0, box[1] - pad)
    x1, y1 = min(img.width, box[2] + pad), min(img.height, box[3] + pad)
    gray = np.asarray(img.crop((x0, y0, x1, y1)).convert("L"), dtype=np.uint8)
    ink = gray < max(lg.trove_grid.otsu(gray), 1)
    xs = _rule_starts(ink[box[1] - y0:box[3] - y0, :].mean(axis=0), x0)
    ys = _rule_starts(ink[:, box[0] - x0:box[2] - x0].mean(axis=1), y0)
    gaps = [b - a for rules in (xs, ys) for a, b in zip(rules, rules[1:]) if FRAME_PITCH[0] <= b - a <= FRAME_PITCH[1]]
    if len(gaps) < 6:
        return None
    first = float(np.median(gaps))
    pitch = float(np.median([g for g in gaps if 0.85 * first <= g <= 1.15 * first]))
    longer = max(box[2] - box[0], box[3] - box[1])
    if not 0.9 * longer <= CELLS * pitch <= 1.2 * longer:
        return None
    spans = ((box[0], box[2]), (box[1], box[3]))
    fits = [_lattice_start(rules, lo, hi, pitch) for rules, (lo, hi) in zip((xs, ys), spans)]
    if not any(f and f[0] >= FRAME_HITS for f in fits):
        return None
    starts = [f[1] if f and f[0] >= FRAME_HITS else (lo + hi) / 2 - CELLS * pitch / 2 for f, (lo, hi) in zip(fits, spans)]
    out = (int(round(starts[0])), int(round(starts[1])),
           int(round(starts[0] + CELLS * pitch)), int(round(starts[1] + CELLS * pitch)))
    if all(abs(a - b) <= FRAME_SAME for a, b in zip(out, box)) or min(out) < 0 or out[2] > img.width or out[3] > img.height:
        return None
    return out


def read_frame(path, wanted=None, margin=6):
    """(rows, None) or (None, why) for the crop at `path` cut `margin` px round a grid's frame (frame_box): the 12 x 12
    cells read evenly over it, with read_found's checks (no blocks, bars 180-degree symmetric)."""
    with Image.open(path) as im:
        gray = np.asarray(im.convert("L"), dtype=np.uint8)
    h, w = gray.shape
    found = evened(gray, {"box": (margin, margin, w - margin, h - margin)})
    if found is None:
        return None, "the frame is no square"
    return read_found(found, wanted)


#: {(path, size, mtime_ns): the 12x12 grid listener_grid finds in the crop (or its why)}: the clue fit reads the
#: crop again for the lattice's sides after scaled_grid did.
_FOUND = {}
FOUND_MAX = 8


def found_in(gray):
    """The listener_grid 12x12 grid found in `gray` (a crop as a uint8 array), or None (found_grid's search)."""
    found = [g for g in lg.find_grids(gray) if g.get("rows") and len(g["rows"]) == CELLS
             and all(len(r) == CELLS for r in g["rows"])]
    found.sort(key=lambda g: (g["box"][2] - g["box"][0]) * (g["box"][3] - g["box"][1]), reverse=True)
    if not found:
        # The rules counted wrong (11x12, 12x11, none at all: a bar or a printed number read as a rule, a
        # broken rule missed) but the crop is the grid's frame: read the 12 x 12 cells evenly over it.
        found = [e for e in (evened(gray, g) for g in lg.find_grids(gray)) if e is not None]
        found.sort(key=lambda g: (g["box"][2] - g["box"][0]) * (g["box"][3] - g["box"][1]), reverse=True)
    return found[0] if found else None


def read_crop(source, wanted=None):
    """read_grid() of a crop's file or buffer."""
    with Image.open(source) as im:
        gray = np.asarray(im.convert("L"), dtype=np.uint8)
    got = found_in(gray)
    return read_found(got, wanted) if got else (None, "no 12x12 lattice of rules in the crop")


def found_grid(path):
    """(listener_grid grid, None) of the crop at `path`, or (None, why)."""
    import os
    st = os.stat(path)
    key = (str(path), st.st_size, st.st_mtime_ns)
    if key not in _FOUND:
        with Image.open(path) as im:
            gray = np.asarray(im.convert("L"), dtype=np.uint8)
        found = [found_in(gray)]
        if len(_FOUND) >= FOUND_MAX:
            _FOUND.pop(next(iter(_FOUND)))
        _FOUND[key] = found[0]
    got = _FOUND[key]
    return (got, None) if got else (None, "no 12x12 lattice of rules in the crop")


def read_grid(path, wanted=None):
    """(rows, None) or (None, why) for the crop at `path`; `wanted` (wanted_of) lets the clue lists decide the
    unsure bars."""
    found, why = found_grid(path)
    if found is None:
        return None, why
    return read_found(found, wanted)


def read_found(found, wanted=None):
    """(rows, None) or (None, why) for listener_grid grid `found` (read_grid's checks, a grid found elsewhere)."""
    rows = found["rows"]
    if any("#" in r for r in rows):
        return None, "the barred reading has blocks"
    if not any(set(r) - {"."} for r in rows):
        return None, "the barred reading has no bars"
    share = symmetry(rows)
    if share < PAIRED_SYMMETRY:
        return None, f"the bars are {share:.2f} symmetric"
    fitted = fit_rows(found, wanted)
    if share < BAR_SYMMETRY:
        # A raw reading a little under symmetric (a rule read thick one side of a pair, thin the other): the pairs
        # drop it, and the grid stands when what is left lies as a Beelzebub does (a 180-degree symmetric set of
        # PAIRED_LIGHTS lights), the clue lists the second reader after it.
        lights = len(rg.light_cells(fitted))
        if symmetry(fitted) < 1.0 or not PAIRED_LIGHTS[0] <= lights <= PAIRED_LIGHTS[1]:
            return None, f"the bars are {share:.2f} symmetric"
    return fitted, None


#: The share of the sides of the puzzle's bars and the solution grid's (union) that must be one for the grid to be
#: that puzzle's solution (1996-03-10's grid read against No 315: 0.94 unfitted, the nearest other 0.21).
SOLUTION_MATCH = 0.8


def solution_reads(img, grid, find=None):
    """({(number, direction): word}, stats) of the filled solution grid on PIL image `img` (a window the notice
    "Winners of N" opens: the Independent on Sunday prints it small, with no heading, beside the winners' names),
    read for the puzzle whose barred rows are `grid`. The grid is the largest 12x12 lattice of rules in the window; it is
    that puzzle's when its bars lie on the puzzle's (SOLUTION_MATCH of the two sets' union: stats["blocks"], the
    name read_solution's checks go by), and a light's word stands when every cell reads surely, a recogniser read the
    light itself as that word and it is a word (trove_solution_ocr.sure_word), as read_answers accepts one."""
    import trove_solution_ocr as tso
    gray = np.asarray(img.convert("L"), dtype=np.uint8)
    found = [g for g in (find or lg.find_grids)(gray) if g.get("rows") and len(g["rows"]) == CELLS
             and all(len(r) == CELLS for r in g["rows"]) and g.get("lattice")]
    if not found:
        return {}, {"refused": "no 12x12 lattice of rules by the winners' notice"}
    best = max(found, key=lambda g: (g["box"][2] - g["box"][0]) * (g["box"][3] - g["box"][1]))
    mine, theirs = sides_of(fit_rows(best)), sides_of(grid)
    union = mine | theirs
    share = len(mine & theirs) / len(union) if union else 0.0
    lts = rg.light_cells(grid)
    stats = {"lights": len(lts), "blocks": round(share, 3), "barred": True}
    if share < SOLUTION_MATCH:
        return {}, {**stats, "refused": "its bars are not the puzzle's"}
    ys, xs = best["lattice"]
    got = tso.read_grid_letters(gray, ys, xs, lts)
    accepted = {k: w for k, w in got["lights"].items() if w and w in got["full"].get(k, ()) and tso.sure_word(w)}
    stats.update({"accepted": len(accepted), "cellsRead": len(got["letters"]),
                  "cells": len({rc for cells in lts.values() for rc in cells})})
    return accepted, stats


if __name__ == "__main__":
    for p in sys.argv[1:]:
        g, why = read_grid(p)
        print(p, why or "")
        for row in g or ():
            print(" ", row)
