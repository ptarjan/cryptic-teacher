#!/usr/bin/env python3
"""What a page prints on its grid that the filed puzzle does not hold: drawings, tinted squares, another outline.

    python3 tools/grid_artwork.py FOLDER            # every picture in it named for a puzzle, one line each, worst first
    python3 tools/grid_artwork.py --cells FOLDER    # the squares by name as well

A picture is the grid cut from its page, with or without a margin, and its file name holds the puzzle's id
(listener-3662.png, listener-3662-grid.jpg). It reads only: a drawing is filed by two who looked at the page
(docs/PUZZLE_FORMAT.md `drawn`, `blank`, `marked`, `dotted`), and this says which pages to look at first.

A line is `SCORE  ID  FILE  what was found`:

  ink in N squares        neither rule, bar, block, number nor anything filed there: a circle, a dot, a line across
  N tinted squares        grey, dotted or coloured all over, and not filed `shaded` (and the other way about)
  N squares filed black are white, N filed white are solid, N have no lines round them
                          the outline, or the blocks, differ from the filed ones
  N thick sides, N broken sides
                          not filed as a bar or `dotted`: a heavy frame round some squares, a dashed line along a rule
  ink round the grid      close outside the frame, on the sides named: a picture there, or only its numbers and title

The score is about the number of squares concerned. What cannot be judged is listed last, each with why: a round, hexagon or
triangle grid (`board`), no lattice of the filed size, a solution's grid full of letters. A 0 is a page with nothing
to add, as far as ink tells.

How: the lattice of the filed size is laid on the picture's long straight strokes (the picture turned upright first,
by at most TURN degrees), then everything the puzzle accounts for is painted out and what is left is counted square by square.
"""
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import drawn_art
import groups
import listener_grid
import puzzle_io
import puzzle_paths
import trove_grid

PICTURES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".gif", ".bmp"}
#: A picture's puzzle, in its file name.
NAMED = re.compile(r"[a-z]+-\d+(?!\d)")
#: A bigger picture is first made this many pixels long.
LARGE = 1600
#: A square is brought to this many pixels, so that every measure below is of one scale.
PITCH = 48
#: A scan is turned back by at most this many degrees, tried in steps of TURN_STEP.
TURN, TURN_STEP = 1.5, 0.25
#: The lattice stands when its rules, on average, have this share of their length inked.
FITS = 0.55
#: Shares of a square, from the lattice line, taken for the rule there, and for a bar.
RULE, BAR = 0.09, 0.15
#: And where a bar is filed: an old page's bars are heavy.
HEAVY = 0.2
#: The corner a number prints in, as shares of the square: its width and height. Three figures need the wider.
NUMBER, NUMBER_LONG = (0.62, 0.48), (0.85, 0.48)
#: A square has ink of its own from this share of it, in a piece at least REACH of a square long.
INK, REACH = 0.006, 0.12
#: A square is solid when this share of its middle is inked.
SOLID = 0.6
#: A square is tinted when every one of its nine parts is this much darker than its paper, or this much more coloured
#: (of 255).
TINT, COLOUR = 12, 22
#: A speck of a tint is shorter than this, in squares.
SPECK = 0.3
#: A side is ruled from this share of its length inked, broken under WHOLE of it, and there is none under NONE.
WHOLE, NONE = 0.72, 0.25
#: A side is thick at this many times the page's thin rule.
THICK = 1.8
#: A grid with ink in the middle of this share of its squares is a solution's.
FILLED = 0.6
#: How far outside the frame counts as round the grid, in squares, and the share of that strip that says so.
ROUND, ROUND_INK = 0.9, 0.02
WEIGHTS = {"ink": 1, "tint": 1, "untinted": 1, "white": 1, "solid": 1, "gone": 1, "thick": 0.5, "broken": 0.5, "round": 0.5}


class Unjudged(Exception):
    """Why a picture says nothing."""


# ------------------------------------------------------------ the lattice

def strokes(ink, axis, least):
    """How much of each column (`axis` 0) or row (1) lies in straight strokes of at least `least` pixels along it."""
    return listener_grid.runs_at_least(listener_grid.bridged(ink, axis, 2), least, axis).sum(axis).astype(float)


