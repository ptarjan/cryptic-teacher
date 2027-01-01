"""A grid in parts that is a cube (`solid`, docs/PUZZLE_FORMAT.md): its layers one behind another, or its six faces laid out
flat. tools/grid_parts.py has the parts themselves.

"layers": the parts, all of one size, are the slabs of a solid in order, and one numbering runs on over them. A light runs
across or down in one of them, or through, from a square to the like square of each next layer. `throughBars` are the thick sides
that stop a through light: a string a row, "t" for a square shut off from the like square of the next layer. Layers whose clues
list their squares (`lightPaths` "listed") have no such lights or numbers (`list_faults`).

"net": the parts are the faces of a cube, folding along the sides where one lies next to another. Which sides meet once it is
folded is worked out here from how they lie, and never typed. `edgesMatch` is a page whose squares either side of an edge of
the cube hold the same, and "bars" one where those either side of a bar inside a face do too. A list of pairs of cells is
the same of a solid that is no cube, its net a `board` of typed cells (`solid_meetings`): a dodecahedron's.

Squares are (y, x) here, as reconstruct_grid has them, but where a puzzle's own `cells` are read."""
import math
import re
from collections import Counter, defaultdict

import groups

#: What a through light's clue is called: the number printed where it starts, and the list it is in.
THROUGH = re.compile(r"(\d{1,2}) Through")
WAYS = ("across", "down", "through")
SHUT = "throughBars"


def layered(puzzle):
    return puzzle.get("solid") == "layers"


def place(parts, square):
    """(layer, row, column) of a square, None for one in no part."""
    y, x = square
    return next(((z, y - p["y"], x - p["x"]) for z, p in enumerate(parts)
                 if p["y"] <= y < p["y"] + p["rows"] and p["x"] <= x < p["x"] + p["cols"]), None)


# ------------------------------------------------------------ layers

def layer_lights(rows, parts, shut=()):
    """{(way, first square): [square, ...]} of every run of two squares or more across, down and through the layers `parts` of
    the grid `rows` (reconstruct_grid.light_cells has its signs), in the order of the numbering. `shut`: the squares with a
    thick side towards the next layer."""
    deep, high, wide = len(parts), parts[0]["rows"], parts[0]["cols"]

    def square(z, j, i):
        return parts[z]["y"] + j, parts[z]["x"] + i

    def after(z, j, i, way):
        """The square a light goes on to, or None."""
        y, x = square(z, j, i)
        if rows[y][x] == "#" or (rows[y][x] in {"across": "r+", "down": "b+"}[way] if way != "through" else (y, x) in shut):
            return None
        z, j, i = z + (way == "through"), j + (way == "down"), i + (way == "across")
        if z >= deep or j >= high or i >= wide:
            return None
        v, u = square(z, j, i)
        return (z, j, i) if rows[v][u] != "#" else None
    out = {}
    for z in range(deep):
        for j in range(high):
            for i in range(wide):
                for way in WAYS:
                    back = (z - (way == "through"), j - (way == "down"), i - (way == "across"))
                    if not after(z, j, i, way) or min(back) >= 0 and after(*back, way):
                        continue
                    run = [(z, j, i)]
                    while following := after(*run[-1], way):
                        run.append(following)
                    out[way, square(z, j, i)] = [square(*at) for at in run]
    return out


def shut_squares(puzzle):
    return {(y, x) for y, row in enumerate(puzzle.get(SHUT) or ()) for x, ch in enumerate(row) if ch == "t"}


def way_of(puzzle, entry):
    """The way entry `entry` runs: "through" for one that goes from layer to layer, whose `direction` in the file is "down"."""
    if layered(puzzle) and entry.get("cells"):
        layers = {(place(puzzle["numberedParts"], (y, x)) or (None,))[0] for x, y in groups.cells(entry)}
        if len(layers) > 1:
            return "through"
    return entry["direction"]


def printed_number(entry):
    """The number the page prints for a light of a layered grid: a through light's own is ours."""
    m = THROUGH.fullmatch(entry.get("label") or "")
    return int(m[1]) if m else entry["number"]


