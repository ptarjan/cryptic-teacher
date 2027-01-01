"""The cells of a `tiles` board (docs/PUZZLE_FORMAT.md): the corners of each, and what is wrong with a puzzle on one.

corners() works out what web/app/tiles.js draws, net for net; tests/test_tiles.py holds the two together. Lengths are in
squares, x to the right and y down.
"""
import itertools
import math
import re

import curves
import groups
import nets
import ring_lights
import square_values
from curves import area, depth
from curves import sides as _sides
from groups import entry_id

TOUCH = 0.02  # how far apart two typed sides may lie and still be one (web/app/tiles.js TOUCH)
#: The keys of each net beyond `shape`, `net` and `bars`, those it cannot do without first. "" is a board typed by corners, and
#: "curves" one typed by the curves its cells lie between.
KEYS = {"crossed": ((), ("numberSide", "rim")), "bricks": (("offsets",), ("width",)), "web": (("sides",), ()),
        "skew": (("lean",), ()), "pentagon": ((), ()), "halves": ((), ("cut",)), "": (("points", "cells"), ("seam",)), "curves": (("curves", "cells"), ()), **nets.KEYS}
HALVES = {"/": ([(0, 0), (1, 0), (0, 1)], [(1, 0), (1, 1), (0, 1)]),
          "\\": ([(0, 0), (1, 1), (0, 1)], [(0, 0), (1, 0), (1, 1)]),
          "down": ([(0, 0), (.5, 0), (.5, 1), (0, 1)], [(.5, 0), (1, 0), (1, 1), (.5, 1)]),
          "across": ([(0, 0), (1, 0), (1, .5), (0, .5)], [(0, .5), (1, .5), (1, 1), (0, 1)])}


def _crossed(x, y, cols, rows, board):
    h, (cx, cy) = board.get("numberSide", 1) / 2, (x + .5, y + .5)
    if x % 2 and y % 2:
        return [(cx + a, cy + b) for a, b in ((-h, -h), (h, -h), (h, h), (-h, h))]
    if x % 2 == y % 2:
        return None
    flip = x % 2 == 0
    at, last = (x, cols - 1) if flip else (y, rows - 1)
    out = []
    for s in (-1, 1):
        rim = at == (0 if s < 0 else last)
        across, along = (-.5, .5) if rim else (-h, 1 - h)
        out += [(s, 0), (-s * across, s * along), (s * across, s * along)]
    return [(cx + b, cy + a) for a, b in reversed(out)] if flip else [(cx + a, cy + b) for a, b in out]


def _bricks(x, y, cols, rows, board):
    a, width = x + board["offsets"][y], board.get("width")
    b = a + 1
    if width:
        a, b = max(0, a), min(width, b)
    return [(a, y), (b, y), (b, y + 1), (a, y + 1)] if b - a > .01 else None


