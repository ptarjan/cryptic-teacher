#!/usr/bin/env python3
"""The artwork a page prints behind and over its grid (`drawn`, docs/PUZZLE_FORMAT.md): where its shapes lie, and what is
wrong with them.

The app works the same points out in web/app/art.js, which draws them; tests/test_drawn_art.py holds the two alike. The
shapes are in squares from the grid's top left corner, or on a `board` in its own units from its centre.
"""
import math
import re

import tiles

#: How many squares outside the grid, on any side, its art may run.
OUT = 10
#: Straight pieces to a curve, as in art.js.
STEPS = 24
#: The most points one puzzle's art may come to.
MOST = 60000
#: A line over the squares is no heavier than a bar, in squares.
BAR = 0.12
#: The keys that say what a shape is, of which it has one, with the keys that go with each.
LINE = {"fill", "angle", "width", "dashed", "line", "mirror", "repeat", "layer"}
KINDS = {"points": LINE | {"closed", "arrow"}, "path": LINE, "circle": LINE, "ellipse": LINE,
         "words": {"at", "size", "turn", "fill", "repeat", "layer"}, "sign": {"at", "size", "turn", "repeat", "layer"},
         "shapes": {"at", "size", "turn", "mirror", "repeat", "layer"}}
NUMBER = re.compile(r"-?(?:\d+(?:\.\d+)?|\.\d+)", re.ASCII)
TAKES = {"M": 2, "L": 2, "C": 6, "Q": 4, "A": 7, "Z": 0}
CAPITAL, LETTER_WIDE = 0.72, 0.68
#: The letters much narrower than that, which a numeral is made of (Listener 1508): at most this in any face the site is shown in.
NARROW = {"I": 0.4}
#: How far a font's tall letters and its tails reach from the line it stands on, the characters with tails, and the paper
#: left between words and the squares of the gap they stand in, as in art.js.
ASCENT, DESCENT, TAILS, GAP_EDGE = 0.74, 0.24, set("gjpqyQ()[]{}|/,;@$"), 0.06
SAME = (1, 0, 0, 1, 0, 0)


def parse_path(text):
    """The commands of a `path`, [(letter, numbers)], or None where it is anything but M L C Q A Z with plain numbers."""
    words, out, letter, i = re.sub(r"([A-Za-z])", r" \1 ", text).replace(",", " ").split(), [], None, 0
    while i < len(words):
        if re.fullmatch("[A-Za-z]", words[i]):
            letter = words[i]
            i += 1
            if letter not in TAKES or not out and letter != "M":
                return None
            if letter == "Z":
                out.append(("Z", []))
                letter = None
                continue
        elif letter is None:
            return None
        taken = words[i:i + TAKES[letter]]
        i += TAKES[letter]
        if len(taken) < TAKES[letter] or not all(map(NUMBER.fullmatch, taken)):
            return None
        n = [float(w) for w in taken]
        if letter == "A" and (n[0] <= 0 or n[1] <= 0 or not {n[3], n[4]} <= {0, 1}):
            return None
        out.append((letter, n))
        if letter == "M":
            letter = "L"
    return out if len(out) > 1 else None


def arc_points(x0, y0, arc):
    """The points of an arc of SVG's kind from (x0, y0), its start left out."""
    rx, ry, turn, large, sweep, x, y = arc
    if (x0, y0) == (x, y):
        return []
    cos, sin = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    dx, dy = (x0 - x) / 2, (y0 - y) / 2
    u, v = cos * dx + sin * dy, cos * dy - sin * dx
    grow = max(1, math.hypot(u / rx, v / ry))
    rx, ry = rx * grow, ry * grow
    low = (rx * v) ** 2 + (ry * u) ** 2
    k = (-1 if large == sweep else 1) * math.sqrt(max(0, (rx * ry) ** 2 - low) / low)
    cu, cv = k * rx * v / ry, -k * ry * u / rx
    start = math.atan2((v - cv) / ry, (u - cu) / rx)
    by = math.atan2((-v - cv) / ry, (-u - cu) / rx) - start
    by += 2 * math.pi if sweep and by < 0 else -2 * math.pi if not sweep and by > 0 else 0
    n, out = max(2, math.ceil(2 * STEPS * abs(by) / math.pi)), []
    for i in range(1, n):
        a = start + by * i / n
        p, q = rx * math.cos(a) + cu, ry * math.sin(a) + cv
        out.append((cos * p - sin * q + (x0 + x) / 2, sin * p + cos * q + (y0 + y) / 2))
    return [*out, (x, y)]