def sequence(parts, printed):
    """The numbers of `printed` ({square: number}) in the order the squares come, layer by layer along the rows."""
    return [printed[at] for at in sorted((at for at in printed if place(parts, at)), key=lambda at: place(parts, at))]


def list_faults(puzzle):
    """What is wrong with layers whose clues list their squares by the letters at each layer's own edges (`lightPaths` "listed", Listeners
    1637 and 1746), which are the same in every layer: the layers are of one size and lie one below another or side by side with the
    same names, or a black square, at each place; each prints no number; and a `clueGroups` list headed with each layer's name holds
    just the lights in it, every light wholly in one layer, so that a name means one square."""
    parts, names = puzzle["numberedParts"], puzzle["squareLabels"]
    if len({(p["cols"], p["rows"]) for p in parts}) != 1:
        return ["the layers of a solid are not all of one size"]
    if SHUT in puzzle or any(p.get("prints") != "nothing" for p in parts):
        return ["layers whose clues list their squares print no numbers and have no throughBars"]
    for y in range(parts[0]["rows"]):
        for x in range(parts[0]["cols"]):
            if len({names[p["y"] + y][p["x"] + x] for p in parts} - {""}) > 1:
                return [f"the layers name the square {(x, y)} two ways"]
    listed = defaultdict(list)
    for group in puzzle.get("clueGroups") or ():
        for light in group.get("lights") or ():
            listed[light].append(group.get("heading"))
    called = {h for under in listed.values() for h in under}
    if called != {p["name"] for p in parts}:
        return ["layers whose clues list their squares have a list of clues headed with each layer's name, and no other"]
    out = []
    for e in puzzle["entries"]:
        light = f"{e['number']}-{e['direction']}"
        held = {(place(parts, (y, x)) or (None,))[0] for x, y in groups.cells(e)}
        if held != {parts.index(p) for p in parts if [p["name"]] == listed[light]}:
            out.append(f"{light} is not wholly in the one layer its clue stands under")
    return out


def layer_faults(puzzle, rows):
    """What is wrong with a layered grid whose rows are `rows` (reconstruct_grid.grid_of): the layers are of one size;
    `throughBars` stand between two open squares; the printed numbers run on 1, 2, 3 ... over the layers, each where a light
    starts; each entry is the whole of the run it names, shares a square with another, and a through light has its `cells`, the
    label "2 Through" and a number of ours after the last printed one."""
    parts, names, bars = puzzle["numberedParts"], puzzle["squareLabels"], puzzle.get(SHUT)
    if len({(p["cols"], p["rows"]) for p in parts}) != 1:
        return ["the layers of a solid are not all of one size"]
    if puzzle.get("lightPaths") != "line":
        return ["the layers of a solid go with lightPaths line"]
    size = puzzle["dimensions"]
    if bars is not None and (len(bars) != size["rows"] or any(len(row) != size["cols"] or set(row) - set("t.") for row in bars)):
        return [f"throughBars is not {size['rows']} rows of {size['cols']}, t or ."]
    shut, out = shut_squares(puzzle), []
    whole = layer_lights(rows, parts)
    joined = {a for (way, _), run in whole.items() if way == "through" for a in run[:-1]}
    if bars is not None and (not shut or shut - joined):
        out.append(f"throughBars stand between two open squares, and not at {sorted(shut - joined)[:3] or 'none'}")
    runs = layer_lights(rows, parts, shut)
    printed = {(y, x): name for y, row in enumerate(names) for x, name in enumerate(row) if name and place(parts, (y, x))}
    order = sequence(parts, printed)
    if order != [str(n) for n in range(1, len(order) + 1)]:
        out.append("the printed numbers do not run 1, 2, 3 ... on over the layers")
    if stray := sorted(set(printed) - {at for _, at in runs}):
        out.append(f"{printed[stray[0]]} is printed where no light starts")
    crossed = Counter(cell for e in puzzle["entries"] for cell in groups.cells(e))
    last, seen = len(order), set()
    for e in puzzle["entries"]:
        eid, cells = groups.entry_id(e), [(y, x) for x, y in groups.cells(e)]
        way, said = way_of(puzzle, e), THROUGH.fullmatch(e.get("label") or "")
        if runs.get((way, cells[0])) != cells:
            out.append(f"{eid}: not a whole light {way} of the layers")
        if (way, cells[0]) in seen:
            out.append(f"{eid}: a second light {way} from its square")
        seen.add((way, cells[0]))
        if (way == "through") != bool(said) or way == "through" and (e["direction"] != "down" or e["number"] <= last):
            out.append(f"{eid}: a through light is labelled \"2 Through\", runs down in the file and is numbered after {last}")
        if printed.get(cells[0]) != str(printed_number(e)):
            out.append(f"{eid}: {printed_number(e)} is not printed at its first square")
        if all(crossed[at] < 2 for at in groups.cells(e)):
            out.append(f"{eid}: crosses nothing")
    return out


