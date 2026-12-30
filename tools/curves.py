"""The cells of a `tiles` board whose sides are typed as whole `curves` (docs/PUZZLE_FORMAT.md): circles and straight lines
that cross, the cells being the pieces they cut the paper in.

web/app/curves.js works out the same corners, step for step; tests/test_curves.py holds the two together. tools/tiles.py asks
cells() for the corners and faults() for what is wrong. Lengths are in squares, x to the right and y down, so an angle grows
clockwise and so does a cell's outline."""
import functools
import itertools
import json
import math

NEAR = 0.02      # two crossings no further apart are one, and a line that ends so near a curve ends on it
STEP = 7.5       # degrees of a circle to one straight piece of a cell's side
SHORT = 0.1      # and no piece is shorter
AHEAD = 0.3      # how far along two lines are told apart that leave a crossing side by side
SIZES = (0.15, 6)   # the area of a cell, in squares, that a letter of the usual size goes in


def sides(points):
    return itertools.pairwise([*points, points[0]])


def depth(points, x, y):
    """How far (x, y) lies inside a cell, below 0 outside."""
    inside, near = False, math.inf
    for (ax, ay), (bx, by) in sides(points):
        dx, dy = bx - ax, by - ay
        if (ay > y) != (by > y) and x < ax + (y - ay) / dy * dx:
            inside = not inside
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)))
        near = min(near, math.hypot(ax + t * dx - x, ay + t * dy - y))
    return near if inside else -near


def area(points):
    """The area of a cell, below 0 where its corners go anticlockwise."""
    return sum(ax * by - bx * ay for (ax, ay), (bx, by) in sides(points)) / 2


def moved(point, step, times):
    """`point` after `times` steps of a `repeat`: moved on `by` each, or turned `turn` degrees clockwise `about` a place."""
    if "turn" not in step:
        return point[0] + times * step["by"][0], point[1] + times * step["by"][1]
    (u, v), a = step["about"], math.radians(times * step["turn"])
    x, y = point[0] - u, point[1] - v
    return u + x * math.cos(a) - y * math.sin(a), v + x * math.sin(a) + y * math.cos(a)


def middle(points):
    """The centre of a cell's area."""
    whole = 6 * area(points)
    return tuple(sum((a[k] + b[k]) * (a[0] * b[1] - b[0] * a[1]) for a, b in sides(points)) / whole for k in (0, 1))


def step_fault(items):
    """Why a `repeat` of typed cells or curves does not say where the next one lies, or None."""
    for step in (step for item in items for step in item.get("repeat") or ()):
        if ("by" in step) == ("turn" in step) or ("turn" in step) != ("about" in step):
            return "a repeat says how far `by` the next one lies, or by what `turn` `about` which place"
    return None


def copies(item):
    """[(columns and rows on, the function that lays a point there)] of a typed cell or curve, itself first."""
    out = [((0, 0), lambda q: q)]
    for step in item.get("repeat") or ():
        on = step.get("at", (0, 0))
        out = [((at[0] + n * on[0], at[1] + n * on[1]), lambda q, lay=lay, n=n, step=step: moved(lay(q), step, n))
               for at, lay in out for n in range(step["times"])]
    return out


def laid(board):
    """[(the typed curve's place, its shape)] of every curve, once: (x, y, radius), or (x, y, u, v) for each straight piece of a line."""
    out = []
    for n, item in enumerate(board["curves"]):
        for _, lay in copies(item):
            points = [lay(q) for q in item.get("points", ())]
            for shape in [(*a, *b) for a, b in itertools.pairwise(points)] if points else [(*lay(item["circle"][:2]), item["circle"][2])]:
                if not any(len(shape) == len(old) and all(abs(a - b) < NEAR for a, b in zip(shape, old)) for _, old in out):
                    out.append((n, shape))
    return out