def laid(profile, n, wanted=None):
    """(first line, pitch, score) of the n + 1 evenly spaced lines on which `profile` is highest, the score the mean
    share of a rule's length inked there. `wanted` is the pitch the other way, which a square's is near."""
    span = len(profile)
    near = np.convolve(profile, np.ones(3), "same")  # a rule askew by a pixel is still on its line
    cap = np.percentile(near[near > 0], 90) if (near > 0).any() else 1.0
    near = np.minimum(near / max(cap, 1.0), 1.0)
    low, high = (0.45 * span / n, (span - 1) / n) if wanted is None else (0.93 * wanted, min(1.07 * wanted, (span - 1) / n))
    best = (0.0, low, 0.0)
    steps = np.arange(n + 1)
    for pitch in np.arange(low, high + 1e-6, 0.5 / n):
        starts = np.arange(0, max(1, int(span - n * pitch)))
        lines = np.minimum((starts[:, None] + np.rint(steps * pitch)).astype(int), span - 1)
        scores = near[lines].mean(1)
        k = int(np.argmax(scores))
        if scores[k] > best[2]:
            best = (float(starts[k]), float(pitch), float(scores[k]))
    return best


def upright(picture):
    """`picture` turned so that its rules run true."""
    gray = np.asarray(picture.convert("L"))
    small = picture.convert("L").resize([max(1, round(s * 500 / max(gray.shape))) for s in picture.size])
    best = None
    for k in range(-round(TURN / TURN_STEP), round(TURN / TURN_STEP) + 1):
        got = np.asarray(small.rotate(k * TURN_STEP, resample=Image.BILINEAR, fillcolor=255), dtype=float)
        dark = 255 - got[8:-8, 8:-8]
        score = (np.square(dark.sum(0)).sum() + np.square(dark.sum(1)).sum(), -abs(k))
        if best is None or score > best[0]:
            best = (score, k)
    fill = tuple(int(v) for v in np.percentile(np.asarray(picture).reshape(-1, 3), 90, axis=0))
    return picture.rotate(best[1] * TURN_STEP, resample=Image.BICUBIC, fillcolor=fill) if best[1] else picture


def paper_ink(gray):
    """The pixels that are print, not paper or a tint: darker than halfway from the paper to the darkest print."""
    paper, full = np.percentile(gray, 90), np.percentile(gray, 1)
    if paper - full < 40:
        raise Unjudged("the picture has no print to read")
    return gray < min(trove_grid.otsu(gray), (paper + full) / 2)


def fitted(picture, cols, rows):
    """(RGB array at PITCH pixels a square, first line down, first line across): the picture with a `cols` x `rows`
    lattice laid on it."""
    if max(picture.size) > LARGE:
        picture = picture.resize([max(1, round(s * LARGE / max(picture.size))) for s in picture.size], Image.LANCZOS)
    picture = upright(picture)
    # Two fits: the first tells the square's size, the second is made at PITCH.
    for last in (False, True):
        gray = np.asarray(picture.convert("L"))
        ink = paper_ink(gray)
        guess = PITCH if last else 0.6 * min(gray.shape[1] / cols, gray.shape[0] / rows)
        least = max(5, int(0.6 * guess))
        across = laid(strokes(ink, 0, least), cols, PITCH if last else None)
        down = laid(strokes(ink, 1, least), rows, PITCH if last else None)
        if min(across[2], down[2]) < FITS:
            raise Unjudged(f"no lattice of {cols} x {rows} on it")
        if not last:
            size = (max(1, round(picture.width * PITCH / across[1])), max(1, round(picture.height * PITCH / down[1])))
            picture = picture.resize(size, Image.LANCZOS)
    return np.asarray(picture), down, across


# ------------------------------------------------------------ what the puzzle accounts for