def path_lines(commands):
    """[(points, closed)] of a path's commands."""
    out = []
    for letter, n in commands:
        if letter == "M":
            out.append([[tuple(n)], False])
            continue
        if out[-1][1]:
            out.append([[out[-1][0][0]], False])
        points = out[-1][0]
        start = points[-1]
        if letter == "Z":
            out[-1][1] = True
        elif letter == "L":
            points.append(tuple(n))
        elif letter == "A":
            points += arc_points(*start, n)
        else:
            for i in range(1, STEPS + 1):
                t, s = i / STEPS, 1 - i / STEPS
                points.append(tuple(s * s * start[k] + 2 * s * t * n[k] + t * t * n[2 + k] for k in (0, 1)) if letter == "Q" else
                              tuple(s ** 3 * start[k] + 3 * s * s * t * n[k] + 3 * s * t * t * n[2 + k] + t ** 3 * n[4 + k] for k in (0, 1)))
    return [(points, closed) for points, closed in out if len(points) > 1]


def times(m, n):
    a, b, c, d, e, f = m
    g, h, i, j, k, z = n
    return a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * k + c * z + e, b * k + d * z + f


def put(m, p):
    return m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]


def turned(deg, about=(0, 0)):
    cos, sin, (x, y) = math.cos(math.radians(deg)), math.sin(math.radians(deg)), about
    return cos, sin, -sin, cos, x - cos * x + sin * y, y - sin * x - cos * y


def placed(shape, size=None):
    size = shape.get("size", 1) if size is None else size
    return times((1, 0, 0, 1, *shape.get("at", (0, 0))), times(turned(shape.get("turn", 0)), (size, 0, 0, size, 0, 0)))


def copies(shape):
    """Where each copy of a shape stands: those of its `repeat`, then those again in its `mirror`."""
    out = [SAME]
    if again := shape.get("repeat"):
        out = [(1, 0, 0, 1, i * again["step"][0], i * again["step"][1]) if "step" in again
               else turned(i * again["turn"], again["about"]) for i in range(again["times"])]
    mirror = shape.get("mirror") or {}
    if "x" in mirror:
        out += [times((-1, 0, 0, 1, 2 * mirror["x"], 0), m) for m in out]
    if "y" in mirror:
        out += [times((1, 0, 0, -1, 0, 2 * mirror["y"]), m) for m in out]
    return out


def lines_of(shape):
    if "points" in shape:
        return [(shape["points"], bool(shape.get("closed")))]
    if "path" in shape:
        return path_lines(parse_path(shape["path"]) or [])
    cx, cy, rx, ry, turn = (*shape["circle"], shape["circle"][2], 0) if "circle" in shape else (*shape["ellipse"], 0)[:5]
    m = turned(turn, (cx, cy))
    return [([put(m, (cx + rx * math.cos(a), cy + ry * math.sin(a)))
              for a in (math.pi * i / (2 * STEPS) for i in range(4 * STEPS))], True)]