def meet(one, two):
    """The points where two curves cross or touch."""
    if len(one) < len(two):
        one, two = two, one
    if len(two) == 4:   # two lines
        (ax, ay, bx, by), (cx, cy, dx, dy) = one, two
        by_, bx_, dy_, dx_ = by - ay, bx - ax, dy - cy, dx - cx
        cross = bx_ * dy_ - by_ * dx_
        ends = [(x, y) for line, other in ((one, two), (two, one)) for x, y in (line[:2], line[2:]) if off(other, x, y) < NEAR]
        if abs(cross) < 1e-9 or ends:
            return ends
        t, s = ((cx - ax) * dy_ - (cy - ay) * dx_) / cross, ((cx - ax) * by_ - (cy - ay) * bx_) / cross
        return [(ax + t * bx_, ay + t * by_)] if 0 <= t <= 1 and 0 <= s <= 1 else []
    if len(one) == 4:   # a line and a circle
        (ax, ay, bx, by), (cx, cy, r) = one, two
        long = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / long, (by - ay) / long
        foot, high = (cx - ax) * ux + (cy - ay) * uy, (cx - ax) * uy - (cy - ay) * ux
        if abs(high) > r + NEAR / 10:
            return []
        half = math.sqrt(max(0, r * r - high * high))
        return [(ax + t * ux, ay + t * uy) for t in (max(0, min(long, w)) if -NEAR <= w <= long + NEAR else None
                                                      for w in (foot - half, foot + half)) if t is not None]
    (ax, ay, r), (bx, by, s) = one, two
    d = math.hypot(bx - ax, by - ay)
    if d < NEAR or d > r + s + NEAR / 10 or d < abs(r - s) - NEAR / 10:
        return []
    along = (d * d + r * r - s * s) / (2 * d)
    half, ux, uy = math.sqrt(max(0, r * r - along * along)), (bx - ax) / d, (by - ay) / d
    return [(ax + along * ux - k * half * uy, ay + along * uy + k * half * ux) for k in (1, -1)]


def off(curve, x, y):
    """How far (x, y) is from a curve."""
    if len(curve) == 3:
        return abs(math.hypot(x - curve[0], y - curve[1]) - curve[2])
    ax, ay, bx, by = curve
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(ax + t * dx - x, ay + t * dy - y)