def _web(x, y, cols, rows, board):
    n, half = rows - y, math.pi / board["sides"]
    if x >= board["sides"] * n:
        return None
    one, turn = 2 * math.tan(half), 2 * half * (x // n)
    start, inner = (x % n - n / 2) * one, (n - 1) * one / 2

    def point(a, r):
        return a * math.cos(turn) + r * math.sin(turn), a * math.sin(turn) - r * math.cos(turn)
    a, b = (max(-inner, min(inner, v)) for v in (start, start + one))
    return [point(start, n), point(start + one, n), point(b, n - 1), *([point(a, n - 1)] if b - a > .01 else [])]


def _skew(x, y, cols, rows, board):
    falls, moves = board["lean"]
    return [(u + v * moves, v + u * falls) for u, v in ((x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1))]


def _pentagon(x, y, cols, rows, board):
    a = math.sqrt(2)
    e, m = a * (math.sqrt(7) - 1) / 6, a / 2
    part = {(0, 0): [(-m, -m), (0, e - a), (m, -m), (e, 0), (-e, 0)], (1, 0): [(m, -m), (a, -e), (a, e), (m, m), (e, 0)],
            (0, 1): [(-m, m), (-a, e), (-a, -e), (-m, -m), (-e, 0)], (1, 1): [(m, m), (0, a - e), (-m, m), (-e, 0), (e, 0)]}
    i, j = x // 2, y // 2
    return [((i - j) * a + u, (i + j) * a + v) for u, v in part[x % 2, y % 2]]


def _halves(x, y, cols, rows, board):
    cut = board.get("cut", ["/"])
    return [(x // 2 + u, y + v) for u, v in HALVES[cut[(x // 2 + y) % len(cut)]][x % 2]]


NETS = {"crossed": _crossed, "bricks": _bricks, "web": _web, "skew": _skew, "pentagon": _pentagon, "halves": _halves,
        **nets.NETS}


def typed(board):
    """[((x, y), points)] of the cells typed corner by corner, each as often as it is repeated."""
    return [((cell["at"][0] + on[0], cell["at"][1] + on[1]), [lay(board["points"][n]) for n in cell["corners"]])
            for cell in board["cells"] for on, lay in curves.copies(cell)]


def corners(board, cols, rows):
    """{(x, y): its corners, clockwise} of the cells the board has."""
    if "curves" in board:
        return curves.cells(board)
    if "net" not in board:
        return dict(typed(board))
    cells = {(x, y): NETS[board["net"]](x, y, cols, rows, board) for y in range(rows) for x in range(cols)}
    return {at: points for at, points in cells.items() if points}


def span_fault(puzzle, squares, label):
    """A light named "Aa-Af" by the line it is in and the two lines across it where it starts and ends, each letter printed
    beside the board (Listener 2095): "" where those are its squares, else what is wrong. None for any other label: three
    letters, each printed once outside the squares, the first of them twice in the label."""
    m = re.fullmatch(r"([A-Za-z])([A-Za-z])[-\u2013\u2014]\1([A-Za-z])", label or "")
    if not m:
        return None
    size = puzzle["dimensions"]
    has = corners(puzzle["board"], size["cols"], size["rows"])
    points = [q for cell in has.values() for q in cell]
    low, high = ([pick(q[k] for q in points) for k in (0, 1)] for pick in (min, max))
    beside = {}
    for shape in puzzle.get("drawn") or ():
        if shape.get("words") in m.groups() and "at" in shape:   # art is measured from the board's middle
            at = [shape["at"][k] + (low[k] + high[k]) / 2 for k in (0, 1)]
            beside.setdefault(shape["words"], []).append([None if low[k] <= at[k] <= high[k] else k for k in (0, 1)] + at)
    if set(beside) != set(m.groups()) or any(len(found) != 1 for found in beside.values()):
        return None
    middle = {at: [sum(q[k] for q in cell) / len(cell) for k in (0, 1)] for at, cell in has.items()}
    near = lambda a, b: abs(a - b) < 0.05
    along, (first, last) = beside[m[1]][0], (beside[m[n]][0] for n in (2, 3))
    k = 1 if along[0] == 0 and along[1] is None else 0 if along[1] == 1 and along[0] is None else None   # a row's letter is level with it
    if k is None or any(end[k] != k or end[1 - k] is not None for end in (first, last)):
        return f"{label!r} is not a row by its letter and two columns by theirs, or the other way"
    line = sorted((mid[1 - k], at) for at, mid in middle.items() if near(mid[k], along[2 + k]))
    ends = first[3 - k], last[3 - k]
    meant = [at for far, at in line if min(ends) - 0.05 < far < max(ends) + 0.05]
    if ends[0] > ends[1]:
        meant.reverse()
    return "" if list(squares) == meant else f"its squares are not those {label!r} names by the letters beside the board"


def shared(one, two):
    """The length of the longest piece of side two cells have in common, 0 for none."""
    best = 0
    for (ax, ay), (bx, by) in _sides(one):
        long = math.hypot(bx - ax, by - ay)
        if not long:
            continue
        ux, uy = (bx - ax) / long, (by - ay) / long
        for side in _sides(two):
            along, off = zip(*(((x - ax) * ux + (y - ay) * uy, (y - ay) * ux - (x - ax) * uy) for x, y in side))
            if max(map(abs, off)) <= TOUCH:
                best = max(best, min(long, max(along)) - max(0, min(along)))
    return best if best > 2 * TOUCH else 0


def _crosses(points):
    """Whether two sides of a cell cross."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return any(side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0
               for (a, b), (c, d) in itertools.combinations(_sides(points), 2))


def overlap(one, two):
    """Whether two cells lie over each other, seen at the middle of a fine mesh laid on what their boxes share."""
    box = [(max(min(q[k] for q in one), min(q[k] for q in two)), min(max(q[k] for q in one), max(q[k] for q in two)))
           for k in (0, 1)]
    if any(b - a <= 3 * TOUCH for a, b in box):
        return False
    (left, right), (top, foot) = box
    return any(min(depth(one, x, y), depth(two, x, y)) > TOUCH for i in range(1, 12) for j in range(1, 12)
               for x, y in [(left + (right - left) * i / 12, top + (foot - top) * j / 12)])


def size_fault(board, cols, rows):
    """Why the numbers of a net do not fit a grid of `cols` by `rows`, or None."""
    net = board.get("net")
    if net == "crossed" and not (cols % 2 and rows % 2):
        return f"a crossed board has an odd number of rows and columns, not {cols}x{rows}"
    if net == "bricks" and len(board["offsets"]) != rows:
        return f"{len(board['offsets'])} offsets for {rows} rows"
    if net == "web" and cols != board["sides"] * rows:
        return f"a web of {board['sides']} sides and {rows} rings has {board['sides'] * rows} columns, not {cols}"
    if net == "skew" and not any(board["lean"]):
        return "a skew board that does not lean"
    if net == "pentagon" and (cols % 2 or rows % 2):
        return f"four pentagons to a hexagon are two rows by two columns, not {cols}x{rows}"
    if net == "halves" and cols % 2:
        return f"halves are two columns to a square, not {cols} columns"
    return nets.size_fault(board, cols, rows) if net in nets.NETS else None


def follows(board, has, a, b, ring=False):
    """Whether cell `b` comes after `a` in a light: they share a side, or the net has a rule of its own (nets.steps). In a light
    that goes round to where it began (`ring`) it is enough that they touch at a corner, and it goes on over the board's edge to
    the other where they meet (`seam`)."""
    if ring and "seam" in board:
        wide, deep = board["seam"]
        rest = {k: v for k, v in board.items() if k != "seam"}
        return any(follows(rest, {a: has[a], b: [(x + i * wide, y + j * deep) for x, y in has[b]]}, a, b, ring)
                   for i in (0, -1, 1) for j in (0, -1, 1))
    own = nets.steps(a, b, board)
    if own is not None or shared(has[a], has[b]):
        return own is not False
    return ring and any(depth(two, x, y) >= -TOUCH for one, two in ((has[a], has[b]), (has[b], has[a])) for x, y in one)


def goes_on(puzzle, at, way):
    """Whether cell `at` has one before or after it along its row (`way` "across") or its column, which it shares a side with and no
    bar shuts off: a light of that one cell would be part of a longer run."""
    board, size, (x, y) = puzzle["board"], puzzle["dimensions"], at
    blank = puzzle.get("blank") or ()
    has = {(u, v): q for (u, v), q in corners(board, size["cols"], size["rows"]).items() if not (blank and blank[v][u] == "o")}
    shut = {frozenset(((a, b), (c, d))) for a, b, c, d in board.get("bars") or ()}
    near = [(x - 1, y), (x + 1, y)] if way == "across" else [(x, y - 1), (x, y + 1)]
    return at in has and any(to in has and frozenset((at, to)) not in shut and follows(board, has, *sorted((at, to))) for to in near)


def _typed_faults(board, cols, rows):
    """What is wrong with cells typed corner by corner."""
    if any("corners" not in cell or "in" in cell for cell in board["cells"]):
        return ["a cell typed by its points has its `corners`"]
    if why := curves.step_fault(board["cells"]):
        return [why]
    used = [n for cell in board["cells"] for n in cell["corners"]]
    if lost := sorted({n for n in used if n >= len(board["points"])}):
        return [f"no point {lost[0]} among {len(board['points'])}"]
    out = [f"point {n} is no cell's corner" for n in range(len(board["points"])) if n not in used]
    if "seam" in board and any(abs(max(q[k] for q in board["points"]) - min(q[k] for q in board["points"]) - board["seam"][k]) > TOUCH for k in (0, 1)):
        out.append("a board whose edges meet (`seam`) is as wide and as deep as it says")
    seen, cells = set(), typed(board)
    for (x, y), points in cells:
        if not (0 <= x < cols and 0 <= y < rows):
            out.append(f"the cell ({x}, {y}) is off the {cols}x{rows} grid")
        if (x, y) in seen:
            out.append(f"two cells are typed at ({x}, {y})")
        seen.add((x, y))
        if _crosses(points) or area(points) < TOUCH:
            out.append(f"the corners of ({x}, {y}) do not go once round it, clockwise")
    return out or [f"the cells {a} and {b} lie over each other" for (a, one), (b, two) in itertools.combinations(cells, 2)
                   if overlap(one, two)]


def numbered(puzzle, run):
    """Whether `run` is every square the page numbers, 1, 2, 3 ... in order. Letters read that way are no path over the
    board: the word square in the thirty-six numbered squares of Listener 1353, no two of which share a side."""
    labels = {(x, y): text for y, row in enumerate(puzzle["squareLabels"]) for x, text in enumerate(row) if text}
    return [labels.get(at) for at in run] == [str(n) for n in range(1, len(labels) + 1)]


#: "The shaded areas in the grid, read downwards, taking them in clockwise order round the grid, reveal ..." (Listener 2766).
SHADED_ROUND = re.compile(r"\bshaded\s+(?:areas|groups|regions)\b[^.;]*\bread\s+downwards\b[^.;]*\bin\s+clockwise\s+order\s+round\s+the\s+grid\b", re.I)


def shaded_round(puzzle, has, run):
    """Whether `run` is the page's shaded areas as its preamble has them read (SHADED_ROUND): every shaded square once, each area
    whole before the next and from its top down, and the areas once clockwise round the grid. Two areas share no side, so the step
    from one to the next is no path over the board; a step inside one is, and faults() holds it to be."""
    shaded = {(m["x"], m["y"]) for m in puzzle.get("marked") or [] if m.get("shaded")}
    if not SHADED_ROUND.search(" ".join((puzzle.get("preamble") or "").split())) or len(run) != len(shaded) or set(run) != shaded or not shaded <= set(has):
        return False
    def middle(points):
        return [sum(p[k] for p in points) / len(points) for k in (0, 1)]
    at, areas = {cell: middle(has[cell]) for cell in run}, [[run[0]]]
    for a, b in itertools.pairwise(run):
        if follows(puzzle["board"], has, a, b, False):
            areas[-1].append(b)
        else:
            areas.append([b])
    if len(areas) < 3 or any(follows(puzzle["board"], has, a, b, False) for one, two in itertools.combinations(areas, 2) for a in one for b in two):
        return False   # two areas have no way round, and one area read in two parts is not whole
    if any(at[a][1] >= at[b][1] for area_ in areas for a, b in itertools.pairwise(area_)):
        return False
    cx, cy = middle([p for points in has.values() for p in points])
    turns = [math.atan2(y - cy, x - cx) for x, y in (middle([at[c] for c in area_]) for area_ in areas)]   # y runs down: clockwise grows
    steps = [(b - a) % math.tau for a, b in itertools.pairwise([*turns, turns[0]])]
    return all(steps) and abs(sum(steps) - math.tau) < 1e-6


#: "... part of a quotation ... begun in two of the perimeter lines" (Listener 3186).
PERIMETER_LINES = re.compile(r"\bperimeter\s+lines\b", re.I)


def side_line(puzzle, has, run):
    """Whether `run` is one whole side of the board, every cell of its outermost row or column and in order, on a page whose
    preamble speaks of its perimeter lines (PERIMETER_LINES): on a net of points they meet only at corners."""
    if not PERIMETER_LINES.search(" ".join((puzzle.get("preamble") or "").split())):
        return False
    for k in (0, 1):
        for edge in (min(at[k] for at in has), max(at[k] for at in has)):
            if run == sorted(at for at in has if at[k] == edge):
                return len(run) > 1
    return False


def between_numbers(puzzle, e):
    """Whether light `e` is labelled by the two numbers printed at its ends ("27-29") and runs straight between them: along a row, a
    column or, as the preamble of Listener 1602 has it, a diagonal, whose squares touch only at a corner."""
    run, labels = groups.cells(e), puzzle["squareLabels"]
    ends = [labels[y][x] if 0 <= y < len(labels) and 0 <= x < len(labels[y]) else "" for x, y in (run[0], run[-1])]
    steps = {(c - a, d - b) for (a, b), (c, d) in itertools.pairwise(run)}
    return all(ends) and e.get("label") == "-".join(ends) and len(steps) == 1 and max(map(abs, next(iter(steps)))) == 1


def past_numbers(puzzle, e):
    """Whether light `e` is labelled by three numbers printed in its cells ("25-37-47", Listener 1214): at its first, at one it goes through and at its last."""
    run, labels = groups.cells(e), puzzle["squareLabels"]
    printed = [labels[y][x] for x, y in run if 0 <= y < len(labels) and 0 <= x < len(labels[y])]
    names = (e.get("label") or "").split("-")
    return len(names) == 3 and all(names) and len(printed) == len(run) > 2 and [printed[0], printed[-1]] == names[::2] and names[1] in printed[1:-1]


def faults(puzzle):
    """What is wrong with a puzzle on a `tiles` board: keys that are not its net's, numbers that do not fit the grid, typed
    cells that are no cells, a light, letter, number or mark where there is no cell, and a step of a light or a bar
    between cells that share no side (a light may go from cube to cube of a page of their nets, and over a side of a solid printed flat: nets.cubes_apart, nets.folded_apart)."""
    board, cols, rows = puzzle["board"], puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    net = board.get("net") or ("curves" if "curves" in board else "")
    needed, more = KEYS[net]
    name = f"a board typed by {net or 'corners'}" if "net" not in board else f"a {net} board"
    out = [f"{name} has no {key}" for key in sorted(set(board) - {"shape", "net", "bars", *needed, *more})]
    out += [f"{name} says its {key}" for key in needed if key not in board]
    if not out and (why := size_fault(board, cols, rows)):
        out = [why]
    if puzzle.get("bars"):
        out.append("a board of tiles has its bars in `board`")
    if not out and "net" not in board:
        out = curves.faults(board, cols, rows) if net else _typed_faults(board, cols, rows)
    if not out and net == "globe" and not nets.GLOBE.search(puzzle.get("preamble") or ""):
        out = ["the preamble does not say that the two maps are the hemispheres of one globe"]
    if out:
        return out
    cells, blank = corners(board, cols, rows), puzzle.get("blank") or []
    empty = {(x, y) for y, row in enumerate(blank) for x, ch in enumerate(row) if ch == "o"}
    out += [f"the blank cell ({x}, {y}) is none of the board's" for x, y in sorted(empty - set(cells))]
    has = {at: points for at, points in cells.items() if at not in empty}
    lights = [(entry_id(e), groups.cells(e)) for e in puzzle["entries"]]
    lights += [(f"unclued light {n}", [(c["x"], c["y"]) for c in u["cells"]]) for n, u in enumerate(puzzle.get("unclued") or [], 1)]
    used = [(who, at) for who, run in lights for at in run]
    used += [(what, (m["x"], m["y"])) for key, what in (("marked", "a mark"), ("printed", "a printed letter")) for m in puzzle.get(key) or []]
    used += [(f"label {text!r}", (x, y)) for y, row in enumerate(puzzle["squareLabels"]) for x, text in enumerate(row) if text]
    out += [f"{who}: the board has no cell ({x}, {y})" for who, (x, y) in used if (x, y) not in has]
    paths = lights[:len(puzzle["entries"])] + [(who, run) for who, run in lights[len(puzzle["entries"]):]
                                               if not numbered(puzzle, run)]
    apart = {who for who, run in paths[len(puzzle["entries"]):] if all(at in has for at in run) and (shaded_round(puzzle, has, run) or side_line(puzzle, has, run))}
    diagonal = {entry_id(e) for e in puzzle["entries"] if between_numbers(puzzle, e)}
    drawn = ring_lights.rule_of(puzzle)
    if drawn.get("way") == "path":   # one drawn path leaves the squares it goes round and comes back: ring_lights.path_faults holds it
        apart |= {entry_id(e) for e in puzzle["entries"]} - set(drawn.get("told", ()))
    # cards lie apart, and a light may skip some; where the page lists each light's cells, its `route` says them, side by side or not
    for k, (who, run) in enumerate(paths if puzzle.get(square_values.KEY) != "card" and puzzle.get("lightPaths") != "listed" else ()):
        if who in apart:
            continue   # shaded_round asks how its squares go on within each shaded area, and a side's only go along it
        if k >= len(puzzle["entries"]) and all(a in has and b in has and follows(board, has, a, b) for a, b in itertools.pairwise(run)):
            continue   # the lights go round, and this one that has no clue goes on from cell to cell
        about = ring_lights.round_it(puzzle, run)   # the cells of a light that goes round, the one inside them left out
        if about and k < len(puzzle["entries"]) and puzzle["entries"][k].get("solution") and drawn.get("way") == "any":
            run = ring_lights.clockwise(run, drawn)   # once solved its cells are in its answer's order, letters in any: the same cells are held
        steps = [(run[-1], at) for at in run[:-1]] if about and ring_lights.round_centre(puzzle, run) else itertools.pairwise([*about, about[0]] if about else run)
        out += [f"{who}: {a} to {b} share no side" for a, b in steps
                if a in has and b in has and not follows(board, has, a, b, bool(about) or who in diagonal) and not nets.cubes_apart(puzzle, a, b) and not nets.folded_apart(puzzle, a, b)]
    names = nets.named(board, cols, rows)
    out += [f"{entry_id(e)}: its label is the board's own light {e['label']}, and its cells are not"
            for e in puzzle["entries"] if e.get("label") in names and groups.cells(e) != names[e["label"]]]
    bars = [((x, y), (u, v)) for x, y, u, v in board.get("bars") or []]
    out += [f"the bar {a} to {b} is not between two cells that share a side" for a, b in bars
            if a not in has or b not in has or a == b or not follows(board, has, a, b)]
    if len({frozenset(pair) for pair in bars}) < len(bars):
        out.append("one bar is given twice")
    return out


def hand_runs(dealt):
    """{(hand, suit 0-3): the squares of its row} of the four hands `cardHands` counts: North's suits are the top four rows, West's and
    East's the next, side by side, and South's the last."""
    first = {"North": (0, 0), "West": (0, 4), "East": (max(dealt["West"]), 4), "South": (0, 8)}
    return {(hand, s): [(x + k, y + s) for k in range(many)] for hand, (x, y) in first.items() for s, many in enumerate(dealt[hand])}


def hands_fault(puzzle):
    """Why `cardHands` is not the diagram's, or None: thirteen cards to a hand and to a suit, and each row of them one light, with a clue or none."""
    dealt = puzzle["cardHands"]
    if any(sum(rows) != 13 for rows in dealt.values()) or any(sum(of) != 13 for of in zip(*dealt.values(), strict=True)):
        return "cardHands: a hand or a suit has not thirteen cards"
    lit = [groups.cells(e) for e in puzzle.get("entries") or []] + [[(c["x"], c["y"]) for c in u["cells"]] for u in puzzle.get("unclued") or []]
    if sorted(lit) != sorted(hand_runs(dealt).values()):
        return "cardHands: its lights are not the suits of the hands, one to a row"
    return None
