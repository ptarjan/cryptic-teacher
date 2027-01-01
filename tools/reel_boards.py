"""The boards of three Listener pages whose every word goes round one shape, worked out from the few numbers a reader of the page
types (tools/tiled_pages.py, which files them): `pinwheels`, `halved` and `honeycomb`. Each gives the `board` typed by its points,
its size, and its lights by the page's own names for them."""
import math
from string import ascii_lowercase

#: How far round the square in an octagon of `pinwheels` is turned, and half an octagon's width.
TILT, HALF = math.radians(22.5), 2.0
#: From the middle of one numbered square of `halved` to the next, and half the side of one.
PITCH, INNER = 2.8, 0.65
#: The side of a square of `honeycomb`.
SIDE = 1.6


def board_of(shapes):
    """{"points", "cells", "size"} of {(column, row): corners clockwise}."""
    shapes = {at: [(round(x, 3) + 0.0, round(y, 3) + 0.0) for x, y in corners] for at, corners in shapes.items()}
    points = sorted({q for corners in shapes.values() for q in corners})
    place = {q: n for n, q in enumerate(points)}
    return {"points": [list(q) for q in points],
            "cells": [{"at": list(at), "corners": [place[q] for q in shapes[at]]} for at in sorted(shapes, key=lambda at: at[::-1])],
            "size": [max(at[k] for at in shapes) + 1 for k in (0, 1)]}