def network(board):
    """(the crossings, [(crossing, crossing, the points from one to the other, the typed curve's place, the point AHEAD of each end)])."""
    curves, nodes, on = laid(board), [], []

    def node(x, y):
        for k, (u, v) in enumerate(nodes):
            if math.hypot(u - x, v - y) < NEAR:
                return k
        nodes.append((x, y))
        return len(nodes) - 1
    on = [set() for _ in curves]
    for (i, (_, one)), (j, (_, two)) in itertools.combinations(enumerate(curves), 2):
        for x, y in meet(one, two):
            k = node(x, y)
            on[i].add(k)
            on[j].add(k)
    edges = []
    for (n, shape), held in zip(curves, on):
        if len(shape) == 4:
            ax, ay, bx, by = shape
            held |= {node(ax, ay), node(bx, by)}
            run = sorted(held, key=lambda k: (nodes[k][0] - ax) * (bx - ax) + (nodes[k][1] - ay) * (by - ay))
            for a, b in itertools.pairwise(run):
                edges.append((a, b, [nodes[a], nodes[b]], n, None))
            continue
        x, y, r = shape
        held = held or {node(x, y - r)}
        at = {k: math.atan2(nodes[k][1] - y, nodes[k][0] - x) for k in held}
        run = sorted(held, key=at.get)
        for a, b in zip(run, [*run[1:], run[0]]):
            turn = (at[b] - at[a]) % (2 * math.pi) or 2 * math.pi
            pieces = max(1, min(math.ceil(math.degrees(turn) / STEP - 1e-6), math.floor(r * turn / SHORT)))
            points = [nodes[a], *((x + r * math.cos(at[a] + turn * i / pieces), y + r * math.sin(at[a] + turn * i / pieces))
                                  for i in range(1, pieces)), nodes[b]]
            edges.append((a, b, points, n, (x, y, r, at[a], turn)))
    out = []
    for edge in edges:   # a side two curves lie along is one
        mid = edge[2][len(edge[2]) // 2] if len(edge[2]) > 2 else [(p + q) / 2 for p, q in zip(*edge[2])]
        if not any({edge[0], edge[1]} == {o[0], o[1]} and len(edge[2]) == len(o[2]) == 2 for o, _ in out) and not any(
                {edge[0], edge[1]} == {o[0], o[1]} and math.dist(mid, m) < NEAR for o, m in out):
            out.append((edge, mid))
    return nodes, [edge for edge, _ in out]


def _ahead(edge, back, far):
    """The point `far` along an edge from its first end, or from its last."""
    points, arc = edge[2], edge[4]
    if arc:
        x, y, r, start, turn = arc
        a = start + turn - far / r if back else start + far / r
        return x + r * math.cos(a), y + r * math.sin(a)
    (ax, ay), (bx, by) = points[::-1] if back else points
    long = math.dist(*points)
    return ax + (bx - ax) * far / long, ay + (by - ay) * far / long


def _long(edge):
    return edge[4][2] * edge[4][4] if edge[4] else math.dist(*edge[2])


def outlines(board):
    """[(points, typed curves along it)] of every way round that keeps the paper beside it on the right: clockwise round a cell, and
    anticlockwise round the outside of curves that hang together."""
    return _outlines(json.dumps(board["curves"]))


@functools.lru_cache(maxsize=8)
def _outlines(typed):
    nodes, edges = network({"curves": json.loads(typed)})
    leaving = [[] for _ in nodes]
    for n, edge in enumerate(edges):
        leaving[edge[0]].append((n, False))
        leaving[edge[1]].append((n, True))
    after = {}
    for k, ways in enumerate(leaving):
        far = min([AHEAD, *(_long(edges[n]) / 2 for n, _ in ways)])

        def angle(way, far=far, k=k):
            x, y = _ahead(edges[way[0]], way[1], far)
            return math.atan2(y - nodes[k][1], x - nodes[k][0])
        ways = sorted(ways, key=angle)
        for i, (n, back) in enumerate(ways):
            after[n, not back] = ways[i - 1]   # who comes in along this one goes out by the next on the right
    out, seen = [], set()
    for start in [(n, back) for n in range(len(edges)) for back in (False, True)]:
        at, points, used = start, [], set()
        while at not in seen:
            seen.add(at)
            n, back = at
            points += (edges[n][2][::-1] if back else edges[n][2])[:-1]
            used.add(edges[n][3])
            at = after[at]
        if points:
            out.append((points, used))
    return out


def found(board):
    """[(the cell's place, the point typed in it, its outline or None, the typed curves along it)], as often as each is repeated."""
    pieces = [(area(points), points, used) for points, used in outlines(board) if len(points) > 1 and area(points) > 0]
    pieces.sort(key=lambda piece: piece[0])
    out = []
    for cell in board["cells"]:
        for on, lay in copies(cell):
            x, y = lay(cell["in"])
            points, used = next(((points, used) for _, points, used in pieces if depth(points, x, y) > 0), (None, set()))
            out.append(((cell["at"][0] + on[0], cell["at"][1] + on[1]), (x, y), points, used))
    return out


def typed_fault(board):
    """Why the curves and cells of a board are not typed whole, or None."""
    if any("in" not in cell or "corners" in cell for cell in board["cells"]):
        return "a cell between curves is typed by a point `in` it"
    if any(("circle" in item) == ("points" in item) for item in board["curves"]):
        return "a curve is a `circle` or the `points` of a line"
    if any(math.dist(a, b) < NEAR for item in board["curves"] for a, b in itertools.pairwise(item.get("points") or ())):
        return "a line has two points in one place"
    return step_fault([*board["curves"], *board["cells"]])


def cells(board):
    """{(x, y): its corners, clockwise} of the cells the curves close round; {} of a board not typed whole."""
    if typed_fault(board):
        return {}
    return {at: points for at, _, points, _ in found(board) if points}


def faults(board, cols, rows):
    """What is wrong with typed curves and cells: a line that ends on nothing, a curve no cell has a side on, a point in no piece
    or on a line, two cells that are one piece, a piece with other curves loose in it, and lengths in no squares."""
    if why := typed_fault(board):
        return [why]
    nodes, edges = network(board)
    ends = [0] * len(nodes)
    for a, b, *_ in edges:
        ends[a] += 1
        ends[b] += 1
    out = [f"a line ends at ({x:.2f}, {y:.2f}), on no other" for (x, y), n in zip(nodes, ends) if n == 1]
    has, places, seen = found(board), set(), {}
    outside = [points for points, _ in outlines(board) if len(points) > 1 and area(points) <= 0]
    for at, (x, y), points, _ in has:
        if not (0 <= at[0] < cols and 0 <= at[1] < rows):
            out.append(f"the cell {at} is off the {cols}x{rows} grid")
        if at in places:
            out.append(f"two cells are typed at {at}")
        places.add(at)
        if points is None:
            out.append(f"the curves close round no cell at ({x:.2f}, {y:.2f}), where {at} is")
            continue
        if depth(points, x, y) < NEAR:
            out.append(f"the point of the cell {at} is on a line")
        if (other := seen.setdefault(tuple(points), at)) != at:
            out.append(f"the cells {other} and {at} are one piece of the paper")
        if any(all(depth(points, *q) > NEAR for q in loose) for loose in outside):
            out.append(f"the cell {at} has a curve loose inside it")
    used = {n for *_, curves in has for n in curves}
    out += [f"curve {n} is no cell's side" for n in range(len(board["curves"])) if n not in used]
    sizes = [area(points) for _, _, points, _ in has if points]
    if sizes and not SIZES[0] <= sum(sizes) / len(sizes) <= SIZES[1]:
        out.append(f"the cells have {sum(sizes) / len(sizes):.2f} squares each: type the curves in squares, a cell being about one")
    return out