def laid(shape, m=SAME):
    """[(the shape drawn, [(points, closed)], the scale it is drawn at)] of a shape and all in it. Words and a sign are the
    box they fill."""
    if "shapes" in shape:
        return [one for c in copies(shape) for inner in shape["shapes"] for one in laid(inner, times(times(m, c), placed(shape)))]
    if "words" in shape or "sign" in shape:
        wide, high = (sum(NARROW.get(c, LETTER_WIDE) for c in shape["words"]) * shape["size"] / CAPITAL / 2, shape["size"] / 2) if "words" in shape else (0.5, 0.5)
        return [(shape, [([put(times(times(m, c), placed(shape, 1 if "words" in shape else None)), p)
                           for p in ((-wide, -high), (wide, -high), (wide, high), (-wide, high))], True)], 1) for c in copies(shape)]
    own = lines_of(shape)
    return [(shape, [([put(times(m, c), p) for p in points], closed) for c in copies(shape) for points, closed in own],
             math.sqrt(abs(m[0] * m[3] - m[1] * m[2])))]


def points_of(shape):
    return [p for _, lines, _ in laid(shape) for points, _ in lines for p in points]


def words(puzzle):
    """Every word that the page's art prints."""
    def said(shape):
        return re.findall(r"\w+", shape.get("words", "")) + [w for inner in shape.get("shapes") or () for w in said(inner)]
    return {w for shape in puzzle.get("drawn") or () for w in said(shape)}


def named_beside(puzzle, name):
    """Whether `name` is two or more of the art's words, each as it is printed or cut short with a full stop: "N. \u2660" of the
    rows under NORTH, beside the spade (Listener 1262)."""
    printed = {s["words"] for shape in puzzle.get("drawn") or () for s in (within(shape) if "shapes" in shape else [shape]) if "words" in s}
    parts = name.split()
    return len(parts) > 1 and all(part in printed or len(part) > 1 and part[-1] == "." and any(w.startswith(part[:-1]) for w in printed)
                                  for part in parts)


def is_plain(shape):
    """Whether a shape is a line, or a dot, of points and no more: the one form there was at first."""
    return "points" in shape and not {"closed", "fill", "angle", "width", "line", "layer", "mirror", "repeat"} & set(shape)


def by_lattice(shapes):
    """Whether art is plain lines alone whose every point is on the squares' lines or halfway between two: what two readers
    type alike."""
    return all(is_plain(s) and all(float(2 * v).is_integer() for p in s["points"] for v in p) for s in shapes)


def agreed(readings):
    """(a page's `drawn` as its readings, in the order they were made, agree on it, None), or (None, why it is not settled).
    Two readers type plain lines on the lattice alike. No two type one curve alike: there the first reading holds the shapes,
    and a later one, made with our drawing of them (tools/draw_art.py) laid beside the page, is "same" or the shapes put
    right, which then want a "same" of their own."""
    typed = [r for r in readings if r != "same"]
    if not typed:
        return None, "a reading that says \"same\" of nothing"
    last = typed[-1]
    if typed.count(last) > 1 and len(typed) == len(readings) and all(r == last for r in typed):
        return last, None
    if by_lattice(last):
        return None, "lines on the squares' corners and middles, which two readers type alike"
    if readings[-1] != "same":
        return None, "its last shapes have no reading after them that says \"same\" of our drawing"
    return last, None


def inside(points, x, y):
    """How often `points` go round (x, y)."""
    n = 0
    for k, (x0, y0) in enumerate(points):
        x1, y1 = points[(k + 1) % len(points)]
        if (y0 <= y) != (y1 <= y):
            left = (x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)
            n += (left > 0) if y1 > y0 else -(left < 0)
    return n