def filed(puzzle):
    """The filed grid as {"white", "blank", "whole", "shaded", "numbers"}: sets of squares (x, y), `whole` those with
    something filed that may stand anywhere in them, and the printed number of each square that has one."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    white = {c for e in puzzle["entries"] if "position" in e or e.get("cells") for c in groups.cells(e)}
    white |= {(c["x"], c["y"]) for light in puzzle.get("unclued") or [] for c in light.get("cells") or []}
    blank = {(x, y) for y, line in enumerate(puzzle.get("blank") or []) for x, ch in enumerate(line) if ch in "os"}
    marked = puzzle.get("marked") or []
    white |= {(m["x"], m["y"]) for m in marked if not m.get("black")}
    whole = {(m["x"], m["y"]) for m in marked if set(m) - {"x", "y", "shaded"} or not m.get("shaded")}
    whole |= {(c["x"], c["y"]) for c in puzzle.get("printed") or []}
    labels = puzzle.get("squareLabels")
    if labels:
        numbers = {(x, y): text for y, line in enumerate(labels) for x, text in enumerate(line) if text}
    elif puzzle.get("noNumbers"):
        numbers = {}
    else:
        numbers = {(e["position"]["x"], e["position"]["y"]): str(e["number"]) for e in puzzle["entries"] if "position" in e}
    hubs = set(numbers) - white if puzzle.get("startHidden") else set()
    # An unclued light is shaded in the app, but only `marked` says that the page shades it: a tint there is news.
    return {"cols": cols, "rows": rows, "white": white | hubs, "blank": blank, "whole": whole | hubs,
            "shaded": {(m["x"], m["y"]) for m in marked if m.get("shaded") is True},
            "unsure": {(m["x"], m["y"]) for m in marked if m.get("shaded") == "unsure"}, "numbers": numbers}


def sides_filed(puzzle, key):
    """{(x, y, "r" or "b")}: the sides `bars` or `dotted` holds."""
    return {(x, y, side) for y, line in enumerate(puzzle.get(key) or []) for x, ch in enumerate(line)
            for side in "rb" if ch in (side, "+")}


def drawn_over(shape, puzzle, ys, xs):
    """The pixels of a picture of `shape` that the filed `drawn` lines may ink, a fifth of a square either way: they were
    traced by eye."""
    mask = np.zeros(shape, bool)
    reach = PITCH / 5
    for ring, closed in (one for shape in puzzle.get("drawn") or [] for _, lines, _ in drawn_art.laid(shape) for one in lines):
        points = [(xs[0] + x * PITCH, ys[0] + y * PITCH) for x, y in (*ring, *(ring[:1] if closed else ()))]
        for (x0, y0), (x1, y1) in zip(points, points[1:] or points, strict=False):
            for t in np.linspace(0, 1, 2 + int(np.hypot(x1 - x0, y1 - y0) / 3)):
                x, y = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
                mask[max(0, int(y - reach)):max(0, int(y + reach)), max(0, int(x - reach)):max(0, int(x + reach))] = True
    return mask


# ------------------------------------------------------------ what the page prints

def square(array, ys, xs, x, y, inset=0.0):
    d = inset * PITCH
    return array[round(ys[y] + d):round(ys[y + 1] - d), round(xs[x] + d):round(xs[x + 1] - d)]


def side(ink, ys, xs, x, y, way):
    """(share of its length inked, mean width in pixels where it is) of the rule right of or below square (x, y); "l"
    and "t" are the rules left of and above it."""
    d = int(BAR * PITCH) + 1
    if way in "rl":
        at = round(xs[x + (way == "r")])
        band = ink[int(ys[y] + 0.15 * PITCH):int(ys[y + 1] - 0.15 * PITCH), max(0, at - d):at + d + 1]
    else:
        at = round(ys[y + (way == "b")])
        band = ink[max(0, at - d):at + d + 1, int(xs[x] + 0.15 * PITCH):int(xs[x + 1] - 0.15 * PITCH)].T
    if not band.size:
        return 0.0, 0.0
    on = band.any(1)
    return float(on.mean()), float(np.median(band[on].sum(1))) if on.any() else 0.0


def tone(level, ink, ys, xs, x, y):
    """The least of the nine parts' levels: how far the whole square is from paper, a letter or a number in it aside."""
    # Print is left out, unless it is the tint: one of dots.
    part, print_ = square(level, ys, xs, x, y, 0.17), square(ink, ys, xs, x, y, 0.17)
    n = part.shape[0] // 3
    speckled = _speckled(print_, n)
    out = []
    for i in range(3):
        for j in range(3):
            cut = (slice(i * n, (i + 1) * n), slice(j * n, (j + 1) * n))
            bare = part[cut][~print_[cut]]
            out.append(float(part[cut].mean() if speckled else np.median(bare) if bare.size else 0.0))
    return min(out)


def _speckled(patch, n):
    """Whether the print of `patch` is a tint's: specks in all its nine parts of n pixels, none of them long."""
    return (all(patch[i * n:(i + 1) * n, j * n:(j + 1) * n].any() for i in range(3) for j in range(3))
            and longest(patch) < SPECK * PITCH)