# ------------------------------------------------------------ a net

def _turned(face, side):
    """The three directions (right, down, out of the page) of the face beyond `side` of one that has `face`, folded back."""
    right, down, out = face

    def back(v):
        return tuple(-k for k in v)
    return {"right": (back(out), down, right), "left": (out, down, back(right)),
            "down": (right, back(out), down), "up": (right, out, back(down))}[side]


def folded(parts):
    """[(right, down, out)] of each part, the ways its columns, its rows and its front point once the net is folded; or None
    where the parts are not six squares of one size on one lattice, each next to another, that make a cube. Parts may have
    white paper between them, less than a face of it, and between some and not others (Listener 1480)."""
    if len(parts) != 6 or len({n for p in parts for n in (p["cols"], p["rows"])}) != 1:
        return None
    lines, size = [sorted({p[key] for p in parts}) for key in "xy"], parts[0]["cols"]
    if any(not size <= b - a < 2 * size for found in lines for a, b in zip(found, found[1:])):
        return None
    at = [[found.index(p[key]) for p in parts] for key, found in zip("xy", lines)]
    where = {spot: k for k, spot in enumerate(zip(*at))}
    faces, todo = {0: ((1, 0, 0), (0, 1, 0), (0, 0, 1))}, [0]
    while todo:
        k = todo.pop()
        x, y = at[0][k], at[1][k]
        for side, spot in (("right", (x + 1, y)), ("left", (x - 1, y)), ("down", (x, y + 1)), ("up", (x, y - 1))):
            if (n := where.get(spot)) is not None and n not in faces:
                faces[n] = _turned(faces[k], side)
                todo.append(n)
    return [faces[k] for k in range(6)] if len(faces) == 6 and len({f[2] for f in faces.values()}) == 6 else None


def meetings(parts):
    """[(square, square)] of a net: each two squares that lie either side of an edge of the folded cube."""
    faces, size, sides = folded(parts), parts[0]["cols"], defaultdict(list)
    for p, (right, down, out) in zip(parts, faces or ()):
        for i in range(size):
            along = 2 * i + 1 - size
            for j, k, u, v in ((0, i, along, -size), (size - 1, i, along, size), (i, 0, -size, along), (i, size - 1, size, along)):
                point = tuple(out[n] * size + right[n] * u + down[n] * v for n in range(3))
                sides[point].append((p["y"] + j, p["x"] + k))
    return [tuple(pair) for _, pair in sorted(sides.items())]


