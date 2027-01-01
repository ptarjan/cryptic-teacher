"""The nets of a `tiles` board (docs/PUZZLE_FORMAT.md) that are a figure of their own and no plain lattice: `diamonds`,
`isometric`, `shield`, `dome`, `circles` and `globe`. Each is one function that gives the corners of the cell at a place of the rows
and columns, or None where the board has none. web/app/nets.js works out the same corners; tests/test_nets.py holds the two
together, and tools/tiles.py has the other nets and the checks. Lengths are in squares, x to the right and y down.

A net also says what the shape of its cells does not: which cells follow each other in a light though they share no side
(`steps`), and the lights the figure itself names (`named`)."""
import itertools
import math
import re

COS = math.sqrt(3) / 2


# ---------- diamonds in squares: three columns by three rows to a square, the diamond in the middle

SIDE = 2   # a square's side
_PARTS = {(1, 1): [(1, 0), (2, 1), (1, 2), (0, 1)], (0, 0): [(0, 0), (1, 0), (0, 1)], (2, 0): [(1, 0), (2, 0), (2, 1)],
          (2, 2): [(2, 1), (2, 2), (1, 2)], (0, 2): [(0, 1), (1, 2), (0, 2)]}


def diamonds(x, y, cols, rows, board):
    part = _PARTS.get((x % 3, y % 3))
    return part and [(x // 3 * SIDE + u, y // 3 * SIDE + v) for u, v in part]


# ---------- a solid of cubes seen from above its south-west corner

def solid(board):
    """(columns west to east, rows north to south, the highest pile) of an `isometric` board's `heights`."""
    heights = board["heights"]
    return len(heights[0]), len(heights), max(map(max, heights))


def face(x, y, board):
    """("south" | "west" | "plan", column, row) of the face at a place: three grids one under the other, a row left between."""
    wide, deep, high = solid(board)
    for name, top, across, down in (("south", 0, wide, high), ("west", high + 1, deep, high), ("plan", 2 * high + 2, wide, deep)):
        if top <= y < top + down and x < across:
            return name, x, y - top
    return None


def isometric(x, y, cols, rows, board):
    at, heights = face(x, y, board), board["heights"]
    if not at:
        return None
    wide, deep, high = solid(board)
    name, i, j = at

    def point(east, north, up):
        return COS * (east - north), -(east + north) / 2 - up
    if name == "plan":
        north, up = deep - j, heights[j][i]
        return up and [point(i, north, up), point(i + 1, north, up), point(i + 1, north - 1, up), point(i, north - 1, up)] or None
    foot = high - 1 - j
    if name == "south":
        at = [r for r in range(deep) if heights[r][i] > foot]
        if not at:
            return None
        north = deep - 1 - at[-1]
        return [point(i, north, foot + 1), point(i + 1, north, foot + 1), point(i + 1, north, foot), point(i, north, foot)]
    at = [c for c in range(wide) if heights[i][c] > foot]
    if not at:
        return None
    north = deep - i
    return [point(at[0], north, foot + 1), point(at[0], north - 1, foot + 1), point(at[0], north - 1, foot), point(at[0], north, foot)]


# ---------- a shield: columns that bend to the middle line

CURVE = 4   # straight pieces to a row of a curve


def _bend(k, down, cols, tips):
    """How far from the left the line `k` lines in from the edge stands, `down` rows under the squares: an arc, upright at its top."""
    far, deep = cols / 2 - k, tips[k]
    radius = (deep * deep + far * far) / (2 * far)
    return k + radius - math.sqrt(max(0, radius * radius - down * down))


def shield(x, y, cols, rows, board):
    straight, tips, mid = board["straight"], board["tips"], cols // 2
    if y < straight:
        return [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
    j, k = y - straight, min(x, cols - 1 - x)
    inmost = max(n for n, tip in enumerate(tips) if tip > j)
    halved = j < board.get("split", 0)
    if k == mid if halved else inmost <= k < mid:
        return None

    def line(n, turned=False):
        got = [(_bend(n, j + i / CURVE, cols, tips), y + i / CURVE) for i in range(CURVE + 1)]
        return [(cols - u, v) for u, v in got] if turned else got
    if halved and k >= inmost:   # the middle line parts this row's middle cell in two
        middle = [(cols / 2, y + i / CURVE) for i in range(CURVE + 1)]
        left, right = (line(k), middle) if x < mid else (middle, line(k, True))
    elif k == mid:
        left, right = line(inmost), line(inmost, True)
    elif x < mid:
        left, right = line(k), line(k + 1)
    else:
        left, right = line(k + 1, True), line(k, True)
    return _once([left[0], *right, *left[:0:-1]])


def _once(points):
    """`points` without one that repeats the one before it, round the cell."""
    return [q for i, q in enumerate(points) if math.dist(q, points[i - 1]) > 1e-6]


# ---------- a dome of rings over a body of squares

def dome(x, y, cols, rows, board):
    names, rings, spaces, (out, hub) = board["sectors"], board["layers"], board["spaces"], board["radius"]
    each, middle = len(names) // spaces, cols / 2
    if y > rings:
        tops = _tops(rows, board)
        return [(x, tops[y]), (x + 1, tops[y]), (x + 1, tops[y + 1]), (x, tops[y + 1])]
    if x >= len(names) or y == rings and x % each:
        return None

    def arc(radius, wide):
        turns = [math.pi * (x + i / 2) / len(names) for i in range(2 * wide + 1)]
        return [(middle - radius * math.cos(t), out - radius * math.sin(t)) for t in turns]
    if y == rings:
        return [(middle, out), *arc(hub, each)]
    deep = (out - hub) / rings
    return [*arc(out - y * deep, 1), *reversed(arc(out - (y + 1) * deep, 1))]


def _tops(rows, board):
    """How far down each row of the body begins, by its row of the grid, and the foot of the last."""
    rings, heights = board["layers"], board.get("heights") or [1] * (rows - board["layers"] - 1)
    out = {rings + 1: board["radius"][0]}
    for i, high in enumerate(heights, rings + 1):
        out[i + 1] = out[i] + high
    return out


# ---------- circles in layers about one in the middle, joined by lines

ROUND = 0.46   # a circle's radius


def spot(x, y, board):
    """The middle of the circle at place `x`, clockwise, of layer `y`: `sides` corners to a layer, the first at the top."""
    if not y:
        return 0.0, 0.0
    sides = board["sides"]
    apart = 1.15 / math.cos(math.pi / sides)   # from layer to layer, along an edge

    def corner(k):
        turn = 2 * math.pi * k / sides
        return apart * y * math.sin(turn), -apart * y * math.cos(turn)
    (a, b), (c, d), part = corner(x // y), corner(x // y + 1), x % y / y
    return a + (c - a) * part, b + (d - b) * part


def circles(x, y, cols, rows, board):
    if x >= max(1, board["sides"] * y):
        return None
    u, v = spot(x, y, board)
    return [(u + ROUND * math.sin(math.pi * i / 12), v - ROUND * math.cos(math.pi * i / 12)) for i in range(24)]


def linked(one, two, board):
    """Whether a line joins two circles: neighbours in a layer, and from layer to layer the two (at an edge three) nearest."""
    (x, y), (u, v) = sorted((one, two), key=lambda at: at[1])
    sides = board["sides"]
    if y == v:
        return x != u and (x - u) % (sides * y) in (1, sides * y - 1)
    if v != y + 1:
        return False
    if not y:
        return True
    if board.get("joins") == "edges":
        return x % y == 0 and u == x // y * v
    side, i = divmod(x, y)
    near = {side * v + i, side * v + i + 1} | ({side * v - 1} if not i else set())
    return u in {n % (sides * v) for n in near}


# ---------- a globe as two round maps side by side, a pole in the middle of each

POLE, RING, APART = 1.9, 1.2, 0.6   # a pole's radius, how deep a ring is, and the room between the maps
PIECES = 3   # straight pieces to the arc of a cell
#: What the preamble of such a page says: the lights go on from one map to the other.
GLOBE = re.compile(r"\bterrestrial\s+globe\b[^.]*\bhemispheres\b", re.IGNORECASE)
#: "The diagram shows the 'nets' of the thirty-six cubes overlapping at the common faces with the 'bottom' faces omitted" (Listeners 2419, 2524):
#: a cube is its top square and the four about it, and the next cube's top is two squares on.
CUBES = re.compile(r"\bnets\b[^.]*\bcubes\b[^.]*\bcommon\s+faces\b[^.]*\bbottom\b[^.]*\bomitted\b", re.IGNORECASE)


def cubes_apart(puzzle, a, b):
    """Whether `b` is the same face as `a` of the next cube along a row or a column, on a page that draws its cubes' nets."""
    return sorted(abs(p - q) for p, q in zip(a, b)) == [0, 2] and bool(CUBES.search(puzzle.get("preamble") or ""))


#: "The puzzle is constructed on the surface of an icosahedron, flattened in the diagram" (Listener 2443).
ICOSAHEDRON = re.compile(r"\bconstructed\s+on\s+the\s+surface\s+of\s+an\s+icosahedron\b[^.]*\bflattened\b", re.IGNORECASE)


class Icosahedron:
    """The twenty faces of an icosahedron, each side cut in three: five faces point up out of a belt of ten, and five hang down from it.
    `cells` is {(x, y): its three corners, clockwise on the page}, x counted in half sides; the corners are points (x, y) of the page,
    and `folded` is the point of the solid that one is, which the page prints up to five times."""
    def __init__(self):
        self.cells = {}
        for y in range(9):
            faces = [(6 + 6 * i, y) for i in range(5)] if y < 3 else [(3 + 6 * i, 8 - y) for i in range(5)]
            for x in range(6 - y, 36 - y) if 3 <= y < 6 else [x for middle, half in faces for x in range(middle - half, middle + half + 1)]:
                self.cells[x, y] = [(x - 1, y), (x + 1, y), (x, y + 1)] if (x + y) % 2 else [(x, y), (x + 1, y + 1), (x - 1, y + 1)]
        self.sides = {}
        for at, corners in self.cells.items():
            for side in itertools.combinations(map(self.folded, corners), 2):
                self.sides.setdefault(frozenset(side), []).append(at)

    @staticmethod
    def folded(point):
        x, y = point
        if 3 <= y <= 6:
            return (x - (6 - y)) % 30, y   # the belt's two ends meet
        k, middle = (y, 6) if y < 3 else (9 - y, 3)   # one of the five faces round a point, which is that point `k` steps off
        face = min(range(5), key=lambda i: abs(x - middle - 6 * i))
        return ((face * 2 * k + x - middle - 6 * face + k) % (10 * k) if k else 0), y

    def beyond(self, at, *corners):
        """The cell over the side of `at` between two of its corners, on the solid."""
        one, two = self.sides[frozenset(map(self.folded, corners))]
        return two if at == one else one

    def spiral(self, start, pole, clockwise, black):
        """The cells from `start` round the corner `pole`, seen from outside: round each level until a black cell or the level's first
        stands in the way, then over the base of the last to the level below, as long as there is one."""
        far, todo = {self.folded(pole): 0}, [self.folded(pole)]
        for one in todo:   # how many sides each point is from the pole
            for side in self.sides:
                for two in side - {one} if one in side else ():
                    if two not in far:
                        far[two] = far[one] + 1
                        todo.append(two)
        run = [start]
        while True:
            at, corners = run[-1], self.cells[run[-1]]
            away = [far[self.folded(q)] for q in corners]
            odd = next(i for i in range(3) if away.count(away[i]) == 1)   # the corner over the base, or under it
            tip, after, before = (corners[(odd + i) % 3] for i in range(3))
            on_base = away[odd] == min(away)
            on = self.beyond(at, tip, before if on_base == clockwise else after)
            if on in run or on in black:
                if not on_base or (on := self.beyond(at, after, before)) in run or on in black:
                    return run
            run.append(on)


def folded_apart(puzzle, a, b):
    """Whether `a` and `b` share a side of the solid that the page prints flat, and not one of the page's."""
    if (puzzle.get("board") or {}).get("net") or not ICOSAHEDRON.search(puzzle.get("preamble") or ""):
        return False
    solid = Icosahedron()
    return any({a, b} == set(pair) for pair in solid.sides.values())


def globe(x, y, cols, rows, board):
    """Row 0 is the left map's pole and the rows after it its rings outwards, then the right map's rings inwards and its pole. A column
    is one stretch of longitude over both, and the next column lies anticlockwise on the left map and clockwise on the right."""
    left, right = board["hemispheres"]
    west, rim = y <= left, POLE + RING * left
    if y in (0, rows - 1) and x:
        return None
    middle = 0 if west else rim + APART + POLE + RING * right
    from_pole = y if west else rows - 1 - y
    one = 360 / cols
    start = board["turn"][0] + one * (cols - 1 - x) if west else board["turn"][1] + one * (x - 1)

    def arc(radius, pieces):
        turns = [math.radians(start + one * i / PIECES) for i in range(pieces + 1)]
        return [(middle + radius * math.sin(t), -radius * math.cos(t)) for t in turns]
    if not from_pole:
        return arc(POLE, cols * PIECES - 1)
    return [*arc(POLE + RING * from_pole, PIECES), *reversed(arc(POLE + RING * (from_pole - 1), PIECES))]


# ---------- what the checks ask

#: {net: its corners(x, y, cols, rows, board)}.
NETS = {"diamonds": diamonds, "isometric": isometric, "shield": shield, "dome": dome, "circles": circles, "globe": globe}
#: The keys of each beyond `shape`, `net` and `bars`: those it cannot do without, and the others.
KEYS = {"diamonds": ((), ()), "isometric": (("heights",), ()), "shield": (("straight", "tips"), ("split",)),
        "dome": (("layers", "spaces", "sectors", "radius"), ("heights",)), "circles": (("sides", "corners"), ("joins",)),
        "globe": (("hemispheres", "turn"), ())}


def steps(one, two, board):
    """Whether two cells follow each other in a light by the net's own rule, or None where only a shared side says so. A light
    on one side of a solid goes on over a step of it, one among circles goes along the lines, and one up the middle line of a
    shield goes from point to point of the cells there: "41-39" (Listener 1690). On a globe it goes from one map over the rim to the other."""
    if board.get("net") == "isometric":
        a, b = face(*one, board), face(*two, board)
        return bool(a and b) and a[0] == b[0] and abs(a[1] - b[1]) + abs(a[2] - b[2]) == 1
    if board.get("net") == "circles":
        return linked(one, two, board)
    if board.get("net") == "globe" and {one[1], two[1]} == {board["hemispheres"][0], board["hemispheres"][0] + 1}:
        return one[0] == two[0]
    if board.get("net") == "shield" and one[0] == two[0] == len(board["tips"]) - 1 and one[1] - two[1] == 1 and two[1] >= board["straight"]:
        return True
    return None


def named(board, cols, rows):
    """{name: its cells in order} of the lights a figure names itself: a radius of a dome by the space it runs in to and the
    letter it starts at ("1a"), and the edges of a figure of circles from the middle out to each of its named `corners`."""
    if board.get("net") == "dome":
        each = len(board["sectors"]) // board["spaces"]
        return {f"{x // each + 1}{name}": [(x, y) for y in range(board["layers"])] for x, name in enumerate(board["sectors"])}
    if board.get("net") == "circles":
        return {name: [(k * y, y) for y in range(rows)] for k, name in enumerate(board["corners"])}
    return {}


def hub(board):
    """The cells of the half circle in the middle of a dome, numbered 1, 2, 3 ... from the left; [] on any other board."""
    if board.get("net") != "dome":
        return []
    each = len(board["sectors"]) // board["spaces"]
    return [(x, board["layers"]) for x in range(0, len(board["sectors"]), each)]


def size_fault(board, cols, rows):
    """Why the numbers of one of these nets do not fit a grid of `cols` by `rows`, or None."""
    net = board["net"]
    if net == "diamonds" and (cols % 3 or rows % 3):
        return f"a square with a diamond in it is three rows by three columns, not {cols}x{rows}"
    if net == "isometric":
        heights = board["heights"]
        if len({len(row) for row in heights}) != 1:
            return "the rows of `heights` are not all as long"
        wide, deep, high = solid(board)
        if any(heights[r][c] > heights[r][c + 1] for r in range(deep) for c in range(wide - 1)) or any(
                heights[r][c] < heights[r + 1][c] for r in range(deep - 1) for c in range(wide)):
            return "a pile stands higher than one to the north or the east of it, and hides a face"
        if not high or (cols, rows) != (max(wide, deep), 2 * high + 2 + deep):
            return f"the three sides of this solid are {max(wide, deep)}x{2 * high + 2 + deep} with a row between them, not {cols}x{rows}"
    if net == "shield":
        tips = board["tips"]
        if not cols % 2 or len(tips) != cols // 2 + 1 or any(a <= b for a, b in itertools.pairwise(tips)):
            return f"a shield of {cols} columns is odd, and has {cols // 2 + 1} `tips`, each less deep than the one before"
        if any(tip and tip < cols / 2 - k for k, tip in enumerate(tips)):   # 0: that line ends at the squares
            return "a line of the shield is less deep than it is far from the middle"
        if board.get("split", 0) > tips[-2]:
            return f"the middle line of the shield parts {board['split']} rows, and the columns beside it end after {tips[-2]}"
        if rows != board["straight"] + tips[0]:
            return f"a shield of {board['straight']} rows of squares and {tips[0]} below has {board['straight'] + tips[0]} rows, not {rows}"
    if net == "dome":
        names, body = board["sectors"], rows - board["layers"] - 1
        if len(names) % board["spaces"] or cols < len(names) or body < 0:
            return f"{len(names)} sectors over {board['spaces']} spaces do not fit {cols} columns and {rows} rows"
        if len(set(named(board, cols, rows))) < len(names):
            return "two radii of the dome have one name"
        if len(board.get("heights") or [1] * body) != body:
            return f"{len(board['heights'])} heights for the {body} rows of the body"
        if not 0 < board["radius"][1] < board["radius"][0]:
            return "the radius of the dome is not more than that of its middle"
    if net == "globe" and (cols < 3 or rows != sum(board["hemispheres"]) + 2):
        return f"a globe of {board['hemispheres'][0]} and {board['hemispheres'][1]} rings has {sum(board['hemispheres']) + 2} rows with its poles, not {rows}"
    if net == "circles" and len(set(board["corners"])) != board["sides"]:
        return f"{board['corners']} do not name {board['sides']} corners, clockwise from the top"
    if net == "circles" and cols != board["sides"] * (rows - 1):
        return f"{rows - 1} layers of {board['sides']} sides about the middle have {board['sides'] * (rows - 1)} columns, not {cols}"
    return None