def level_paper(level, keep):
    """`level` (darkness) less the page's own shadow: a plane laid through the squares of `keep` ({(cy, cx): darkness}),
    the darker ones left out, twice."""
    points = np.array([(1.0, cy, cx) for cy, cx in keep])
    values = np.array(list(keep.values()))
    use = np.ones(len(values), bool)
    for _ in range(3):
        plane, *_rest = np.linalg.lstsq(points[use], values[use], rcond=None)
        over = values - points @ plane
        use = over <= max(4.0, float(np.percentile(over, 50)))
        if use.sum() < 6:
            break
    yy, xx = np.mgrid[0:level.shape[0], 0:level.shape[1]]
    return level - (plane[0] + plane[1] * yy + plane[2] * xx)


def longest(patch):
    """How long the patch's biggest piece of ink is, corner to corner, in pixels (0 with none)."""
    found = trove_grid.components(patch) if patch.any() else []
    return max((float(np.hypot(part[3], part[4])) for part in found), default=0.0)


def look(picture, puzzle):
    """{finding: squares, sides or edges} of what `picture` prints and `puzzle` does not hold (WEIGHTS names them)."""
    if puzzle.get("board"):
        raise Unjudged(f"a {puzzle['board']['shape']} grid: look at it")
    has = filed(puzzle)
    cols, rows, white = has["cols"], has["rows"], has["white"]
    rgb, down, across = fitted(picture.convert("RGB"), cols, rows)
    ys = [down[0] + down[1] * i for i in range(rows + 1)]
    xs = [across[0] + across[1] * i for i in range(cols + 1)]
    ink = paper_ink(np.asarray(Image.fromarray(rgb).convert("L")))
    every = [(x, y) for y in range(rows) for x in range(cols)]
    solid = {c for c in every if square(ink, ys, xs, *c, 0.2).mean() >= SOLID}
    open_ = [c for c in every if c not in solid]
    if not open_:
        raise Unjudged("every square is solid")

    # Tints, first: ink that is a tint's dots is no drawing.
    colour = rgb.max(2).astype(float) - rgb.min(2)
    tinted = set()
    for level, least in ((255 - np.asarray(Image.fromarray(rgb).convert("L"), dtype=float), TINT), (colour, COLOUR)):
        raw = {c: tone(level, ink, ys, xs, *c) for c in open_}
        middles = {(ys[y] + PITCH / 2, xs[x] + PITCH / 2): raw[x, y] for x, y in open_}
        flat = level_paper(level, middles) if len(open_) >= 12 else level - min(raw.values())
        tinted |= {c for c in open_ if tone(flat, ink, ys, xs, *c) >= least}

    # The rules: which sides are there, how thick, how whole.
    inner = {(x, y, w): side(ink, ys, xs, x, y, w) for x, y in open_ for w in "rb"
             if (x + (w == "r"), y + (w == "b")) in white and (x, y) in white}
    ruled = [width for share, width in inner.values() if share >= WHOLE]
    thin = max(1.0, float(np.percentile(ruled, 30))) if ruled else 1.0
    bars, dotted = sides_filed(puzzle, "bars"), sides_filed(puzzle, "dotted")
    plain = {k: v for k, v in inner.items() if k not in bars and k not in dotted and not {k[:2]} & solid}
    lines = drawn_over(ink.shape, puzzle, ys, xs)
    lone = {k for k in plain if not side(lines, ys, xs, *k)[0] and (k[0] + (k[2] == "r"), k[1] + (k[2] == "b")) not in solid}
    found = {"thick": {k for k in lone if plain[k][0] >= NONE and plain[k][1] >= max(THICK * thin, thin + 2)}}
    found["broken"] = {k for k in lone - found["thick"] if NONE <= plain[k][0] < WHOLE}
    # Where most of the page's rules are broken it is the print, and no line of the setter's.
    if len(found["broken"]) > 0.3 * max(1, len(lone)):
        found["broken"] = set()

    found["gone"] = {c for c in white - solid if c in set(every)
                     and sum(side(ink, ys, xs, *c, w)[0] < NONE for w in "ltrb") >= 3}
    found["white"] = {c for c in open_ if c not in white and c not in has["blank"]}
    found["solid"] = (white | has["blank"]) & solid
    found["tint"] = tinted - has["shaded"] - has["unsure"] - found["white"]
    found["untinted"] = (has["shaded"] & set(open_)) - tinted

    # What is left when all that is filed is painted out.
    left = ink.copy()
    for axis, rules in ((0, ys), (1, xs)):
        for i, at in enumerate(rules):
            d = (BAR if 0 < i < len(rules) - 1 else RULE) * PITCH
            band = slice(max(0, int(at - d)), int(at + d) + 1)
            if axis == 0:
                left[band, max(0, int(xs[0] - PITCH * RULE)):int(xs[-1] + PITCH * RULE) + 1] = False
            else:
                left[max(0, int(ys[0] - PITCH * RULE)):int(ys[-1] + PITCH * RULE) + 1, band] = False
    wide = int(HEAVY * PITCH)
    for x, y, way in bars:
        cut = square(left, ys, xs, x, y)
        beyond = square(left, ys, xs, min(x + 1, cols - 1), y) if way == "r" else square(left, ys, xs, x, min(y + 1, rows - 1))
        if way == "r":
            cut[:, -wide:] = beyond[:, :wide] = False
        else:
            cut[-wide:] = beyond[:wide] = False
    for c, text in has["numbers"].items():
        w, h = NUMBER_LONG if len(text) > 2 else NUMBER
        square(left, ys, xs, *c)[:int(h * PITCH), :int(w * PITCH)] = False
    for c in solid | has["whole"] | tinted:
        square(left, ys, xs, *c)[:] = False
    left &= ~lines
    found["ink"] = {c for c in open_ if (part := square(left, ys, xs, *c)).mean() >= INK and longest(part) >= REACH * PITCH}
    if len(found["ink"] & white) >= FILLED * len(white):
        middles = [c for c in white - solid if square(ink, ys, xs, *c, 0.3).mean() > 0.05]
        if len(middles) >= FILLED * len(white):
            raise Unjudged("letters in nearly every square: a solution's grid")

    # The strip close outside the frame, clear of the frame itself.
    near, far = int(0.2 * PITCH), int(ROUND * PITCH)
    x0, x1, y0, y1 = int(xs[0]), int(xs[-1]), int(ys[0]), int(ys[-1])
    strips = {"top": ink[max(0, y0 - far):max(0, y0 - near), x0:x1], "right": ink[y0:y1, x1 + near:x1 + far],
              "bottom": ink[y1 + near:y1 + far, x0:x1], "left": ink[y0:y1, max(0, x0 - far):max(0, x0 - near)]}
    edges = {**(puzzle.get("edgeLabels") or {}), **drawn_art.runs_out(puzzle, white)}
    found["round"] = {name for name, strip in strips.items() if name not in edges and min(strip.shape) >= near and strip.mean() >= ROUND_INK}
    return {k: v for k, v in found.items() if v}