def solid_meetings(faces, folds):
    """[((face, side), (face, side))] of the net of any solid three faces of which meet at each corner: `faces` {name: how many sides}, each
    side counted clockwise, and `folds` the sides that lie together on the paper. The side k runs from corner k to corner k + 1.
    Where three faces already meet at a corner, the two free sides there close on one another, until none is free."""
    root = {(f, k): (f, k) for f, n in faces.items() for k in range(n)}

    def corner(at):
        while root[at] != at:
            at = root[at]
        return at
    met, free, todo = [], {(f, k) for f, n in faces.items() for k in range(n)}, list(folds)
    while todo:
        for a, b in todo:
            met.append((a, b))
            free -= {a, b}
            (f, j), (g, k) = a, b
            for one, two in (((f, j), (g, (k + 1) % faces[g])), ((f, (j + 1) % faces[f]), (g, k))):
                root[corner(one)] = corner(two)
        held = defaultdict(set)
        for f, k in root:
            held[corner((f, k))].add(f)
        beside = defaultdict(list)
        for f, k in sorted(free):
            beside[corner((f, k))].append((f, k))
            beside[corner((f, (k + 1) % faces[f]))].append((f, k))
        todo = [tuple(two) for at, two in beside.items() if len(held[at]) == 3 and len(two) == 2][:1]
    return sorted(tuple(sorted(pair)) for pair in met) if not free else None


def over_bars(puzzle):
    """[(square, square)] either side of each of the puzzle's `bars` that stands inside a face of its net."""
    out = []
    for y, row in enumerate(puzzle.get("bars") or ()):
        for x, ch in enumerate(row):
            out += [((y, x), at) for at, signs in (((y, x + 1), "r+"), ((y + 1, x), "b+")) if ch in signs
                    and (here := place(puzzle["numberedParts"], (y, x))) and (there := place(puzzle["numberedParts"], at)) and here[0] == there[0]]
    return out


def alike(puzzle):
    """{square: the squares that hold what it holds}, itself left out, of a puzzle with `edgesMatch`: over an edge of its cube, and
    at a corner two of them; and where that is "bars" the one over a bar. {} of any other puzzle, and only squares of a light have any."""
    said = puzzle.get("edgesMatch")
    if said is None or not isinstance(said, list) and puzzle.get("solid") != "net":
        return {}
    open_ = {(y, x) for item in (*puzzle["entries"], *(puzzle.get("unclued") or ())) for x, y in groups.cells(item)}
    beside = defaultdict(set)
    pairs = [((y, x), (v, u)) for (x, y), (u, v) in said] if isinstance(said, list) else meetings(puzzle["numberedParts"])
    for a, b in pairs + (over_bars(puzzle) if said == "bars" else []):
        if a in open_ and b in open_:
            beside[a].add(b)
            beside[b].add(a)
    out = {}
    for at in beside:
        found, todo = {at}, [at]
        while todo:
            new = beside[todo.pop()] - found
            found |= new
            todo += new
        out[at] = found - {at}
    return out


#: A preamble that says the squares along the folded cube's edges hold the same.
MATCH_SAID = re.compile(r"\bedges?\b[^.]*\b(?:same|match\w*|identical|coincide\w*|agree\w*)\b|\b(?:same|match\w*|identical|coincide\w*|agree\w*|duplicat\w*)\b[^.]*"
                        r"\b(?:edges?|borders?|adjoining|adjacent)\b|\bborders?\b[^.]*\bsame\b|"
                        r"\bon\s+either\s+side\s+of\s+each\s+common\s+side\b[^.]*\bare\s+the\s+same\b|"
                        r"\badjacent\s+spaces\s+in\s+neighbouring\s+regions\s+carry\s+the\s+same\s+letter\b", re.IGNORECASE)


def net_faults(puzzle):
    """What is wrong with a net: its parts do not fold to a cube; or `edgesMatch` that the preamble does not say; or, in a solved
    puzzle, two squares that meet and hold different letters; or a light over the whole of it that takes a step the cube has not."""
    if folded(puzzle["numberedParts"]) is None:
        return ["the parts of a net are not six squares of one size that fold to a cube"]
    return _match_faults(puzzle) + walk_faults(puzzle)