class Grid:
    """Where a puzzle's grid lies in its art's own measure: its `box` (left, top, right, bottom), and the lettered square
    there is at a place."""

    def __init__(self, puzzle, white):
        self.cols, self.rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
        self.white, self.board, self.hole, self.blank = white, puzzle.get("board"), 0, puzzle.get("blank")
        shape = (self.board or {}).get("shape")
        half = math.sqrt(3) / 2
        if shape == "round":    # board.js, `round`: the hole, the rings, and the room for what is printed round them
            halved = {y for _, y in self.board.get("halved") or ()}
            wide = [self.cols / n / (2 if y in halved else 1) for y, n in enumerate(self.board.get("rings") or [self.cols] * self.rows)]
            self.hole = self.board["centre"]["deep"] if "centre" in self.board else max(0.5, *(0.7 / (w * 2 * math.pi / self.cols) - (self.rows - y - 0.5) for y, w in enumerate(wide)))
            x = y = self.hole + self.rows + ("numberRing" in self.board) + (1.1 if "sectors" in self.board or "arrow" in self.board else 0.05)
        elif shape == "diamond":
            x = y = (self.cols + self.rows) * math.sqrt(0.5) / 2 + 0.05
        elif shape == "tiles":
            self.cells = tiles.corners(self.board, self.cols, self.rows)
            blank = puzzle.get("blank")
            xs, ys = zip(*(p for (c, r), cell in self.cells.items() if not (blank and blank[r][c] == "o") for p in cell), strict=True)
            self.middle = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            x, y = (max(xs) - min(xs)) / 2 + 0.05, (max(ys) - min(ys)) / 2 + 0.05
        elif shape == "octagon":
            x, y = (n / 2 - 0.5 + math.sqrt(0.5) + 0.05 for n in (self.cols, self.rows))
            self.middles = [(c - (self.cols - 1) / 2, r - (self.rows - 1) / 2) for r in range(self.rows) for c in range(self.cols)]
        elif shape:             # hexagons, or triangles on the same net, about the corners where six of them meet
            blank, columns, corners = puzzle.get("blank"), "columns" in self.board, shape == "triangle"

            def middle(c, r):
                return (c * half, r + c / 2) if columns else (c + r / 2, r * half)
            squares = [(c, r) for r in range(self.rows) for c in range(self.cols) if not (blank and blank[r][c] == "o")]
            wide, high = (1 / math.sqrt(3), 0.5) if columns else (0.5, 1 / math.sqrt(3))
            reach = []
            for c, r in squares:
                mx, my = middle(c, r)
                if not corners:
                    reach += [(mx - wide, my - high), (mx + wide, my + high)]
                elif (c - r) % 3 == 0:
                    reach += [(mx - 0.42, my - 0.42), (mx + 0.42, my + 0.42)]
                else:
                    reach += [middle(c + u, r + v) for u, v in ((0, -1), (1, -1), (1, 0), (0, 1), (-1, 1), (-1, 0)) if (c + u - r - v) % 3 == 0]
            xs, ys = zip(*reach, strict=True)
            x, y = (max(xs) - min(xs)) / 2 + 0.05, (max(ys) - min(ys)) / 2 + 0.05
            self.middles = [(a - (max(xs) + min(xs)) / 2, b - (max(ys) + min(ys)) / 2) for a, b in (middle(c, r) for c, r in squares)]
        self.box = (-x, -y, x, y) if shape else (0, 0, self.cols, self.rows)

    def square_at(self, x, y, inset=0.12):
        """The lettered square (column, row) that has (x, y) well inside it, `inset` from its sides; True on a board."""
        if not self.board:
            c, r = math.floor(x), math.floor(y)
            return (c, r) if (c, r) in self.white and inset <= x - c <= 1 - inset and inset <= y - r <= 1 - inset else None
        if self.board["shape"] == "round":
            r = math.hypot(x, y) / self.straight(math.atan2(x, -y))
            if not self.hole + inset < r < self.hole + self.rows - inset:
                return None
            # no letter stands where the paper prints no square (`blank`), well inside that place or not
            row, turn = self.rows - 1 - int(r - self.hole), math.atan2(x, -y) / (2 * math.pi) % 1
            return None if self.blank and self.blank[row][int(turn * self.cols) % self.cols] == "o" else True
        if self.board["shape"] == "tiles":
            at = x + self.middle[0], y + self.middle[1]
            return True if any(tiles.depth(self.cells[cell], *at) > inset for cell in self.white if cell in self.cells) else None
        if self.board["shape"] == "diamond":
            u, v = (x + y) * math.sqrt(0.5) + self.cols / 2, (y - x) * math.sqrt(0.5) + self.rows / 2
            return True if inset < u < self.cols - inset and inset < v < self.rows - inset else None
        return True if any(math.hypot(x - a, y - b) < 0.5 - inset for a, b in self.middles) else None

    def straight(self, a):
        """How much nearer the centre than its corners a ring line is at the angle `a`: 1, but on rings with `sides`."""
        if "sides" not in self.board:
            return 1
        spoke = math.pi / self.board["sides"]
        return math.cos(spoke) / math.cos(a % (2 * spoke) - spoke)

    def beside(self, side, x, y):
        """Whether (x, y) is where the labels along that side of the grid stand."""
        past = {"top": -y, "right": x - self.cols, "bottom": y - self.rows, "left": -x}[side]
        along_it, long = (x, self.cols) if side in ("top", "bottom") else (y, self.rows)
        return 0.05 < past < 0.5 and 0 < along_it < long

    def under(self, lines, fine=0.2):
        """The first lettered square that the closed `lines` cover some of, or None."""
        for points, _ in lines:
            left, top = (max(min(p[k] for p in points), self.box[k]) for k in (0, 1))
            right, foot = (min(max(p[k] for p in points), self.box[2 + k]) for k in (0, 1))
            tried = [(left + (i + 0.5) * fine, top + (j + 0.5) * fine) for i in range(int((right - left) / fine + 1)) for j in range(int((foot - top) / fine + 1))]
            middle = tuple(sum(p[k] for p in points) / len(points) for k in (0, 1))
            for x, y in [*tried, middle]:
                if (at := self.square_at(x, y)) and inside(points, x, y):
                    return at
        return None