# ------------------------------------------------------------ the report

def named(squares):
    """Squares as r3c4 (row and column from 1), a side with its way, in reading order."""
    return " ".join(f"r{c[1] + 1}c{c[0] + 1}{c[2] if len(c) > 2 else ''}" for c in sorted(squares, key=lambda c: (c[1], c[0])))


SAYS = (("ink", "ink in {} squares"), ("tint", "{} tinted squares"), ("untinted", "{} filed shaded are plain"),
        ("white", "{} squares filed black are white"), ("solid", "{} filed white are solid"),
        ("gone", "{} squares have no lines round them"), ("thick", "{} thick sides"), ("broken", "{} broken sides"))


def told(found, cells=False):
    said = [text.format(len(found[k])) + (f" ({named(found[k])})" if cells else "") for k, text in SAYS if k in found]
    if "round" in found:
        said.append("ink round the grid: " + ", ".join(sorted(found["round"])))
    return "; ".join(said) or "nothing more than is filed"


def score(found):
    return sum(WEIGHTS[k] * len(v) for k, v in found.items())


def report(folder, cells=False):
    """The lines for `folder`, worst first, and after them the pictures that could not be judged."""
    judged, unjudged = [], []
    for path in sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in PICTURES):
        name = NAMED.search(path.name.lower())
        held = puzzle_paths.find(name[0]) if name else None
        try:
            if not held:
                raise Unjudged("its name holds no filed puzzle's id")
            with Image.open(path) as picture:
                found = look(picture, puzzle_io.read_puzzle_file(held))
        except (Unjudged, OSError) as why:
            unjudged.append(f"   ?  {name[0] if name else '-'}  {path.name}  not judged: {why}")
            continue
        judged.append((-score(found), name[0], f"{score(found):4g}  {name[0]}  {path.name}  {told(found, cells)}"))
    return [line for *_, line in sorted(judged)] + unjudged


def main(argv):
    folders = [a for a in argv if a != "--cells"]
    if len(folders) != 1 or not Path(folders[0]).is_dir():
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    for line in report(folders[0], "--cells" in argv):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