def board_faults(puzzle):
    """What is wrong with the pairs of `edgesMatch` on a board of typed cells: one that is no two cells of lights, a cell in two of them,
    or two whose outer sides are not of one length; and what is wrong with any `edgesMatch`."""
    board, pairs = puzzle.get("board") or {}, [tuple(map(tuple, pair)) for pair in puzzle["edgesMatch"]]
    if board.get("shape") != "tiles" or "points" not in board or "solid" in puzzle:
        return ["edgesMatch lists pairs of cells on a `tiles` board typed by its points alone"]
    lit = {at for e in puzzle["entries"] for at in groups.cells(e)}
    if odd := [at for pair in pairs for at in pair if at not in lit]:
        return [f"edgesMatch: {odd[0]} is no cell of a light"]
    if twice := [at for at, n in Counter(at for pair in pairs for at in pair).items() if n > 1]:
        return [f"edgesMatch: the cell {twice[0]} is in two pairs"]
    long = {}
    for cell in board["cells"]:
        points = [board["points"][n] for n in cell["corners"]]
        long[tuple(cell["at"])] = sorted(math.dist(a, b) for a, b in zip(points, points[1:] + points[:1]))
    if odd := [pair for pair in pairs if any(abs(a - b) > 0.02 for a, b in zip(long[pair[0]], long[pair[1]], strict=False)) or
               len(long[pair[0]]) != len(long[pair[1]])]:
        return [f"edgesMatch: the cells {odd[0][0]} and {odd[0][1]} are not of one shape"]
    return _match_faults(puzzle)


def walk_faults(puzzle):
    """What is wrong with an unclued light through every square of the net, once each (Listener 1740: "moving a square at a time ... on
    the surface of the cube"): two squares one after the other that share no side, on a face or over an edge."""
    every = {(y, x) for e in puzzle["entries"] for x, y in groups.cells(e)}
    met = {frozenset(pair) for pair in meetings(puzzle["numberedParts"])}
    out = []
    for n, light in enumerate(puzzle.get("unclued") or (), 1):
        walk = [(y, x) for x, y in groups.cells(light)]
        if len(walk) != len(every) or set(walk) != every:
            continue
        for a, b in zip(walk, walk[1:]):
            beside = abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 and place(puzzle["numberedParts"], a)[0] == place(puzzle["numberedParts"], b)[0]
            if not beside and frozenset((a, b)) not in met:
                out.append(f"unclued light {n}: {(a[1], a[0])} to {(b[1], b[0])} share no side on the cube")
    return out


def path_faults(puzzle):
    """What is wrong with a net whose lights list their own squares (`lightPaths`: rings about a square, or squares named by the edges):
    its parts are no net, two of them share a square, or a light has one in no part. Its names are the light's (check_paths)."""
    parts = puzzle["numberedParts"]
    if why := net_faults(puzzle):
        return why
    held = Counter((y, x) for p in parts for y in range(p["y"], p["y"] + p["rows"]) for x in range(p["x"], p["x"] + p["cols"]))
    lights = [*puzzle["entries"], *(puzzle.get("unclued") or ())]
    return ["two parts share a square"] * (max(held.values()) > 1) + [
        f"the square {(x, y)} of a light is in no part" for x, y in sorted({at for e in lights for at in groups.cells(e)}) if (y, x) not in held][:3]


def _match_faults(puzzle):
    """What is wrong with `edgesMatch`."""
    if "edgesMatch" not in puzzle:
        return []
    if not MATCH_SAID.search(puzzle.get("preamble") or ""):
        return ["edgesMatch, and the preamble does not say that meeting edges hold the same"]
    if puzzle["edgesMatch"] == "bars" and not any(a in alike(puzzle).get(b, ()) for a, b in over_bars(puzzle)):
        return ["edgesMatch says bars, and no bar stands between two letters of a face"]
    held = {}
    for e in puzzle["entries"]:
        parts = (e.get("split") or "").split("/") if e.get("split") else e.get("solution") or ""
        held.update({(y, x): ch for (x, y), ch in zip(groups.cells(e), parts)})
    return unlike(puzzle, held)


def unlike(puzzle, held):
    """[why] for each two meeting squares of `held` ({square (y, x): letters}) that hold different ones."""
    return [f"squares {(a[1], a[0])} and {(b[1], b[0])} meet when the net is folded, or over a bar or a thick line, and hold {held[a]} and {held[b]}"
            for a, others in sorted(alike(puzzle).items()) for b in sorted(others)
            if a < b and a in held and b in held and held[a] != held[b]]