def on_rings(puzzle, shape):
    """`shape` in the measure the rest of the art has: a plain line on a round board is held in columns clockwise from the top
    and rings in from row 0's outer edge, and one on a `tiles` board in its net's own units (board.js and tiles.js, `place`). On a
    board of `curves` every shape is in theirs: one that is no plain line comes as a group moved as a whole."""
    curved = "curves" in (puzzle.get("board") or {})
    if (puzzle.get("board") or {}).get("shape") not in ("round", "tiles") or not is_plain(shape) and not curved:
        return shape
    grid = Grid(puzzle, ())
    if not is_plain(shape):
        return {"shapes": [{k: v for k, v in shape.items() if k != "layer"}], "at": [-n for n in grid.middle],
                **({"layer": shape["layer"]} if "layer" in shape else {})}
    if puzzle["board"]["shape"] == "tiles":
        return {**shape, "points": [(x - grid.middle[0], y - grid.middle[1]) for x, y in shape["points"]]}
    turn = 2 * math.pi / grid.cols
    at = [(grid.hole + grid.rows - y, (x - ("arrow" in puzzle["board"]) / 2) * turn) for x, y in shape["points"]]
    return {**shape, "points": [(r * grid.straight(a) * math.sin(a), -r * grid.straight(a) * math.cos(a)) for r, a in at]}