def pinwheels(rows):
    """Octagons in rows of so many each, every row in the middle of the widest, and a diamond in each gap between four of them, or
    between three where a row is shorter by one at each end. An octagon is a tilted square and the four pieces that turn about it.
    The numbers, in the squares and the diamonds, run along the rows of each in turn, and a word takes its number's cell and the
    four that touch it. Where a diamond has no fourth octagon the page prints the one piece of it that the diamond needs."""
    wide, lay = max(rows), {}
    if any((wide - n) % 2 for n in rows):
        raise ValueError("the rows of octagons do not stand over one another")
    octagons = {(c, r) for r, n in enumerate(rows) for c in range((wide - n) // 2, (wide + n) // 2)}
    edge, reach = HALF * math.tan(math.pi / 8), HALF * (math.cos(TILT) + math.sin(TILT))

    def spun(c, r, q, x, y):
        """The place (x, y) of an octagon about its middle, turned a quarter `q` times clockwise, on the page."""
        for _ in range(q):
            x, y = -y, x
        return 2 * HALF * c + x, 2 * HALF * r + y
    turn = [(1, -1), (1, 1), (-1, 1), (-1, -1)]   # the places of the four pieces: top right first, and so round
    rim = [(0, -HALF), (edge, -HALF), (HALF, -edge), (HALF, 0)]
    stop = (reach * math.sin(TILT), reach * math.cos(TILT) - HALF)
    for c, r in octagons:
        x, y = 4 * c + 1, 4 * r + 1
        lay[x, y] = [spun(c, r, q, *stop) for q in range(4)]
        for q, (dx, dy) in enumerate(turn):
            lay[x + dx, y + dy] = [spun(c, r, q, *at) for at in (*rim, stop)]
    numbered = [[(4 * c + 1, 4 * r + 1) for c in range(wide) if (c, r) in octagons] for r in range(len(rows))]
    between = []
    for r in range(len(rows) - 1):
        between.append(line := [])
        for c in range(wide - 1):
            four = [(c, r + 1), (c, r), (c + 1, r), (c + 1, r + 1)]   # each has its piece 0, 1, 2 or 3 on this diamond's side
            if len(lost := [(at, q) for q, at in enumerate(four) if at not in octagons]) > 1:
                continue
            line.append((4 * c + 3, 4 * r + 3))
            u, v, far = 2 * HALF * c + HALF, 2 * HALF * r + HALF, HALF - edge
            lay[line[-1]] = [(u, v - far), (u + far, v), (u, v + far), (u - far, v)]
            for (i, j), q in lost:
                lay[4 * i + 1 + turn[q][0], 4 * j + 1 + turn[q][1]] = [spun(i, j, q, *at) for at in rim]
    order = [at for r in range(len(rows)) for at in (*numbered[r], *(between[r] if r < len(between) else []))]
    return board_of(lay), {str(n): [*((x + dx, y + dy) for dx, dy in turn), (x, y)] for n, (x, y) in enumerate(order, 1)}


def halved(size):
    """Numbered squares in `size` [columns, rows], with a six-sided shape between each two neighbours that a line from the middle of
    one square's side to the other's cuts in half, and one piece between each outer square and the frame. A word takes its number's
    square and all that touch it: eight inside, seven at an edge and six at a corner."""
    (wide, deep), lay, lights = size, {}, {}
    far = PITCH / 2

    def put(q, i, j, x, y):
        for _ in range(q):
            x, y = -y, x
        return PITCH * i + x, PITCH * j + y
    for j in range(deep):
        for i in range(wide):
            x, y, mine = 5 * i + 2, 5 * j + 2, []
            lay[x, y] = [put(q, i, j, -INNER, -INNER) for q in range(4)]
            for q, (u, v) in enumerate([(0, -1), (1, 0), (0, 1), (-1, 0)]):   # the sides: top, right, foot, left
                if not (0 <= i + u < wide and 0 <= j + v < deep):
                    mine.append((x + 2 * u, y + 2 * v))
                    lay[mine[-1]] = [put(q, i, j, *c) for c in ((-far, -far), (far, -far), (INNER, -INNER), (-INNER, -INNER))]
                    continue
                for s in (-1, 1):   # the two halves of the shape over this side, left first as one looks out of it
                    ours = (x + 2 * u - s * v, y + 2 * v + s * u)
                    mine.append(min(ours, (ours[0] + u, ours[1] + v)))   # one place for both of the squares that it touches
                    half = [(0, -INNER), (0, INNER - PITCH), (INNER, INNER - PITCH), (far, -far), (INNER, -INNER)]
                    lay[mine[-1]] = [put(q, i, j, *c) for c in half] if s > 0 else [put(q, i, j, -a, b) for a, b in reversed(half)]
            lights[str(wide * j + i + 1)] = [*mine, (x, y)]
    return board_of(lay), lights


def names(count):
    """a, b ... z, aa, bb ... as an old page letters its clues."""
    return [ascii_lowercase[n % 26] * (n // 26 + 1) for n in range(count)]


def honeycomb(size):
    """Squares in `size` [columns, rows], cut by the thick lines of a honeycomb: each six-sided cell is two squares, one over the
    other, of an odd column, and a three-cornered half of two squares on each side of them. The honeycomb goes on from the last column
    to the first and from the foot to the top (`seam`), and the two letters either side of each thick line are the same
    (`edgesMatch`, the third thing given). The words are lettered down each line of cells, from the one at the top, broken by the
    frame or not."""
    wide, deep = size
    if wide % 4 or deep % 2:
        raise ValueError("a honeycomb that goes on over its edges has columns in fours and rows in twos")
    lay, cells, met = {}, [], []
    spot = lambda *ats: [(SIDE * x, SIDE * y) for x, y in ats]
    for c in range(0, wide, 2):
        x = 3 * c // 2
        for top in range(-(c // 2 % 2), deep - 1, 2):   # the row of its upper square: every other line of cells is half a cell up
            a, b, w, left = top % deep, top + 1, (c - 1) % wide, (x - 1) % (3 * wide // 2)
            lay[x, a], lay[x, b] = (spot((c, r), (c + 1, r), (c + 1, r + 1), (c, r + 1)) for r in (a, b))
            lay[x + 1, a] = spot((c + 1, a), (c + 2, a + 1), (c + 1, a + 1))
            lay[x + 1, b] = spot((c + 1, b), (c + 2, b), (c + 1, b + 1))
            lay[left, a] = spot((w + 1, a), (w + 1, a + 1), (w, a + 1))
            lay[left, b] = spot((w, b), (w + 1, b), (w + 1, b + 1))
            cells.append([(x, a), (x + 1, a), (x + 1, b), (x, b), (left, b), (left, a)])
            met.append([(x, b), (x, (b + 1) % deep)])
        met += [[(x + 1, r), (x + 2, r)] for r in range(deep)]
    board = {**board_of(lay), "seam": [SIDE * wide, SIDE * deep],
             "bars": [[*a, *b] for a, b in met if abs(a[1] - b[1]) < 2]}   # the thick lines inside the frame
    return board, dict(zip(names(len(cells)), cells, strict=True)), [[list(a), list(b)] for a, b in met]