def settled(shape, puzzle, white):
    """`shape` as the app draws it: level words in a gap between rows of squares, or beyond the first or last row, are moved
    off the squares they run over, and made smaller where the gap is too low for them (art.js, `settled`). `faults` measures
    words as they are written."""
    if "words" not in shape or "board" in puzzle or {"repeat", "layer"} & set(shape) or shape.get("turn"):
        return shape
    (x, y), size = shape["at"], shape["size"]
    (left, _), (right, _), *_ = points_of(shape)
    bare = {(c, r) for r, row in enumerate(puzzle.get("blank") or ()) for c, mark in enumerate(row) if mark == "s"}
    rows = {r for c, r in {*white, *bare} if left + 1e-9 < c + 1 and c < right - 1e-9}
    top, foot = max((r + 1 for r in rows if r + 1 <= y), default=-math.inf), min((r for r in rows if r >= y), default=math.inf)
    if y in (top, foot) or any(r < y < r + 1 for r in rows):
        return shape
    tail, font, line = DESCENT if TAILS & set(shape["words"]) else 0, size / CAPITAL, y + size / 2
    if line - ASCENT * font >= top - 1e-9 and line + tail * font <= foot + 1e-9:
        return shape
    fit = min(font, (foot - top - 2 * GAP_EDGE) / (ASCENT + tail))
    on = min(max(line, top + GAP_EDGE + ASCENT * fit), foot - GAP_EDGE - tail * fit)
    return {**shape, "at": [x, on - fit * CAPITAL / 2], "size": fit * CAPITAL}


def runs_out(puzzle, white):
    """{side: how many squares the puzzle's art runs out past that side of the grid}, only the sides it does, `white` being
    the squares {(x, y)} with a letter."""
    left, top, right, foot = Grid(puzzle, ()).box
    points = [p for s in puzzle.get("drawn") or [] for p in points_of(on_rings(puzzle, settled(s, puzzle, white)))]
    out = {"top": max((top - y for _, y in points), default=0), "right": max((x - right for x, _ in points), default=0),
           "bottom": max((y - foot for _, y in points), default=0), "left": max((left - x for x, _ in points), default=0)}
    return {side: by for side, by in out.items() if by > 1e-9}


def key_faults(shape, name, deep=0):
    """What is wrong with how a shape is written, before where it lies."""
    kinds = [k for k in KINDS if k in shape]
    if len(kinds) != 1:
        return [f"{name} is one of {', '.join(KINDS)}, and has {' and '.join(kinds) or 'none'}"]
    kind, out = kinds[0], []
    if odd := sorted(set(shape) - KINDS[kind] - {kind}):
        out.append(f"{name}: a shape of `{kind}` has no {', '.join(odd)}")
    if deep and "layer" in shape:
        out.append(f"{name}: `layer` is said of the whole, not of a shape in it")
    if kind == "path" and not parse_path(shape["path"]):
        out.append(f"{name}: its path is not M, L, C, Q, A and Z with plain numbers, begun by an M")
    if kind == "points" and len(shape["points"]) == 1 and set(shape) != {"points"}:
        out.append(f"a drawn dot at {shape['points'][0]} is dashed or an arrow, or says more than its place")
    if kind == "circle" and shape["circle"][2] <= 0 or kind == "ellipse" and min(shape["ellipse"][2:4]) <= 0:
        out.append(f"{name}: a round shape of no size")
    if kind in ("words", "sign") and not {"at", "size"} <= set(shape):
        out.append(f"{name}: `{kind}` need the place (`at`) and the height (`size`)")
    if shape.get("size", 1) <= 0:
        out.append(f"{name}: drawn at no size")
    if kind == "words" and shape.get("fill", "black") not in ("black", "paper"):
        out.append(f"{name}: words are black or paper")
    if "angle" in shape and shape.get("fill") != "hatch":
        out.append(f"{name}: an `angle` is a hatch's")
    if isinstance(width := shape.get("width", "bar"), str) and width not in ("thin", "bar") or not isinstance(width, str) and width <= 0:
        out.append(f"{name}: a `width` is thin, bar or a number of squares")
    if shape.get("line") is False and ("fill" not in shape or {"dashed", "width", "arrow"} & set(shape)):
        out.append(f"{name}: no line, and no fill or something said of the line")
    if again := shape.get("repeat"):
        if set(again) not in ({"times", "step"}, {"times", "turn", "about"}):
            out.append(f"{name}: a `repeat` is `times` with a `step`, or with a `turn` and what it is `about`")
    if kind == "shapes":
        if deep > 2:
            return [*out, f"{name}: shapes within shapes within shapes"]
        out += [why for k, s in enumerate(shape["shapes"], 1) for why in key_faults(s, f"{name}.{k}", deep + 1)]
        if "mirror" in shape and any("words" in s for s in within(shape)):
            out.append(f"{name}: words in a mirror")
    return out


def written_wrong(puzzle):
    """What is wrong with how the shapes of the puzzle's `drawn` are written (key_faults)."""
    return [why for k, s in enumerate(puzzle["drawn"], 1) for why in key_faults(s, f"drawn shape {k}")]


def within(shape):
    """Every shape in a group, those in its groups too."""
    return [t for s in shape["shapes"] for t in ([s] if "shapes" not in s else within(s))]


def size_of(shape):
    """How many points a shape comes to, without working them out."""
    n = 4 ** ("mirror" in shape) * (shape.get("repeat") or {}).get("times", 1)
    return n * (sum(map(size_of, shape["shapes"])) if "shapes" in shape else len(shape.get("points") or shape.get("path") or "x" * 100))


def faults(puzzle, white):
    """What is wrong with the puzzle's `drawn`, `white` being the squares {(x, y)} with a letter."""
    shapes, grid = puzzle["drawn"], Grid(puzzle, white)
    names = [f"drawn shape {k}" for k in range(1, len(shapes) + 1)]
    if out := written_wrong(puzzle):
        return out
    if sum(map(size_of, shapes)) > MOST:
        return ["the drawn art repeats itself past all measure"]
    left, top, right, foot = grid.box
    for shape, name in zip([on_rings(puzzle, s) for s in shapes], names, strict=True):
        points, layer = points_of(shape), shape.get("layer")
        if far := next(((x, y) for x, y in points if not (left - OUT <= x <= right + OUT and top - OUT <= y <= foot + OUT)), None):
            out.append(f"{name}: a drawn point ({far[0]:g}, {far[1]:g}) is off the grid by more than {OUT} squares")
            continue
        parts = laid(shape)
        for side in () if is_plain(shape) or grid.board else puzzle.get("edgeLabels") or ():
            if any(grid.beside(side, *p) for _, lines, _ in parts for ps, _ in lines for p in along(ps)):
                out.append(f"{name}: lies over the labels along the {side} edge, which take the first half square there")
        if layer:
            shown = any(not grid.square_at(x, y, 0) for x, y in points)
            if layer == "behind" and not shown:
                out.append(f"{name}: behind the squares, which hide all of it")
            if layer == "both":
                whole = [(ps, c) for one, lines, _ in parts if "fill" in one for ps, c in lines]
                if grid.board or not whole:
                    out.append(f"{name}: `both` is a filled shape with its edge in front, on a grid of squares")
                    continue
                if at := next((at for x, y in points if (at := grid.square_at(x, y, 0.35))), None):
                    out.append(f"{name}: its edge runs through the letter of square {at}")
        else:
            filled = [(ps, c) for one, lines, _ in parts if one.get("fill", "tint") != "tint" or {"words", "sign"} & set(one) for ps, c in lines if len(ps) > 2]
            if at := grid.under(filled):
                out.append(f"{name}: a fill or words over the letter of {'a square' if at is True else f'square {at}'}: "
                           "a shaded square is `marked`, a pale shape under the letters is filled `tint`, and what lies behind the squares says so in `layer`")
        if layer != "behind":
            for one, lines, scale in parts:
                if not isinstance(one.get("width"), str) and one.get("width", 0) * scale > BAR + 1e-9 \
                        and any(grid.square_at(*p) for ps, _ in lines for p in along(ps)):
                    out.append(f"{name}: a line over the squares heavier than a bar ({BAR} of a square)")
                    break
    return out


def along(points, step=0.2):
    """The places every `step` squares along a line."""
    for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
        n = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / step))
        yield from ((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1))
