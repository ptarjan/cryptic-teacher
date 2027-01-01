"""Typed pages whose board is a figure of its own, laid here from what two readers say of it; tools/tiled_pages.py files them.

A row of listener_boards_eye.tsv names the figure by one key (FIGURES) and says what a page of that kind may have otherwise:
`wheels`, circles that overlap in a square lattice; `stars`, six points round each number; `clock`, a ring of rings; `lattice`,
circles joined by lines, and the spaces between; `blocks`, seven-sided blocks cut into triangles; `pyramid`, a square with its
four faces folded out; `patches`, regions between thick lines cut into spaces by thin ones; `football`, the net of a ball of
pentagons and hexagons (tools/football.py); `hexagram`, a hexagon of six wedges cut in rings; `dial`, the cards of a game of clock patience;
`cards`, playing cards dealt on a table; `cardiagram`, numbered cards over a row of boxes; `grids`, square grids in rows of three; `hexagons`, upright
columns of them, some grey; `masonry`, a wall with a hole; `lettered`, lettered
cells that each hold a number; `magic`, magic squares of cards; `loops`, lights along a Möbius path; `flower`, petals out from the centre and lights round some of its rings;
`brain`, a hexagon of cells named from its middle column; `hands`, the four hands of a game of bridge. Each has a board (the cells, and what is drawn) and a form (its lights and clues), and each form holds the
page to its preamble's own words and to the counts they give. docs/PUZZLE_FORMAT.md says what each row holds."""
import itertools
import math
import re
from collections import Counter

import enumeration
import football
import groups
import nets
import ring_lights
import square_values
import tiles
import two_routes
import unclued_counts
from tiled_pages import Held, light, loose, round_rule, same_names, total, worded


def says(preamble, wanted):
    """Holds a page whose preamble lacks one of `wanted`, {what it should say: how}."""
    for what, words in wanted.items():
        if not re.search(words, preamble or "", re.IGNORECASE | re.DOTALL):
            raise Held(f"the preamble does not say {what}")


def centres(rows):
    """{number: (place, row)} of rows typed [[the first place, [number, or null for one filled in, ...]], ...], and the places filled in."""
    at, filled = {}, []
    for y, (first, numbers) in enumerate(rows):
        for k, n in enumerate(numbers):
            if n is None:
                filled.append((first + k, y))
            elif n in at:
                raise Held(f"{n} is in two places of the figure")
            else:
                at[n] = (first + k, y)
    if list(at) != list(range(1, len(at) + 1)):
        raise Held("the figure is not numbered from 1 in the order of its rows")
    return at, filled


def repeated(points, step):
    """[(x, y, n)]: the runs of `points` along a row, n of them `step` apart."""
    out = []
    for y in sorted({y for _, y in points}):
        for x in sorted(x for x, v in points if v == y):
            if out and out[-1][1] == y and abs(out[-1][0] + out[-1][2] * step - x) < 1e-6:
                out[-1][2] += 1
            else:
                out.append([x, y, 1])
    return out


def middle_of(board, cols, rows):
    points = [q for cell in tiles.corners(board, cols, rows).values() for q in cell]
    return tuple((min(q[k] for q in points) + max(q[k] for q in points)) / 2 for k in (0, 1))


def polygons(cells):
    """The `points` and `cells` of {place in the grid: its corners}."""
    points, out = [], []
    for at, corners in cells.items():
        held = []
        for x, y in corners:
            q = [round(x, 3), round(y, 3)]
            k = next((k for k, p in enumerate(points) if math.dist(p, q) < 0.01), None)
            if k is None:
                points.append(q)
            held.append(len(points) - 1 if k is None else k)
        out.append({"at": list(at), "corners": held})
    return {"points": points, "cells": out}


def round_light(number, cells, clue, rule, board, way="across", **more):
    """An unsolved light round `cells`, in the order that says nothing of where it starts."""
    laid = ring_lights.rule_of({"startHidden": rule, "board": board})
    return light(number, way, ring_lights.clockwise(cells, laid), clue, **more)


# --- circles that overlap, a letter in each lens and one in the middle -------------------------------------------------

def wheels_board(spec):
    at, filled = centres(spec["rows"])
    if any(x != int(x) for x, _ in [*at.values(), *filled]):
        raise Held("wheels stand in columns, a whole number along")
    spot = lambda p: (2 * int(p[0]) + 1, 2 * p[1] + 1)
    hubs, black = {n: spot(p) for n, p in at.items()}, [spot(p) for p in filled]
    circles = {(x + a, y + b) for x, y in [*hubs.values(), *black] for a, b in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2))}
    lens = {(x + a, y + b) for x, y in hubs.values() for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))}
    step = lambda n, on: {"repeat": [{"times": n, **({"at": [2, 0]} if on else {}), "by": [2, 0]}]} if n > 1 else {}
    board = {"curves": [{"circle": [x, y, 1.4142], **step(n, False)} for x, y, n in repeated(circles, 2)],
             "cells": [{"at": [x, y], "in": [x, y], **step(n, True)} for some in (set(hubs.values()), lens) for x, y, n in repeated(some, 2)]}
    size = [2 * max(int(x) for x, _ in [*at.values(), *filled]) + 3, 2 * len(spec["rows"]) + 1]
    return board, size, {"hubs": hubs, "black": black}


def wheels(clues, preamble, spec, board, size, made):
    """A word of five in each numbered circle: its middle first or last, and the four lenses round it."""
    says(preamble, {"how long the words are": r"\beach\s+of\s+five\s+letters\b",
                    "that a word begins or ends in the middle": r"\bbeginning\s+or\s+ending\s+in\s+the\s+numbered\s+cent(?:re|er)s\b",
                    "what the middle letters make": r"\bletters\s+in\s+the\s+numbered\s+cent(?:re|er)s\b"})
    hubs, rule = made["hubs"], round_rule(preamble, centre="end")
    same_names(clues, [str(n) for n in hubs])
    entries = [round_light(n, [(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], worded(clues[str(n)]), rule, board)
               for n, (x, y) in hubs.items()]
    labels = [[""] * size[0] for _ in range(size[1])]
    for n, (x, y) in hubs.items():
        labels[y][x] = str(n)
    # beside `curves` every shape is measured as they are, and not from the middle of the board
    arc = lambda x, y: (f"M{x - 1:g},{y - 1:g}" + "".join(f" A1.4142 1.4142 0 0 0 {x + a:g},{y + b:g}"
                                                          for a, b in ((1, -1), (1, 1), (-1, 1), (-1, -1))) + " Z")
    return {"startHidden": rule, "entries": entries, "squareLabels": labels,
            "unclued": [{"cells": [{"x": x, "y": y} for x, y in hubs.values()], "note": "The letters in the numbered centres, in the order of the numbers"}],
            **({"drawn": [{"path": arc(x, y), "fill": "black"} for x, y in made["black"]]} if made["black"] else {})}


# --- stars: six points round each number -------------------------------------------------------------------------------

#: How far apart the numbers of a row are, and its rows; the sides of a star lie level or at 45 degrees.
STAR, STAR_ROW = 5, 2.5


def stars_board(spec):
    at, filled = centres(spec["rows"])
    if filled:
        raise Held("a star of the figure has no number")
    a, h = STAR / 2, STAR_ROW / 2
    left = min(x for x, _ in at.values())
    hubs = {n: ((x - left) * STAR + 2 * a, (y + 1) * STAR_ROW) for n, (x, y) in at.items()}
    tips, cells, lights = {}, {}, {}
    for n, (x, y) in hubs.items():
        cells[0, n - 1] = [(x - a, y), (x - a / 2, y - h), (x + a / 2, y - h), (x + a, y), (x + a / 2, y + h), (x - a / 2, y + h)]
        rim = cells[0, n - 1]
        # the side k of the middle, and the point of the star beyond it
        beyond = [(x - 3 * a / 2, y - h), (x, y - 2 * h), (x + 3 * a / 2, y - h), (x + 3 * a / 2, y + h), (x, y + 2 * h), (x - 3 * a / 2, y + h)]
        lights[n] = []
        for k, far in enumerate(beyond):
            corners = [rim[k], far, rim[(k + 1) % 6]]
            key = tuple(sorted((round(p, 2), round(q, 2)) for p, q in corners))
            if key not in tips:
                tips[key] = (k + 1, n - 1)
                cells[k + 1, n - 1] = corners
            lights[n].append(tips[key])
    return polygons(cells), [7, len(at)], {"lights": lights}


def stars(clues, preamble, spec, board, size, made):
    """A word in the six points about each number. The first and the last may have no clue, where the preamble speaks of them."""
    says(preamble, {"that the lights go round their numbers": r"\baround\s+their\s+numbers\b.*\bpoint\s+of\s+a\s+star\b"})
    lights, rule = made["lights"], round_rule(preamble)
    bare = [n for n in lights if str(n) not in clues]
    if bare:
        says(preamble, {f"what {n} is, and it has no clue": rf"\b{n}\b" for n in bare})
    same_names(set(clues) | {str(n) for n in bare}, [str(n) for n in lights])
    checked_by(preamble, lights.values())
    entries = [round_light(n, cells, worded(clues[str(n)]) if str(n) in clues else {"missing": True}, rule, board, label=str(n))
               for n, cells in lights.items()]
    return {"startHidden": rule, "entries": entries, "squareLabels": [[str(n), *[""] * 6] for n in lights]}


def checked_by(preamble, lights, apart=()):
    """Holds a page whose preamble spells its unchecked letters in capitals and whose board has more of them, or fewer."""
    said = re.search(r"\bUnchecked\s+letters\b[^.]*?\b([A-Z]{2,}(?:\s+[A-Z]{2,})+)", preamble)
    alone = [at for at, n in Counter(at for cells in lights for at in cells).items() if n == 1 and at not in apart]
    if said and len(re.sub(r"\s", "", said[1])) != len(alone):
        raise Held(f"the preamble spells {len(re.sub(r'\s', '', said[1]))} unchecked letters, and {len(alone)} cells are in one light")


# --- a clock of rings --------------------------------------------------------------------------------------------------

#: How far each ring's middle is from the clock's, and a ring's two edges, in squares.
CLOCK, INNER, OUTER = 6.318, 2.03, 3.03


def clock_board(spec):
    """Ring k is row k, at k + 1 o'clock, so 12 is at the top, and the rings' reading order is their hours'. Columns: the two it
    shares with the ring before it, then its own cells clockwise from the one outwards. `lines` are the bearings of the short
    lines across a ring before it is turned to its hour."""
    if spec.get("rings") != 12 or sorted(spec.get("lines") or ()) != [0, 105, 255]:
        raise Held("a `clock` is laid for 12 `rings` with `lines` across the first at 0, 105 and 255 degrees from the top")
    turn = math.radians(30)  # the first ring's hour

    def hour(x, y):
        return [round(x * math.cos(turn) - y * math.sin(turn), 3), round(x * math.sin(turn) + y * math.cos(turn), 3)]
    on = lambda t: (((INNER + OUTER) / 2) * math.sin(math.radians(t)), -CLOCK - (INNER + OUTER) / 2 * math.cos(math.radians(t)))
    end = lambda t, r: hour(r * math.sin(math.radians(t)), -CLOCK - r * math.cos(math.radians(t)))
    spin = {"times": 12, "turn": 30, "about": [0, 0]}
    # a cell shared with the ring before is the one shared with the ring after, an hour back: so it is not turned
    places = [[round(v, 3) for v in on(t)] for t in (55.3, 154.7)] + [hour(*on(t)) for t in (20, 86, 124, 180, 236, 274, 340)]
    board = {"curves": [{"circle": [*hour(0, -CLOCK), r], "repeat": [spin]} for r in (OUTER, INNER)]
             + [{"points": [end(t, INNER), end(t, OUTER)], "repeat": [spin]} for t in spec["lines"]],
             "cells": [{"at": [x, 0], "in": at, "repeat": [{**spin, "at": [0, 1]}]} for x, at in enumerate(places)]}
    after = lambda k: (k + 1) % 12
    lights = [[(2, k), (0, after(k)), (3, k), (4, k), (1, after(k)), (5, k), (1, k), (6, k), (7, k), (0, k), (8, k)] for k in range(12)]
    return board, [9, 12], {"lights": lights}


def clock(clues, preamble, spec, board, size, made):
    """A word round each ring, clockwise; each clue is double, and its first part leads to its ring, which the page does not say."""
    says(preamble, {"that each ring has a double clue": r"\beach\s+ring\b.*\bdouble\s+clue\b", "that the clue's first part names the ring": r"\bnumber\s+indicates\s+the\s+ring\b",
                    "how long the lights are": r"\beleven-letter(?:ed)?\s+lights\b"})
    if len(clues) != len(made["lights"]) or any(not re.fullmatch(r"unnumbered-\d+", k) for k in clues):
        raise Held(f"{len(clues)} clues with no number for the {len(made['lights'])} rings")
    if single := [text for text, _ in clues.values() if not re.search(r"[:;?!.]\s+\S", text)]:
        raise Held(f"a clue is not double: {single[0]!r}")
    rule = round_rule(preamble)
    laid = ring_lights.rule_of({"startHidden": rule, "board": board})
    entries, ids = loose({k: ("across", ring_lights.clockwise(cells, laid), {}) for k, cells in enumerate(made["lights"])}, 0)
    among = sorted(ids.values(), key=lambda i: int(i.split("-")[0]))
    dots = [[round(CLOCK * math.sin(math.radians(30 * k)), 3), round(-CLOCK * math.cos(math.radians(30 * k)), 3), 0.14] for k in range(12)]
    return {"startHidden": rule, "looseClues": True, "entries": entries, "offGrid": [{"clue": worded(clue), "among": among} for clue in clues.values()],
            "drawn": [{"circle": dot, "fill": "black"} for dot in dots] + [{"circle": [0, 0, round(r, 3)]} for r in (CLOCK - OUTER, CLOCK + OUTER, CLOCK + OUTER + 0.42)]}


# --- circles joined by lines -------------------------------------------------------------------------------------------

#: From one upright line to the next, and a circle's radius.
LINE, CIRCLE = 1.8, 0.95


def lattice_board(spec):
    """`lines`: for each upright line, its places from the top, [height, the number in its circle or null where lines only meet].
    The spaces are cells in the rows after the circles'."""
    places = {(x, y): n for x, line in enumerate(spec["lines"]) for y, n in line}
    if any((x + y) % 2 != (sum(next(iter(places))) % 2) for x, y in places):
        raise Held("two places of the lattice are beside one another, which no line joins")
    numbers = {n: at for at, n in places.items() if n is not None}
    if sorted(numbers) != list(range(1, len(numbers) + 1)):
        raise Held("the circles are not numbered from 1, each once")
    spaces = sorted({tuple(sorted(three)) for x, y in places for three in (((x, y), (x, y + 2), (x + 1, y + 1)), ((x, y), (x, y + 2), (x - 1, y + 1)))
                     if all(at in places for at in three)}, key=lambda three: (sum(y for _, y in three), three))
    shaded = {tuple(sorted(map(tuple, three))) for three in spec.get("shaded") or ()}
    if odd := shaded - set(spaces):
        raise Held(f"a shaded space is none of the lattice's: {min(odd)}")
    spot = lambda at: (at[0] * LINE, at[1] * LINE)
    curves = [{"circle": [round(v, 3) for v in (*spot(at), CIRCLE)]} for at in numbers.values()]
    for a, b in sorted({pair for three in spaces for pair in itertools.combinations(three, 2)}):
        (ax, ay), (bx, by) = spot(a), spot(b)
        long = math.dist((ax, ay), (bx, by))
        cut = [CIRCLE / long if places[end] is not None else 0 for end in (a, b)]
        if sum(cut) < 1:
            curves.append({"points": [[round(ax + (bx - ax) * f, 3), round(ay + (by - ay) * f, 3)] for f in (cut[0], 1 - cut[1])]})
    wide = max(len(numbers) // 4, 10)
    cells = {n: ((n - 1) % wide, (n - 1) // wide) for n in numbers}
    first = (len(numbers) - 1) // wide + 1
    held = {three: (k % wide, first + k // wide) for k, three in enumerate(spaces)}
    sides = Counter(pair for three in spaces for pair in itertools.combinations(three, 2))
    middle = lambda three: [round(sum(spot(at)[k] for at in three) / 3, 3) for k in (0, 1)]
    board = {"curves": curves, "cells": [{"at": list(cells[n]), "in": [round(v, 3) for v in spot(numbers[n])]} for n in sorted(numbers)]
             + [{"at": list(at), "in": middle(three)} for three, at in held.items()]}
    return board, [wide, first + (len(spaces) - 1) // wide + 1], {
        "numbers": {n: cells[n] for n in sorted(numbers)}, "shaded": [held[three] for three in spaces if three in shaded],
        "lights": {n: [held[three] for three in spaces if numbers[n] in three] for n in sorted(numbers)},
        "inside": [held[three] for three in spaces if all(sides[pair] == 2 for pair in itertools.combinations(three, 2))]}


def lattice(clues, preamble, spec, board, size, made):
    """Six letters of each answer in the spaces round its number, and the rest of it in the ring, where the number is."""
    says(preamble, {"that six spaces go round each ring": r"\bsix\s+spaces\s+around\s+the\s+numbered\s+rings\b",
                    "what goes in the rings": r"\bbeginnings,\s+endings,\s+or\s+both\b.*\bin\s+the\s+numbered\s+rings\b"})
    lights, rule = made["lights"], round_rule(preamble)
    same_names(clues, [str(n) for n in lights])
    if odd := [n for n, cells in lights.items() if len(cells) != 6]:
        raise Held(f"ring {odd[0]} has not six spaces round it")
    plain = re.search(r"\bUnchecked\s+letters\s+in\s+the\s+plain\s+perimeter\b", preamble)
    checked_by(preamble, lights.values(), {*made["shaded"], *(made["inside"] if plain else ())})
    entries = [round_light(n, cells, worded(clues[str(n)]), rule, board, label=str(n)) for n, cells in lights.items()]
    labels = [[""] * size[0] for _ in range(size[1])]
    for n, (x, y) in made["numbers"].items():
        labels[y][x] = str(n)
    return {"startHidden": rule, "entries": entries, "squareLabels": labels,
            **({"marked": [{"x": x, "y": y, "shaded": True} for x, y in made["shaded"]]} if made["shaded"] else {})}


# --- seven-sided blocks ------------------------------------------------------------------------------------------------

#: The corners of a block that points up, clockwise from the far one, about the place its lines meet; and each way's quarter turns.
BLOCK = [(0, -3), (2, -2), (2, 0), (1, 2), (-1, 2), (-2, 0), (-2, -2)]
TURNS = {"up": 0, "right": 1, "down": 2, "left": 3}


def blocks_board(spec):
    """`blocks`: [x, y, which way it points, the corner its thick radius runs to, counted clockwise from the far one] of each. Block
    k is row k, and its triangles clockwise from the far corner."""
    corners = []
    for x, y, way, _ in spec["blocks"]:
        turned = BLOCK
        for _ in range(TURNS[way]):
            turned = [(-v, u) for u, v in turned]
        corners.append([(x + u, y + v) for u, v in turned])
    left, top = (min(q[k] for rim in corners for q in rim) for k in (0, 1))
    hubs = [(x - left, y - top) for x, y, _, _ in spec["blocks"]]
    corners = [[(x - left, y - top) for x, y in rim] for rim in corners]
    cells = {(k, b): [hubs[b], rim[k], rim[(k + 1) % 7]] for b, rim in enumerate(corners) for k in range(7)}
    return polygons(cells), [7, len(hubs)], {"hubs": hubs, "corners": corners, "off": (left, top)}


def in_reading_order(entries, last):
    """Lights the page does not number, each with the number of ours its place gives it: after `last`, the across ones first."""
    stands = sorted(entries, key=lambda e: (e["direction"], e["position"]["y"], e["position"]["x"]))
    for n, e in enumerate(stands, last + 1):
        e["number"] = n
    return stands


def outline(corners, start):
    """The cells with a side on the figure's edge, clockwise from cell `start`."""
    sides = {(rim[k], rim[(k + 1) % 7]): (k, b) for b, rim in enumerate(corners) for k in range(7)}
    after = {a: b for a, b in sides if (b, a) not in sides}
    side = next((side for side, at in sides.items() if at == start and side[1] in after and after.get(side[0]) == side[1]), None)
    if side is None:
        raise Held("the triangle numbered 1 is not on the edge of the figure")
    out = []
    while not out or out[0] != sides[side]:
        out.append(sides[side])
        side = (side[1], after[side[1]])
    return out


RADIUS = 0.09   # a block's thick radius, a little lighter than the line round the block


def strip(line, half=0.06):
    """The corners of a narrow strip along `line`, short of both its ends."""
    (a, b), (c, d) = line
    far = math.dist(*line)
    u, v = (c - a) / far * half, (d - b) / far * half
    return [(a + u - v, b + v + u), (c - u - v, d - v + u), (c - u + v, d - v - u), (a + u + v, b + v - u)]


def blocks(clues, preamble, spec, board, size, made):
    """A word of seven round each block from its thick radius, and one of six round each place where three blocks meet, which starts
    the page does not say where. The clues are in no order."""
    says(preamble, {"that the words of seven begin at the thick radii": r"\bseven-lettered\s+lights\b.*\bbeginning\s+at\s+the\s+thicker\s+radii\b.*\bclockwise\b",
                    "where the words of six are": r"\bwhere\s+three\s+blocks\s+meet\b.*\bsix-lettered\s+lights\b",
                    "that the clues are in no order": r"\bclues\s+are\s+given\s+in\s+no\s+special\s+order\b"})
    import drawn_art
    corners, count = made["corners"], len(spec["blocks"])
    sevens = [[((thick + k) % 7, b) for k in range(7)] for b, (*_, thick) in enumerate(spec["blocks"])]
    meets = {}
    for b, rim in enumerate(corners):
        for k, q in enumerate(rim):
            meets.setdefault(q, []).append([(k, b), ((k - 1) % 7, b)])
    sixes = [[at for two in found for at in two] for _, found in sorted(meets.items(), key=lambda kv: kv[0][::-1]) if len(found) == 3]
    lengths = Counter(str(count) for _, count in clues.values())
    if lengths != Counter({"6": len(sixes), "7": count}):
        raise Held(f"{len(sixes)} places where three blocks meet and {count} blocks, for clues of {dict(lengths)}")
    edge = outline(corners, tuple(spec["first"]))
    if not (said := re.search(r"\b([\w-]+)\s+of\s+the\s+triangles\s+have\s+one\s+side\b", preamble, re.IGNORECASE)) or said[1].casefold() != counted(len(edge)):
        raise Held(f"{len(edge)} triangles have a side on the edge of the figure, which is not what the preamble says")
    rule = {"squares": "light", "way": "clockwise"}
    k, b = spec["first"]
    squares = [["1" if (x, y) == (k, b) else "" for x in range(size[0])] for y in range(size[1])]
    entries = [light(0, "across", cells, {"lines": []}, unnumbered=True) for cells in sevens]
    entries += [round_light(0, cells, {"lines": []}, rule, board, unnumbered=True) for cells in sixes]
    entries = in_reading_order(entries, 1)
    ids = [groups.entry_id(e) for e in sorted(entries, key=lambda e: -e["length"])]
    rule["told"] = ids[:count]
    lines = [{"label": made["labels"].get(k) or k.split("-")[0], "clue": worded(clue), "among": ids[count:] if clue[1] == "6" else ids[:count]} for k, clue in clues.items()]
    u, v = middle_of(board, *size)
    art = lambda points: [[round(x - u, 3), round(y - v, 3)] for x, y in points]
    left, top = made["off"]
    laid = lambda points: [(x - left, y - top) for x, y in points]
    drawn = [{"points": art(laid(square)), "closed": True, "fill": "black"} for square in spec.get("black") or ()]
    # a dashed line is the page's faintest, and stands in place of the triangles' own side: paper over that shows its gaps
    dashes = [laid(line) for line in spec.get("dashed") or ()]
    drawn += [{"points": art(strip(line)), "closed": True, "fill": "paper", "line": False} for line in dashes]
    drawn += [{"points": art(line), "dashed": True, "width": "thin"} for line in dashes]
    drawn += [{"points": art([made["hubs"][b], rim[spec["blocks"][b][3]]]), "width": RADIUS} for b, rim in enumerate(corners)]
    drawn += [{"points": art(rim), "closed": True, "width": drawn_art.BAR} for rim in corners]
    return {"startHidden": rule, "looseClues": True, "entries": entries, "offGrid": lines, "drawn": drawn, "squareLabels": squares,
            "unclued": in_turn(board, size, edge, "The triangles on the perimeter, clockwise from the one numbered 1")}


def counted(n):
    """A count as the page spells it, from twenty: "thirty-two"."""
    ones = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
    tens = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    return tens[n // 10 - 2] + (f"-{ones[n % 10]}" if n % 10 else "") if 20 <= n < 100 else str(n)


def in_turn(board, size, run, note):
    """The `unclued` lights of a run of cells that in places only touch at a corner: one for each stretch whose cells share sides, in turn."""
    shapes, parts = tiles.corners(board, *size), [[run[0]]]
    for a, b in itertools.pairwise(run):
        if tiles.follows(board, shapes, a, b):
            parts[-1].append(b)
        else:
            parts.append([b])
    return [{"cells": [{"x": x, "y": y} for x, y in part], "note": f"{note}: part {n} of {len(parts)}"} for n, part in enumerate(parts, 1)]


# --- a pyramid, its faces folded out -----------------------------------------------------------------------------------

#: The side of a square of the base, the depth of a tier, and how far the tip is from the base, in sides of the whole base.
STONE, TIER, TIP = 2.8, 0.1258, 0.84
FACES = {"North": 0, "East": 1, "South": 2, "West": 3}


def pyramid_board(spec):
    """`base`: the numbers of its squares row by row, null for a black one. Each face's sectors are numbered clockwise round the
    pyramid, 1 to 6, and its tiers from the tip; tier 1 holds those numbers and no cell. A face is the rows after the base's, a row
    for each tier and a column for each sector."""
    base = spec["base"]
    if len(base) != 6 or any(len(row) != 6 for row in base) or spec.get("sectors") != 6 or spec.get("tiers") != 6:
        raise Held("a `pyramid` is laid for a base six squares each way and faces of 6 `sectors` and 6 `tiers`")
    side, half = 6 * STONE, 3 * STONE
    cells = {(x, y): [(x * STONE - half + a * STONE, y * STONE - half + b * STONE) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
             for y, row in enumerate(base) for x, n in enumerate(row) if n is not None}

    def on(face, tier, line):
        """Where the line `line` of a face, 0 to 6, crosses the foot of `tier`."""
        up = (6 - tier) * TIER * side
        x, y = (line / 6 - 0.5) * side * (1 - up / (TIP * side)), -half - up
        for _ in range(face):
            x, y = -y, x
        return x, y
    for face in range(4):
        for tier, k in itertools.product(range(2, 7), range(6)):
            cells[k, 6 + 5 * face + tier - 2] = [on(face, tier - 1, k), on(face, tier - 1, k + 1), on(face, tier, k + 1), on(face, tier, k)]
    return polygons(cells), [6, 26], {"on": on}


def pyramid(clues, preamble, spec, board, size, made):
    """Two tiers and every sector of a face have clues, the sectors' letters mixed; words run between two numbers of the base; and the
    legend that goes round the other tiers and then, the other way, in through the base has none."""
    says(preamble, {"how the faces are cut": r"\beach\s+face\s+has\s+six\s+horizontal\s+tiers\s+and\s+six\s+sectors\b",
                    "where the legend runs": r"\b2nd,\s+4th,\s+and\s+6th\s+tiers,\s+a\s+legend\b.*\bagainst\s+the\s+sun\b.*\bhelically,?\s+with\s+the\s+sun\b.*\bto\s+square\s+(\d+)\b",
                    "which tiers have clues": r"\b3rd\s+and\s+5th\)\s+bear\b.*\blights\s+of\s+six\s+letters\b",
                    "that the sectors are mixed": r"\bsectors\s+on\s+each\s+face\s+bear\b.*\bmixed\s+five-letter\s+lights\b",
                    "where the words of the base run": r"\bfrom\s+the\s+given\s+end-numbers\b"})
    labels, heads = made["labels"], made["heads"]
    at = {n: (x, y) for y, row in enumerate(spec["base"]) for x, n in enumerate(row) if n is not None}
    row = lambda face, tier: 6 + 5 * FACES[face] + tier - 2
    entries, lines, taken, head = [], [], set(), None

    def line(cells, way, clue, label, heading, own=None):
        nonlocal head
        entries.append(light(0, way, cells, {"lines": []}, unnumbered=True, **(own or {})))
        lines.append({**({"heading": heading} if heading != head else {}), "label": label, "clue": worded(clue)})
        head = heading
    for k, clue in clues.items():
        label, heading = labels.get(k) or k.split("-")[0], heads.get(k) or ""
        if ends := re.fullmatch(r"(\d+)-(\d+)", label):
            a, b = (at.get(int(n)) for n in ends.groups())
            run = straight_between(a, b) if a and b else None
            every = re.search(r"\ball\s+(\w+)-letter\s+words\s+unless\s+indicated\b", heading, re.IGNORECASE)
            count = int(clue[1] or 0) or (enumeration.NUMBER_WORDS.get(every[1].casefold()) if every else None)
            if not run or len(run) != count:
                raise Held(f"{label} is no straight run of the base as long as its clue says")
            line(run, "down" if run[0][0] == run[1][0] else "across", clue, label, "The Base-square", {"label": label})
            continue
        what = re.fullmatch(r"CLUES TO (TIERS 3 AND 5|SECTORS) / (North|East|South|West) Face:?", heading)
        if not what or (what[0], label) in taken or label not in (("3", "5") if what[1].startswith("TIERS") else tuple("123456")):
            raise Held(f"clue {k} is for no tier or sector of a face: {heading!r}, {label!r}")
        taken.add((what[0], label))
        if what[1].startswith("TIERS"):
            line([(x, row(what[2], int(label))) for x in range(6)], "across", clue, label, f"Tiers 3 and 5: {what[2]} Face")
        else:
            line([(int(label) - 1, row(what[2], tier)) for tier in range(2, 7)], "down", clue, label, f"Sectors: {what[2]} Face")
    if len(taken) != 32:
        raise Held(f"{len(taken)} clues for the 32 tiers and sectors")
    laid, entries = entries, in_reading_order(entries, max(at))
    for one, e in zip(lines, laid, strict=True):    # its label is a tier's or a sector's number, or two squares', not the light's own
        one["among"] = [groups.entry_id(e)]
    last = int(re.search(r"\bto\s+square\s+(\d+)\b", preamble, re.IGNORECASE)[1])
    unclued = [{"cells": [{"x": x, "y": row(face, tier)} for x in range(5, -1, -1)], "note": f"The legend: tier {tier}, {face} Face"}
               for tier in (2, 4, 6) for face in ("West", "South", "East", "North")]
    unclued.append({"cells": [{"x": x, "y": y} for x, y in inwards(at, last)], "note": f"The legend: the base, from 1 in to {last}"})
    squares = [["" if n is None else str(n) for n in row_] for row_ in spec["base"]] + [[""] * 6 for _ in range(20)]
    u, v = middle_of(board, *size)
    drawn = [{"points": [[round(a, 3), round(b, 3)] for a, b in (made["on"](face, 1, k), made["on"](face, 0.35, k))]} for face in range(4) for k in range(7)]
    for face in range(4):
        for k in range(6):
            (ax, ay), (bx, by) = made["on"](face, 0.7, k), made["on"](face, 0.7, k + 1)
            drawn.append({"words": str(k + 1), "at": [round((ax + bx) / 2 - u, 3), round((ay + by) / 2 - v, 3)], "size": 0.22, **({"turn": 90 * face if face < 3 else -90} if face else {})})
        for tier in range(2, 7):
            (ax, ay), (bx, by) = made["on"](face, tier - 0.5, 0), made["on"](face, tier - 0.5, 6)
            far = 0.5 / math.dist((ax, ay), (bx, by))
            drawn.append({"words": str(tier), "at": [round(ax - (bx - ax) * far - u, 3), round(ay - (by - ay) * far - v, 3)], "size": 0.4, **({"turn": 90 * face if face < 3 else -90} if face else {})})
    x, y = next((x, y) for y, row_ in enumerate(spec["base"]) for x, n in enumerate(row_) if n is None)
    corner = lambda a, b: [round((x + a) * STONE - 3 * STONE - u, 3), round((y + b) * STONE - 3 * STONE - v, 3)]
    drawn.append({"points": [corner(0, 0), corner(1, 0), corner(1, 1), corner(0, 1)], "closed": True, "fill": "black"})
    return {"looseClues": True, "entries": entries, "offGrid": lines, "unclued": unclued, "squareLabels": squares, "drawn": drawn}


def straight_between(a, b):
    """The squares from `a` to `b` along a row, a column or a diagonal, or None."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    long = max(abs(dx), abs(dy))
    return [(a[0] + k * dx // long, a[1] + k * dy // long) for k in range(long + 1)] if long and {abs(dx), abs(dy)} <= {0, long} else None


def inwards(at, last):
    """The squares from 1 in round the base with the sun, along its top first, to square `last`."""
    free, out = set(at.values()), [at[1]]
    way = (1, 0)
    while out[-1] != at[last]:
        x, y = out[-1]
        for _ in range(4):
            on = (x + way[0], y + way[1])
            if on in free and on not in out:
                break
            way = (-way[1], way[0])
        else:
            raise Held(f"no way in round the base comes to {last}")
        out.append(on)
    return out


# --- a figure cut by thick lines into regions, and by thin ones into their spaces ---------------------------------------

def traced(lines):
    """The spaces straight lines cut the page in, each its corners clockwise, and the figure's edge, clockwise: [(a, b), ...] from point to
    point where lines meet. `lines` are pairs of points."""
    points = {q for line in lines for q in line}
    for (a, b), (c, d) in itertools.combinations(lines, 2):
        along, across = (b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1])
        if turn := along[0] * across[1] - along[1] * across[0]:
            t = ((c[0] - a[0]) * across[1] - (c[1] - a[1]) * across[0]) / turn
            u = ((c[0] - a[0]) * along[1] - (c[1] - a[1]) * along[0]) / turn
            if -1e-6 < t < 1 + 1e-6 and -1e-6 < u < 1 + 1e-6:
                points.add((round(a[0] + t * along[0], 3), round(a[1] + t * along[1], 3)))
    near = {q: set() for q in points}
    for a, b in lines:
        for p, q in itertools.pairwise(sorted(q for q in points if on_line(q, a, b))):
            near[p].add(q)
            near[q].add(p)
    ahead = {}
    for at, others in near.items():
        turned = sorted(others, key=lambda q: math.atan2(q[1] - at[1], q[0] - at[0]))
        ahead |= {(q, at): (at, turned[k - 1]) for k, q in enumerate(turned)}
    spaces, edge = [], []
    while ahead:
        side, run = next(iter(ahead)), []
        while side in ahead:
            run.append(side)
            side = ahead.pop(side)
        if sum(a[0] * b[1] - a[1] * b[0] for a, b in run) > 0:
            spaces.append(run)
        else:
            edge.append([(b, a) for a, b in reversed(run)])
    if len(edge) != 1:
        raise Held("the lines of the figure are not all joined")
    return spaces, edge[0]


def on_line(q, a, b):
    """Whether `q` lies on the line from `a` to `b`."""
    return abs(math.dist(a, q) + math.dist(q, b) - math.dist(a, b)) < 1e-4


def patches_board(spec):
    """`thick` and `thin`: lines of two points or more, [x, y] in the sides of a small square of the figure. A space stands in the row
    its middle is so many squares down the figure, in its turn from the left."""
    drawn = {k: [(tuple(a), tuple(b)) for line in spec[k] for a, b in itertools.pairwise(line)] for k in ("thick", "thin")}
    spaces, edge = traced(drawn["thick"] + drawn["thin"])
    heavy = lambda side: any(on_line(side[0], a, b) and on_line(side[1], a, b) for a, b in drawn["thick"])
    if not all(map(heavy, edge)):
        raise Held("the edge of the figure is not all thick")
    top = min(q[1] for side in edge for q in side)
    middle = [tuple(sum(a[k] for a, _ in run) / len(run) for k in (0, 1)) for run in spaces]
    rows = {}
    for n in sorted(range(len(spaces)), key=lambda n: middle[n]):
        rows.setdefault(int(middle[n][1] - top), []).append(n)
    place = {n: (x, y) for y, row in rows.items() for x, n in enumerate(row)}
    beside = {side: n for n, run in enumerate(spaces) for side in run}
    region, pairs = {n: n for n in place}, set()
    for (a, b), n in beside.items():
        if (other := beside.get((b, a))) is None:
            continue
        if heavy((a, b)):
            pairs.add(frozenset((n, other)))
        elif region[n] != region[other]:
            old, one = region[other], region[n]
            region = {k: one if r == old else r for k, r in region.items()}
    if odd := [pair for pair in pairs if len({region[n] for n in pair}) == 1]:
        raise Held(f"a thick line ends inside a region, beside the space {place[min(odd[0])]}")
    parts = {}
    for n, r in region.items():
        parts.setdefault(r, []).append(n)
    bends = lambda run: [b for (a, b), (_, c) in zip(run, [*run[1:], run[0]], strict=True) if not on_line(b, a, c)]
    cells = {place[n]: bends(spaces[n]) for n in sorted(place, key=lambda n: place[n][::-1])}
    rim = [n for n, _ in itertools.groupby(beside[side] for side in edge)]
    return polygons(cells), [max(map(len, rows.values())), max(rows) + 1], {
        "regions": [(tuple(sum(middle[n][k] for n in part) / len(part) for k in (0, 1)), [place[n] for n in part]) for part in parts.values()],
        "pairs": sorted(sorted(map(place.get, pair)) for pair in pairs), "rim": [place[n] for n in rim],
        "triangles": {at for at, corners in cells.items() if len(corners) == 3}, "thick": drawn["thick"]}


def patches(clues, preamble, spec, board, size, made):
    """A word round the spaces of each region, and spaces either side of a thick line alike. `lists` are the page's headings in order, each
    with how many clues it has: one heading says how long its words are, and the preamble which list is in the order of the regions,
    column by column. A clue of another is for any region of its size. `starred` are the clues whose words go anti-clockwise."""
    says(preamble, {"which way a word goes round": r"\bentered\s+clockwise\s+in\s+a\s+region\b",
                    "what the spaces either side of a line hold": r"\badjacent\s+spaces\s+in\s+neighbouring\s+regions\s+carry\s+the\s+same\s+letter\b"})
    starred = spec.get("starred") or []
    if bool(starred) != bool(re.search(r"\bthose\s+marked\s+\*[^.]*\banti-?clockwise\b", preamble, re.IGNORECASE)) or not set(starred) <= set(clues):
        raise Held("the clues marked * are not those of the page")
    if sum(spec["lists"].values()) != len(clues):
        raise Held(f"{len(clues)} clues for lists of {list(spec['lists'].values())}")
    rule, entries, lines, names = {"squares": "light"}, [], [], iter(clues)
    by_size, listed = {}, {}
    for middle, part in sorted(made["regions"], key=lambda r: (round(r[0][0], 1), r[0][1])):
        by_size.setdefault(len(part), []).append(part)
    for heading, count in spec["lists"].items():
        long = re.match(r"(\d+)-clues\b", heading, re.IGNORECASE)
        if not long or len(by_size.get(int(long[1]), ())) != count or int(long[1]) in listed:
            raise Held(f"{count} clues under {heading!r} for regions of {({k: len(v) for k, v in by_size.items()})}")
        listed[int(long[1])] = heading, [next(names) for _ in range(count)]
    if set(listed) != set(by_size):
        raise Held(f"no list is for the regions of {sorted(set(by_size) - set(listed))}")
    laid = {n: [round_light(0, part, {"lines": []}, rule, board, unnumbered=True) for part in parts] for n, parts in by_size.items()}
    entries = in_reading_order([e for some in laid.values() for e in some], 0)
    for n, (heading, some) in listed.items():
        ids, head = [groups.entry_id(e) for e in laid[n]], {"heading": heading}
        ordered = re.search(rf"\b{n}-clues\b[^.]*\bin\s+order,\s+starting\s+from\s+the\s+topmost\s+\w+\s+of\s+the\s+left-hand\s+column\s+and\s+reading\s+"
                            r"from\s+top\s+to\s+bottom\s+of\s+each\s+column\b", preamble, re.IGNORECASE)
        if not ordered and not re.search(rf"\b{n}-(?:\s+and\s+\d+-)?\s*clues\s+are\s+not\s+in\s+any\s+special\s+order\b", preamble, re.IGNORECASE):
            raise Held(f"the preamble does not say what order the {n}-clues are in")
        for k, name in enumerate(some):
            label = (made["labels"].get(name) or name.split("-")[0]).rstrip("*. ") + ("*" if name in starred else "")
            lines.append({**head, "label": label, "clue": worded(clues[name]), "among": [ids[k]] if ordered else ids})
            head = {}
    u, v = middle_of(board, *size)
    body = {"startHidden": rule, "looseClues": True, "entries": entries, "offGrid": lines, "edgesMatch": [[list(a), list(b)] for a, b in made["pairs"]],
            "drawn": [{"points": [[round(x - u, 3), round(y - v, 3)] for x, y in line], "width": "bar"} for line in made["thick"]]}
    if said := re.search(r"\bthe\s+([\w-]+)\s+spaces\s+on\s+the\s+rim\b", preamble, re.IGNORECASE):
        says(preamble, {"where the rim is read from": r"\bstarting\s+at\s+the\s+top\s+left-hand\s+triangular\s+space\s+and\s+reading\s+clockwise\b"})
        rim, what = made["rim"], "The rim"
        if said[1].casefold() == counted(len(some := [at for at in rim if at in made["triangles"]])):   # a page may count its triangular spaces alone
            rim, what = some, "The triangular spaces of the rim"
        elif said[1].casefold() != counted(len(rim)):
            raise Held(f"{len(rim)} spaces are on the rim, which is not what the preamble says")
        first = rim.index(min(rim, key=lambda at: at[::-1]))
        body["unclued"] = in_turn(board, size, rim[first:] + rim[:first], f"{what}, clockwise from the top left")
    return body


# --- a football, its faces laid out flat -------------------------------------------------------------------------------

def football_board(spec):
    cells, hubs, met = football.board(spec)
    made = polygons(cells)
    left, top = (min(q[k] for q in made["points"]) for k in (0, 1))
    made["points"] = [[round(x - left, 3), round(y - top, 3)] for x, y in made["points"]]
    return made, [12, 32], {"cells": cells, "met": met, "hubs": {n: (x - left, y - top) for n, (x, y) in hubs.items()}}


def soccer(clues, preamble, spec, board, size, made):
    """Two words round each face, end to end, neither where it starts nor its way told. The page numbers the hexagons, and each has the two
    clues of its number; a pair of clues in Roman numerals is for a pentagon, and nothing says which. The numbers stand inside the hexagons,
    in no square of a light, so each light's own number is ours."""
    words = football.words_said(preamble)
    if not football.BALL.search(preamble) or words != 2:
        raise Held("the preamble does not say that two entries run round each shape of the surface of a football, each either way")
    roman = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii"]
    names = [*roman, *(str(n) for n in range(1, 21))]
    if list(clues) != [key for name in names for key in (name, f"{name}-2")]:
        raise Held("the page's clues are not two for each of i to xii and then two for each of 1 to 20")
    rule, rings = {"squares": "light", "words": words}, {n: [at for at in made["cells"] if at[1] == n - 1] for n in sorted(made["hubs"])}
    entries = [round_light(n, ring, {"lines": []}, rule, board, unnumbered=True) for n, ring in rings.items()]
    lines, pentagons = [], [f"{n}-across" for n in rings if n > 20]
    for key, clue in clues.items():
        name = key.removesuffix("-2")
        lines.append({**({"heading": {"i": "Pentagons", "1": "Hexagons"}[key]} if key in ("i", "1") else {}), "label": name, "clue": worded(clue),
                      "among": pentagons if name in roman else [f"{name}-across"]})
    u, v = middle_of(board, *size)
    return {"startHidden": rule, "looseClues": True, "entries": entries, "offGrid": lines, "edgesMatch": [[list(a), list(b)] for a, b in made["met"]],
            "drawn": [{"words": str(n), "at": [round(x - u, 3), round(y - v, 3)], "size": 1} for n, (x, y) in made["hubs"].items() if n <= 20]}


# --- a globe as two round maps -----------------------------------------------------------------------------------------

def globe_typing(t):
    """A reader's typing with the heading of the paragraphs off the end of the preamble, and the words a reader put in a clue's label after
    its letter ("b. (2, 3, 4, etc.)") before the clue, where the other reader has them."""
    more = {k: m[1] for k, v in (t.get("labels") or {}).items() if k in t["clues"] and (m := re.fullmatch(rf"{re.escape(k)}\.\s+(\(.*\))", v or ""))}
    return {**t, "preamble": re.sub(r"\s+LONGITUDINAL CLUES \(1 to \d+\)$", "", t.get("preamble") or ""),
            "labels": {k: v for k, v in (t.get("labels") or {}).items() if k not in more},
            "clues": {k: {**c, "clue": f"{more[k]} {c.get('clue') or ''}"} if k in more else c for k, c in t["clues"].items()}}


def globe_board(spec):
    """`left` and `right`, each map as a reader sees it: `rings`, the cells of each ring from the rim in; the thick lines, `bars` the
    line before a cell clockwise, `inner` the arc nearer the pole and `outer` the rim; `marks` the numbers, `hub` the pole's and
    `shaded`, each {ring: cells}, a ring's cells numbered clockwise from the first that begins after the top; `turn` how far
    past it that one begins, in sixths of a cell."""
    left, right = spec["left"], spec["right"]
    (cols, *_), rows = left["rings"], [len(m["rings"]) for m in (left, right)]
    if {*left["rings"], *right["rings"]} != {cols}:
        raise Held("the rings of the two maps do not all have as many cells")
    deep, place = sum(rows), {}
    for ring, s in itertools.product(range(rows[0]), range(1, cols + 1)):
        place["left", ring, s] = (cols - s, rows[0] - ring)
    for ring, s in itertools.product(range(rows[1]), range(1, cols + 1)):
        place["right", ring, s] = (s % cols, rows[0] + 1 + ring)
    listed = lambda side, key: {place[side, int(ring), s] for ring, cells in (spec[side].get(key) or {}).items() for s in map(int, cells)}
    # On the left map the line before a cell clockwise is on the far side of it, and the next column begins there.
    before = {((x - 1) % cols, y) for x, y in listed("right", "bars")} | listed("left", "bars")   # the cells with a bar after them, eastwards
    rims = [{x for x, _ in listed(side, "outer")} for side in ("left", "right")]
    if rims[0] != rims[1]:
        raise Held(f"the thick arcs on the two rims do not meet: {sorted(rims[0] ^ rims[1])}")
    above = {(x, y) for x, y in listed("left", "inner")} | {(x, y + 1) for x, y in listed("right", "inner")} | {(x, rows[0] + 1) for x in rims[0]}
    pole = lambda x, y: (0, y) if y in (0, deep + 1) else (x, y)
    down = []
    for x in range(cols):
        runs = [[(0, 0)]]
        for y in range(1, deep + 2):
            runs += [[]] if (x, y) in above else []
            runs[-1].append(pole(x, y))
        down += [run for run in runs if len(run) > 1]
    across = []
    for y in range(1, deep + 1):
        starts = [x for x in range(cols) if ((x - 1) % cols, y) in before]
        if not starts:
            raise Held(f"a ring has no bar, and nothing says where its light starts: row {y}")
        for a, b in zip(starts, [*starts[1:], starts[0] + cols], strict=True):
            across += [[(x % cols, y) for x in range(a, b)]] if b - a > 1 else []
    labels = {(0, 0): left["hub"], (0, deep + 1): right["hub"]}
    labels |= {place[side, int(ring), int(s)]: int(n) for side in ("left", "right") for ring, marks in spec[side]["marks"].items() for s, n in marks.items()}
    begun = {run[0] for run in (*across, *down)}
    if sorted(labels.values()) != list(range(1, len(labels) + 1)) or begun != {*labels} - {(0, deep + 1)}:
        raise Held(f"the numbers are not one for each cell a light starts in and the last pole's: {sorted(begun ^ ({*labels} - {(0, deep + 1)}))[:4]}")
    bars = [[x, y, (x + 1) % cols, y] for x, y in sorted(before, key=lambda at: at[::-1])] + [[*pole(x, y - 1), *pole(x, y)] for x, y in sorted(above, key=lambda at: at[::-1])]
    board = {"net": "globe", "hemispheres": rows, "turn": [round(m["turn"] * 60 / cols, 3) for m in (left, right)], "bars": bars}
    return board, [cols, deep + 2], {"across": across, "down": down, "numbers": labels, "shaded": sorted(listed("left", "shaded") | listed("right", "shaded"))}


def globe(clues, preamble, spec, board, size, made):
    """Lights along the rings, each clued by its number, and lights from pole to pole, which two paragraphs hide the anagrams of: the
    first those that start at the pole, the second the others in the order of their numbers. The shaded band holds a phrase with no clue."""
    says(preamble, {"that the two maps are a globe": nets.GLOBE.pattern, "that the lights from pole to pole are hidden in two paragraphs":
                    r"\blongitudinal\s+lights\s+occur\s+as\s+hidden\s+anagrams\s+in\s+the\s+two\s+quoted\s+paragraphs\b",
                    "in what order they come": r"\bclued\s+in\s+their\s+proper\s+longitudinal\s+sequence\b", "that the others are clued": r"\blatitudinal\s+lights\s+are\s+clued\s+normally\b"})
    band = re.search(r"\bshaded\s+band\s+containing\s+\(commencing\s+at\s+(\d+)\)", preamble, re.IGNORECASE)
    numbers, shaded = made["numbers"], set(made["shaded"])
    lone = [run for run in made["across"] if set(run) == shaded]
    if not band or len(lone) != 1 or numbers[lone[0][0]] != int(band[1]):
        raise Held("the shaded cells are not one light round the globe from the number the preamble says")
    runs = {numbers[run[0]]: run for run in made["across"] if run != lone[0]}
    same_names(clues, {"a", "b", *map(str, runs)})
    if off := [n for n, run in runs.items() if sum(map(int, re.findall(r"\d+", clues[str(n)][1] or ""))) != len(run)]:
        raise Held(f"clue {off[0]} is not as long as its light")
    entries = [light(n, "across", run, worded(clues[str(n)]), **({"label": made["labels"][str(n)]} if str(n) in made["labels"] else {})) for n, run in sorted(runs.items())]
    first, rest = [[run for run in made["down"] if (run[0] == (0, 0)) is pole] for pole in (True, False)]
    first.sort(key=lambda run: run[1])
    down, ids = loose({k: ("down", run, {}) for k, run in enumerate([*first, *rest])}, max(numbers.values()))
    order = [ids[k] for k in sorted(range(len(first), len(ids)), key=lambda k: numbers[[*first, *rest][k][0]])]
    lines = [{"label": "a", "clue": worded(clues["a"]), "answers": len(first), "among": [ids[k] for k in range(len(first))], "heading": "Longitudinal clues"},
             {"label": "b", "clue": worded(clues["b"]), "answers": len(rest), "among": order}]
    labels = [[""] * size[0] for _ in range(size[1])]
    for (x, y), n in numbers.items():
        labels[y][x] = str(n)
    return {"looseClues": True, "entries": entries + down, "offGrid": lines, "squareLabels": labels,
            "unclued": [{"cells": [{"x": x, "y": y} for x, y in lone[0]], "note": "A short popular phrase"}],
            "marked": [{"x": x, "y": y, "shaded": True} for x, y in made["shaded"]]}


# --- a hexagon cut in six wedges, its words named by the numbers they pass ---------------------------------------------

#: The wedges as a reader names them, in the order a row of the grid goes round.
WEDGES = ("top", "upper right", "lower right", "bottom", "lower left", "upper left")


def hexagram_board(spec):
    """`numbers` {"12": [wedge, ring from the outside, cell clockwise], ...}; `star`, where the page marks the first cell of its chain."""
    rings = spec["rings"]
    spot = lambda at: (WEDGES.index(at[0]) * (rings + 1 - at[1]) + at[2] - 1, at[1] - 1)
    at = {n: spot(where) for n, where in spec["numbers"].items()}
    board, size = {"net": "web", "sides": 6}, [6 * rings, rings]
    if set(at) != {str(n) for n in range(1, len(at) + 1)} or len(set(at.values())) != len(at):
        raise Held("the numbers of the hexagon are not 1, 2, 3 ... each in a cell of its own")
    if any(not (1 <= ring <= rings and 1 <= k <= rings + 1 - ring) for _, ring, k in spec["numbers"].values()):
        raise Held("a number of the hexagon stands in no cell of it")
    return board, size, {"at": at, "star": spot(spec["star"]) if spec.get("star") else None}


def shortest(beside, a, b):
    """Every shortest way from cell `a` to cell `b`, each cell beside the last."""
    ways, done = [[a]], {a}
    while ways and not any(way[-1] == b for way in ways):
        ways = [[*way, to] for way in ways for to in beside[way[-1]] if to not in done]
        done |= {way[-1] for way in ways}
    return [way for way in ways if way[-1] == b]


def hexagram(clues, preamble, spec, board, size, made):
    """A word goes from number to number of its clue's name, the shortest way, and along their ring where both stand in one. Its
    count must be that many cells. Where the page leaves two such ways, the light has both (two_routes); more hold the page. One chain
    of words goes round to the centre."""
    says(preamble, {"where the chain goes": r"\bword-chain\b.*\brunning\s+clockwise\s+to\s+the\s+cent(?:re|er)\b",
                    "how a name shows where its word goes": r"\bnumbers\s+will\s+suffice\s+to\s+show\s+the\s+running\s+of\s+the\s+words\b"})
    has, at = tiles.corners({"shape": "tiles", **board}, *size), made["at"]
    beside = {a: [b for b in has if b != a and tiles.follows(board, has, a, b)] for a in has}
    first = made["star"] if re.search(r"\bat\s+the\s+asterisk\b", preamble) else at.get("1") if re.search(r"\bat\s+1\b", preamble) else None
    if first != (0, 0):
        raise Held("the chain does not begin in the first cell of the top, where the preamble says it does")
    entries = []
    for k, (name, clue) in enumerate(clues.items(), 1):
        label = re.sub(r"-+", "-", made["labels"].get(name) or "")
        passed = label.split("-")
        if not re.fullmatch(r"\d+(-\d+){1,2}", label) or not set(passed) <= set(at):
            raise Held(f"clue {name} is not named by two or three numbers of the hexagon: {label!r}")
        runs = [[at[passed[0]]]]
        for a, b in itertools.pairwise(at[n] for n in passed):
            ways = shortest(beside, a, b)
            if a[1] == b[1]:
                ways = [way for way in ways if {y for _, y in way} == {a[1]}]
            runs = [[*run, *way[1:]] for run in runs for way in ways]
        if len(runs) not in (1, 2):
            raise Held(f"{label} may go {len(runs)} ways, and the page does not say which")
        run, *other = two_routes.ordered(runs)
        if clue[1] and total(clue[1]) != len(run):
            raise Held(f"{label} has {len(run)} cells, its count is ({clue[1]})")
        entries.append(light(k, "across", run, worded(clue), label=label,
                             **({two_routes.KEY: [{"x": x, "y": y} for x, y in other[0]]} if other else {})))
    labels = [[""] * size[0] for _ in range(size[1])]
    for n, (x, y) in at.items():
        labels[y][x] = n
    if made["star"]:
        x, y = made["star"]
        if labels[y][x]:
            raise Held("the asterisk stands in a numbered cell")
        labels[y][x] = "*"
    return {"squareLabels": labels, "entries": entries,
            "unclued": [{"cells": [{"x": x, "y": y} for x in range(6 * (size[1] - y))], "note": f"The word-chain, clockwise to the centre: ring {y + 1} of {size[1]}"}
                        for y in range(size[1])]}


# --- clock patience: a dial of cards, and a pile in the middle of it ---------------------------------------------------

ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII")
#: How deep a ring of the dial is, how far from its middle the innermost begins, and a card of the pile, across and down.
DEEP, HUB, PILED = 1.1, 2.9, (1.7, 0.95)


def dial_board(spec):
    """`starts` {"A": [ring from the outside, hour], ...}: the cells with a letter, each after a thick line; `pile`: the words beside the
    cards in the middle, [words, "left" or "right", which card], and `"below"` where XIII stands under them."""
    starts, rings = spec["starts"], 4
    if any(not (1 <= ring <= rings and 1 <= hour <= 12) for ring, hour in starts.values()) or len({tuple(at) for at in starts.values()}) != len(starts):
        raise Held("a letter of the dial stands in no cell of its own")
    rim, (wide, high) = HUB + rings * DEEP, PILED
    on = lambda far, turn: [round(far * math.sin(math.radians(turn)), 3), round(-far * math.cos(math.radians(turn)), 3)]
    spin = {"times": 12, "turn": 30, "about": [0, 0]}
    side, top = wide / 2, -high * 2
    board = {"curves": [{"circle": [0, 0, round(HUB + k * DEEP, 3)]} for k in range(rings + 1)] + [{"points": [on(HUB, 15), on(rim, 15)], "repeat": [spin]}]
             + [{"points": [[-side, top], [side, top], [side, -top], [-side, -top], [-side, top]]}]
             + [{"points": [[-side, round(top + k * high, 3)], [side, round(top + k * high, 3)]]} for k in (1, 2, 3)],
             "cells": [{"at": [0, k], "in": on(rim - (k + .5) * DEEP, 30), "repeat": [{**spin, "at": [1, 0]}]} for k in range(rings)]
             + [{"at": [12, k], "in": [0, round(top + (k + .5) * high, 3)]} for k in range(4)],
             "bars": [[(hour - 2) % 12, ring - 1, hour - 1, ring - 1] for ring, hour in starts.values()]}
    drawn = [{"words": ROMAN[k], "at": on(rim + 0.8, 30 * (k + 1)), "size": 0.6} for k in range(12)]
    drawn.append({"words": ROMAN[12], "at": [0, round(-top + .45 if spec.get("below") else top - .45, 3)], "size": 0.6})
    for words, way, card in spec["pile"]:
        for k, one in enumerate(words.split("\n")):
            drawn.append({"words": one, "at": [round((side + .1 + .094 * len(one)) * (-1 if way == "left" else 1), 3), round(top + (card - .5) * high + .4 * k, 3)], "size": 0.27})
    return board, [13, rings], {"drawn": drawn}


def dial(clues, preamble, spec, board, size, made):
    """The pack dealt round the clock: four cards at each hour and four in the middle are the Roman numerals' lights, and the cards from
    one thick line to the next in a ring a letter's. Each light is clued by its cards' ranks and, in the second list, by their suits."""
    says(preamble, {"that the numerals are the radial lights": r"\bRoman\s+numerals\s+refer\s+to\s+radial\s+lights\s+and\s+letters\s+to\s+circular\s+lights\b",
                    "what the first clues are of": r"\bSection\s+I\s+concerns\s+only\s+the\s+pip-values\b", "what the second are of": r"\bSection\s+II\s+concerns\s+only\s+the\s+suits\b",
                    "that a cell takes a card": r"\binsert\s+both\s+the\s+rank\s+and\s+(?:the\s+)?suit\s+of\s+each\s+card\b"})
    lights = {name: ("down", [(k, y) for y in range(4)]) for k, name in enumerate(ROMAN)}
    first = {(ring, hour): name for name, (ring, hour) in spec["starts"].items()}
    for (ring, hour), name in sorted(first.items(), key=lambda at: at[1]):
        long = next(n for n in range(1, 13) if (ring, (hour - 1 + n) % 12 + 1) in first)
        if long != 4:
            raise Held(f"light {name} has {long} cells from one thick line to the next, and a light is of four cards")
        lights[name] = ("across", [((hour - 1 + n) % 12, ring - 1) for n in range(long)])
    same_names(clues, [name + part for part in ("", "-2") for name in lights])
    labels = [[""] * size[0] for _ in range(size[1])]
    for (ring, hour), name in first.items():
        labels[ring - 1][hour - 1] = name
    return {"numeric": True, "squaresHold": "card", "squareLabels": labels, "drawn": made["drawn"],
            "entries": [light(k, way, cells, worded(clues[name]), label=name, alsoClued=[worded(clues[f"{name}-2"])])
                        for k, (name, (way, cells)) in enumerate(lights.items(), 1)]}


# --- a brick wall: a word round each long brick, and plants along, up and across it --------------------------------------

def wall_board(spec):
    """`courses`, from the top: the bricks of each from the left, ["the number in it" or "", how wide it is]."""
    cells, numbers, courses = {}, {}, spec["courses"]
    for y, course in enumerate(courses):
        step, left = 2 if len(course) <= len(courses[0]) // 2 else 1, 0
        for k, (number, wide) in enumerate(course):
            cells[k * step, y] = [(left, y), (left + wide, y), (left + wide, y + 1), (left, y + 1)]
            left += wide
            if number:
                numbers[number] = (k * step, y)
        if left != len(courses[0]):
            raise Held(f"course {y + 1} of the wall is {left:g} wide, and the first {len(courses[0])}")
    if list(numbers) != [str(n) for n in range(1, len(numbers) + 1)]:
        raise Held("the bricks are not numbered from 1 in the order of their courses")
    return polygons(cells), [len(courses[0]), len(courses)], {"cells": cells, "numbers": numbers}


def wall(clues, preamble, spec, board, size, made):
    """A clue's word fills its numbered brick and the bricks that touch that above and below, in no order the page gives. The climber
    goes up the left end, five plants go on from its foot round the other sides, and one goes across each course of long bricks."""
    rounds = r"\bFive\s+more\b.*\bfrom\s+left\s+to\s+right\s+along\s+the\s+bottom\b.*\bclimb\s+the\s+far\s+end\s+and\s+run\s+back\s+across\s+the\s+top\s+\(([\d,\s]+)\)"
    says(preamble, {"where the climber goes": r"\bplant\s+\(\d+\b[^)]*\)\s+climbs\s+the\s+wall\s+from\s+A\s+to\s+B\b", "where the five plants go": rounds,
                    "that a plant goes across each course of long bricks": r"\bseven-letter\s+plants\s+run\s+across\s+the\s+stretchers\b",
                    "that a clue's word is grouped round its brick": r"\bwords\s+grouped\s+round\s+the\s+stretchers\b"})
    cells, numbers, last = made["cells"], made["numbers"], size[1] - 1
    same_names(clues, list(numbers))
    span = lambda at: (cells[at][0][0], cells[at][1][0])
    near = {n: [at, *(b for b in cells if abs(b[1] - at[1]) == 1 and span(b)[0] < span(at)[1] and span(at)[0] < span(b)[1])] for n, at in numbers.items()}
    if wrong := [n for n, group in near.items() if len(group) not in (5, 7)]:
        raise Held(f"bricks {', '.join(wrong)} do not touch four or six others")
    course = lambda y: sorted(at for at in cells if at[1] == y)
    climb = [course(y)[0] for y in range(last, -1, -1)]
    about = [*course(last)[1:], *(course(y)[-1] for y in range(last - 1, 0, -1)), *course(0)[:0:-1]]
    first, lengths = re.search(r"\((\d+)", preamble), [int(n) for n in re.search(rounds, preamble, re.IGNORECASE | re.DOTALL)[1].split(",")]
    if int(first[1]) != len(climb) or sum(lengths) != len(about):
        raise Held(f"the climber has {len(climb)} bricks and the five plants {len(about)}, and the preamble gives them ({first[1]}) and {lengths}")
    runs = [(climb, f"The climbing plant ({first[1]}), from A up to B")]
    for k, long in enumerate(lengths):
        runs.append((about[sum(lengths[:k]):][:long], f"A flowering plant ({long}), number {k + 1} of five along the bottom, up the far end and back across the top"))
    runs += [(course(y), "A plant across the stretchers, from the climber's letter") for y in sorted({y for _, y in numbers.values()})]
    rule = {"squares": "light", "centre": "any", "way": "any"}
    labels = [[""] * size[0] for _ in range(size[1])]
    for n, (x, y) in numbers.items():
        labels[y][x] = n
    u, v = middle_of(board, *size)
    return {"startHidden": rule, "squareLabels": labels, "entries": [round_light(int(n), group, worded(clues[n]), rule, board) for n, group in near.items()],
            "unclued": [{"cells": [{"x": x, "y": y} for x, y in run], "note": note} for run, note in runs],
            "drawn": [{"words": name, "at": [round(-u - 0.5, 3), round(y - v, 3)], "size": 0.7} for name, y in (("B", 0.5), ("A", last + 0.5))]}


# --- cards on a table, some lying over others ----------------------------------------------------------------------------

#: Where a light's letter stands by its first card: which way out from the middle of the card.
SIDES = {"N": (0, -1), "NE": (1, -1), "E": (1, 0), "SE": (1, 1), "S": (0, 1), "SW": (-1, 1), "W": (-1, 0), "NW": (-1, -1)}


def part_seen(card, over):
    """The corners of what shows of a card, (left, top, right, bottom), under those that lie over it: its largest piece."""
    near = [o for o in over if o[0] < card[2] and o[2] > card[0] and o[1] < card[3] and o[3] > card[1]]
    xs, ys = (sorted({v for c in [card, *near] for v in (c[k], c[k + 2]) if card[k] <= v <= card[k + 2]}) for k in (0, 1))
    left = {(i, j) for i, (a, b) in enumerate(itertools.pairwise(xs)) for j, (c, d) in enumerate(itertools.pairwise(ys))
            if not any(o[0] < b and o[2] > a and o[1] < d and o[3] > c for o in near)}
    pieces = []
    while left:
        piece, todo = set(), [left.pop()]
        while todo:
            i, j = todo.pop()
            piece.add((i, j))
            todo += (beside := left & {(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)})
            left -= beside
        pieces.append(piece)
    if not pieces:
        raise Held("a card is wholly under others, so no answer could be written in it")
    seen = max(pieces, key=lambda piece: sum((xs[i + 1] - xs[i]) * (ys[j + 1] - ys[j]) for i, j in piece))
    after = {}
    for i, j in seen:
        for a, b, beyond in (((i, j), (i + 1, j), (i, j - 1)), ((i + 1, j), (i + 1, j + 1), (i + 1, j)),
                             ((i + 1, j + 1), (i, j + 1), (i, j + 1)), ((i, j + 1), (i, j), (i - 1, j))):
            if beyond not in seen:
                after[a] = b
    round_it = [min(after)]
    while (q := after[round_it[-1]]) != round_it[0]:
        round_it.append(q)
    if len(round_it) != len(after):
        raise Held("what shows of a card is not one plain outline")
    bends = [q for k, q in enumerate(round_it) if not any(round_it[k - 1][v] == q[v] == round_it[(k + 1) % len(round_it)][v] for v in (0, 1))]
    return [(xs[i], ys[j]) for i, j in bends]


def cards_typing(t):
    """One reader's page of sums, the count in brackets after a sum part of its words: "2²·5·11 (23)", the sum of the ranks,
    and "(Rev)" before a clue part of its light's name. A row of dashes, no clue given (Listener 2893), keeps its count as a word's does."""
    one = lambda c: {**c, "clue": f"{c['clue']} ({c['enum']})", "enum": None} if c.get("enum") and re.search(r"\d", c.get("clue") or "") and not re.search(r"[A-Za-z]{2}", c["clue"]) else c
    clues, labels = {k: one(c) for k, c in t["clues"].items()}, dict(t.get("labels") or {})
    for k, c in clues.items():   # "g (Rev) Prime number": what stands between a light's letter and its clue says the way it is entered
        if k not in labels and (m := re.match(r"(\(rev\.?\))\s+(?=\S)", c.get("clue") or "", re.IGNORECASE)):
            clues[k], labels[k] = {**c, "clue": c["clue"][m.end():]}, f"{re.sub(r'-(?:across|down)(?:-[0-9]+)?$', '', k)} {m[1]}"
    return {**t, "clues": clues, "labels": labels}


def cards_board(spec):
    """`rows`: runs of cards, [the first one's left, its top, the next one's step along, and down, how many], each card lying over those
    named before it; a run with cards of another size than `card` [wide, high] says it after. A card is "run.place", from 1."""
    held = {}
    for r, (x, y, along, down, count, *other) in enumerate(spec["rows"], 1):
        wide, high = other or spec["card"]
        for k in range(count):
            a, b = x + k * along, y + k * down
            held[f"{r}.{k + 1}"] = tuple(round(v, 3) for v in (a, b, a + wide, b + high))
    for c in [*(c for _, *of in spec["names"].values() for c in of), *(c for *_, c in spec.get("letters") or ()), *(spec.get("shaded") or ())]:
        held[c]   # a card the row names and does not lay holds the page
    if len(held) > 52:
        raise Held(f"{len(held)} cards are more than a pack")
    order = list(held.values())
    shapes = {name: part_seen(card, order[k + 1:]) for k, (name, card) in enumerate(held.items())}
    middle = lambda card, k: (card[k] + card[k + 2]) / 2

    def places(k):
        out = []
        for v in sorted({middle(c, k) for c in order}):
            if not out or v - out[-1][-1] > 0.1:
                out.append([])
            out[-1].append(v)
        return {v: n for n, some in enumerate(out) for v in some}
    across, down = places(0), places(1)
    at = {name: (across[middle(c, 0)], down[middle(c, 1)]) for name, c in held.items()}
    if len(set(at.values())) != len(at):
        raise Held("two cards come to one square of the grid")
    return polygons({at[name]: shapes[name] for name in sorted(at, key=lambda n: at[n][::-1])}), [max(across.values()) + 1, max(down.values()) + 1], {"at": at, "held": held}


def cards(clues, preamble, spec, board, size, made):
    """Sums of the ranks and of the suits of the cards in each line of a table, a letter by its first card; a second list's clue,
    "a-2", is a further clue to the light of its first, or its only one where the page says that not every line is clued in both.
    Sums of several lights, under no letter, are lines of their own."""
    says(preamble, {"that a card's rank and suit go in its square": r"\brank\s+and\s+(?:the\s+)?suit\s+of\s+each\s+(?:of\s+the\s+\d+\s+cards|card)\b"
                                                                   r"|\bcards['\u2019]\s+face\s+values\s+are\s+given\s+by\b[^.]*\band\s+their\s+suits\s+by\b"})
    at, held, labels = made["at"], made["held"], made["labels"]
    fold = len({name.casefold() for name in spec["names"]}) == len(spec["names"])   # a typing may have the letters small
    plain = lambda name: name.casefold() if fold else name
    sums = [k for k in clues if re.fullmatch(r"unnumbered-\d+", k)]
    lists = {}
    for k in clues:
        if k not in sums:
            name, nth = re.fullmatch(r"(.+?)(?:-(?:across|down|diagonal))?(?:-(\d+))?", k).groups()
            if lists.setdefault(int(nth or 1), {}).setdefault(plain(name), k) != k:
                raise Held(f"two clues are named {name}")
    if sorted(lists) not in ([1], [1, 2]):
        raise Held(f"the page has {len(lists)} lists of clues, not one or two")
    some = re.search(r"\bnot\s+every\s+row\s+and\s+column\s+is\s+clued\b", preamble or "", re.I)
    for of in [{name for of in lists.values() for name in of}] if some else lists.values():
        same_names(of, [plain(name) for name in spec["names"]])
    shaded, entries, drawn = [at[c] for c in spec.get("shaded") or ()], [], []
    u, v = middle_of(board, *size)
    art = lambda *points: [[round(x - u, 3), round(y - v, 3)] for x, y in points]
    arrows = lambda name: name in spec["arrows"] if isinstance(spec.get("arrows"), list) else spec.get("arrows")
    joined, first = set(), Counter(clues[k][0] for k in lists[1].values())
    for name, (side, *names) in spec["names"].items():
        keys = [lists[n][plain(name)] for n in sorted(lists) if plain(name) in lists[n]]
        cells = [at[c] for c in names]
        if set(cells) & set(shaded) or len(set(cells)) != len(cells):
            raise Held(f"{name} has a card twice, or one that no clue is for")
        twice = {"printedTwice": True} if first[clues[keys[0]][0]] > 1 else {}   # each reader has it by both letters
        entries.append(light(0, "across", cells, {**worded(clues[keys[0]]), **twice}, label=labels.get(keys[0]) or name,
                             **({"alsoClued": [worded(clues[k]) for k in keys[1:]]} if keys[1:] else {})))
        joined |= {tuple(sorted(pair)) for pair in itertools.pairwise(names)}
        if side:
            drawn += letter_by(name, side, held[names[0]], arrows(name), art)
    for letter, way, card in spec.get("letters") or ():
        drawn += letter_by(letter, way, held[card], arrows(letter), art)
    if spec.get("lines"):   # from the edge of a card to the edge of the next in its light
        for a, b in sorted(joined):
            (ax, ay), (bx, by) = (tuple((held[c][k] + held[c][k + 2]) / 2 for k in (0, 1)) for c in (a, b))
            out = lambda card, dx, dy: min((held[card][2] - held[card][0]) / 2 / abs(dx) if dx else 9, (held[card][3] - held[card][1]) / 2 / abs(dy) if dy else 9)
            f, g = out(a, bx - ax, by - ay), 1 - out(b, bx - ax, by - ay)
            if f < g - 0.01:
                drawn.append({"points": art((ax + (bx - ax) * f, ay + (by - ay) * f), (ax + (bx - ax) * g, ay + (by - ay) * g))})
    drawn += [{"points": art(*line), "width": "bar"} for line in spec.get("thick") or ()]
    drawn += [{"points": art(*line), "dashed": True} for line in spec.get("dashed") or ()]
    drawn += [{"words": text, "at": art((x, y))[0], "size": high} for text, x, y, high in spec.get("words") or ()]
    stock = [name for name in at if name.partition(".")[0] == str(spec.get("stock"))]
    alone = {"oneSquareLights": True} if any(e["length"] == 1 for e in entries) else {}
    lit = {cell for e in entries for cell in groups.cells(e)}
    if bare := sorted(name for name, cell in at.items() if cell not in lit and cell not in shaded and name not in stock):
        raise Held(f"no light has the cards {bare[:5]}, which the row does not shade")
    left = [{"cells": [{"x": at[c][0], "y": at[c][1]}], "note": "A card face down"} for c in at if at[c] in shaded]
    if stock:
        left.append({"cells": [{"x": at[c][0], "y": at[c][1]} for c in stock], "note": "The stock"})
    return {"numeric": True, "squaresHold": "card", **alone, "entries": in_reading_order(entries, 0), "drawn": drawn,
            **({"marked": [{"x": x, "y": y, "shaded": True} for x, y in shaded]} if shaded else {}), **({"unclued": left} if left else {}),
            **({"offGrid": [{"noAnswer": True, "clue": worded(clues[k])} for k in sums], "looseClues": True} if sums else {})}


def letter_by(letter, side, card, arrows, art):
    """A light's letter outside a card, and the arrow from it where the page draws them."""
    dx, dy = SIDES[side]
    reach = lambda far: ((card[0] + card[2]) / 2 + dx * ((card[2] - card[0]) / 2 + far), (card[1] + card[3]) / 2 + dy * ((card[3] - card[1]) / 2 + far))
    lean = 0.72 if dx and dy else 1
    return [{"words": letter, "at": art(reach((0.62 if arrows else 0.32) * lean))[0], "size": 0.34},
            *([{"points": art(reach(0.42 * lean), reach(0.05)), "arrow": True}] if arrows else [])]


# --- numbered cards over a row of boxes ----------------------------------------------------------------------------------

def square(x, y, wide=1.0, high=1.0):
    return [(x, y), (x + wide, y), (x + wide, y + high), (x, y + high)]


def cardiagram_board(spec):
    """`size` [how many cards across, how many down], numbered row by row; `strip`, the card printed over each box of the row below."""
    (across, down), strip = spec["size"], spec["strip"]
    wide = across * 1.15 / len(strip)
    cells = {(x, y): square(x, y) for y in range(down) for x in range(across)}
    left = (across - wide * len(strip)) / 2
    cells.update({(k, down): square(left + k * wide, down + 1.1, wide, wide * 1.3) for k in range(len(strip))})
    return polygons(cells), [max(across, len(strip)), down + 1], {"over": [(left + (k + .5) * wide, down + .85) for k in range(len(strip))]}


def cardiagram(clues, preamble, spec, board, size, made):
    """A pack laid out in rows (Listener 2146): each card is a light of one letter, with a number and a clue, and the boxes under the cards
    printed below take the letters of a phrase, which no clue is for."""
    says(preamble, {"that each card is a light": r"\bEach\s+card\s+is\s+a\s+numbered\s+light\b", "what the boxes hold": r"\bcardiagram\s+spells\s+out\s+a\s+phrase\b"})
    (across, down), strip = spec["size"], spec["strip"]
    if not re.search(rf"\b{len(strip)}-square\s+cardiagram\b", preamble):
        raise Held(f"the preamble does not say that the cardiagram has {len(strip)} squares")
    if odd := [card for card in strip if not re.fullmatch(r"(?:A|[2-9]|10|[JQK])[SHDC]", card)] or [card for card, n in Counter(strip).items() if n > 1]:
        raise Held(f"{odd[0]} over a box is no card, or is there twice")
    same_names(clues, [str(n) for n in range(1, across * down + 1)])
    mx, my = middle_of(board, *size)
    return {"oneSquareLights": True,
            "squareLabels": [[str(y * across + x + 1) if x < across and y < down else "" for x in range(size[0])] for y in range(size[1])],
            "entries": [light(y * across + x + 1, "across", [(x, y)], worded(clues[str(y * across + x + 1)])) for y in range(down) for x in range(across)],
            "unclued": [{"cells": [{"x": k, "y": down} for k in range(len(strip))], "note": "The cardiagram"}],
            "drawn": [{"words": card, "at": [round(x - mx, 3), round(y - my, 3)], "size": 0.24} for card, (x, y) in zip(strip, made["over"])]}


# --- square grids in rows of three ---------------------------------------------------------------------------------------

def grids_board(spec):
    """`side`, the squares of a grid each way; `rows`, the numbers beside each row of grids, top down, each row of grids three wide."""
    side, rows = spec["side"], spec["rows"]
    if any(len(names) > side for names in rows):
        raise Held("more numbers stand beside a row of grids than it has rows")
    cells = {(x, r * side + y): square(x, r * (side + 1.5) + y) for r in range(len(rows)) for y in range(side) for x in range(3 * side)}
    bars = [[k * side - 1, y, k * side, y] for k in (1, 2) for y in range(len(rows) * side)]
    return {**polygons(cells), "bars": bars}, [3 * side, len(rows) * side], {}


def grids(clues, preamble, spec, board, size, made):
    """Rows clued together and columns clued together (Listener 3605): the three clues under "Row 1" are for that row of the three grids
    side by side, and those under "Grid 1" for columns of it, two of whose columns no clue is for. The page leaves the solver to find
    which. The rows with no number, across the three grids, are a quotation."""
    side, rows = spec["side"], spec["rows"]
    at = {name: r * side + y for r, names in enumerate(rows) for y, name in enumerate(names)}
    says(preamble, {"which grid a row's answers are for": rf"\bIn\s+rows\s+1\s*[-\u2013]\s*{len(at)},\s+solvers\s+must\s+determine\s+in\s+which\s+grid\s+to\s+enter\b",
                    "what the other rows are": r"\bThe\s+other\s+(?:\w+)\s+rows\s+contain\b"})
    if list(at) != [str(k) for k in range(1, len(at) + 1)]:
        raise Held("the numbers beside the rows do not run from 1")
    said = unclued_counts.grids_said(preamble)
    if not said or said[:2] != (3 * len(rows), side):
        raise Held(f"the preamble does not say what the {side} columns of each of {3 * len(rows)} grids are")
    _, _, spare, clued = said
    bare = [y for y in range(size[1]) if y not in at.values()]
    if unclued_counts.number(re.search(r"\bThe\s+other\s+(\w+)\s+rows\b", preamble, re.IGNORECASE)[1]) != len(bare):
        raise Held(f"the preamble counts other rows than the {len(bare)} with no number")
    runs = {f"Row {name}": [("across", [(g * side + x, y) for x in range(side)]) for g in range(3)] for name, y in at.items()}
    runs.update({f"Grid {r * 3 + g + 1}": [("down", [(g * side + x, r * side + y) for y in range(side)]) for x in range(side)]
                 for r in range(len(rows)) for g in range(3)})
    want = Counter({title: 3 if title.startswith("Row") else clued for title in runs})
    titles = [made["labels"].get(name) for name in clues]
    if Counter(titles) != want:
        raise Held(f"the clues under each title are not those of the board: {dict((Counter(titles) - want) + (want - Counter(titles)))}")
    entries, ids = loose({(title, k): (*run, {}) for title, them in runs.items() for k, run in enumerate(them)}, 0)
    lines = [{**({"heading": title} if k == 0 or titles[k - 1] != title else {}), "clue": worded(clue), "among": [ids[title, k] for k in range(len(runs[title]))],
              **({"spare": spare} if title.startswith("Grid") else {})} for k, (title, clue) in enumerate(zip(titles, clues.values()))]
    mx, my = middle_of(board, *size)
    top = lambda y: y + 1.5 * (y // side)
    drawn = [{"words": name, "at": [round(-.45 - mx, 3), round(top(y) + .5 - my, 3)], "size": 0.5} for name, y in at.items()]
    drawn += [{"words": f"Grid {r * 3 + g + 1}", "at": [round((g + .5) * side - mx, 3), round(top(r * side) - .5 - my, 3)], "size": 0.6}
              for r in range(len(rows)) for g in range(3)]
    return {"entries": entries, "offGrid": lines, "looseClues": True, "drawn": drawn,
            "unclued": [{"cells": [{"x": x, "y": y} for x in range(size[0])], "note": "Part of the quotation"} for y in bare]}


# --- lettered cells that each hold a number ---------------------------------------------------------------------------

def bands(spec):
    """(the curves, {name: a point well inside its cell}, the drawn shapes) of `rings` rings, each cut in as many equal parts round a black
    hub, one part's middle at the top: `cells` is {name: [ring in from 0, part clockwise from 1]}, and each of `paths` runs on through its `through`."""
    rings, count, wide = spec["rings"], spec["parts"], 0.9
    far = {name: (rings - ring) * wide for name, (ring, _) in spec["cells"].items()}   # a cell's middle
    place = lambda out, turn: [round(out * math.sin(math.radians(turn)), 3), round(-out * math.cos(math.radians(turn)), 3)]
    half = 180 / count
    lines = [{"circle": [0, 0, round((k + .5) * wide, 3)]} for k in range(rings + 1)]
    lines.append({"points": [place(.5 * wide, half), place((rings + .5) * wide, half)], "repeat": [{"times": count, "turn": 360 / count, "about": [0, 0]}]})
    drawn = [{"circle": [0, 0, .5 * wide], "fill": "black"}]
    for path in spec.get("paths") or ():
        stops = [(0, None) if name == "hub" else (far[name], (spec["cells"][name][1] - 1) * 360 / count) for name in path["through"]]
        known = [turn for _, turn in stops if turn is not None]
        turns = [known[0]]
        for turn in known[1:]:
            turns.append(turns[-1] + (turn - turns[-1] + 180) % 360 - 180)
        if stops[0][1] is None:
            turns.insert(0, 2 * turns[0] - turns[1])
        if stops[-1][1] is None:
            turns.append(2 * turns[-1] - turns[-2])
        out = [d for d, _ in stops]
        fine = []
        for k in range(len(out) - 1):   # a smooth way through the middles, in turn and distance
            a, b, c, d = out[max(k - 1, 0)], out[k], out[k + 1], out[min(k + 2, len(out) - 1)]
            for t in (i / 60 for i in range(60)):
                off = b + (c - a) * t / 2 + (2 * a - 5 * b + 4 * c - d) * t * t / 2 + (3 * b - a - 3 * c + d) * t ** 3 / 2
                fine.append(place(off, turns[k] + (turns[k + 1] - turns[k]) * t))
        fine = [q for q in fine if math.hypot(*q) > .5 * wide]
        drawn.append({"path": dashes(fine, path["style"]), "width": 0.05})
    return lines, {name: place(far[name], (part - 1) * 360 / count) for name, (_, part) in spec["cells"].items()}, drawn


#: The strokes of each kind of line, [length, gap after it] in squares; a cross has two strokes across each other.
STROKES = {"dashed": [(.28, .14)], "dotted": [(.05, .13)], "dash-dot": [(.3, .1), (.05, .1)], "crosses": [(0, .2)]}


def dashes(line, style):
    """An SVG path of the strokes of a broken line."""
    at, walked = [0.0], 0.0
    for a, b in itertools.pairwise(line):
        walked += math.dist(a, b)
        at.append(walked)

    def point(s):
        k = next((k for k in range(1, len(at)) if at[k] >= s), len(at) - 1)
        t = (s - at[k - 1]) / ((at[k] - at[k - 1]) or 1)
        return [line[k - 1][i] + (line[k][i] - line[k - 1][i]) * t for i in (0, 1)]
    out, s, strokes = [], 0.0, itertools.cycle(STROKES[style])
    while s < walked:
        long, gap = next(strokes)
        if style == "crosses":
            x, y = point(s)
            out += [[(x - .05, y - .05), (x + .05, y + .05)], [(x - .05, y + .05), (x + .05, y - .05)]]
        else:
            out.append([point(s), point(min(s + long, walked))])
        s += long + gap
    return " ".join(f"M{a[0]:.2f} {a[1]:.2f}L{b[0]:.2f} {b[1]:.2f}" for a, b in out)


def lettered_typing(t):
    """A reader's typing with each clue under its letter as the page prints it, an underlined letter its own name, and without the stop or
    semicolon that ends it in the page's list."""
    labels = t.get("labels") or {}
    return {**t, "labels": {}, "clues": {labels.get(k) or k: {**c, "clue": (c.get("clue") or "").strip().rstrip(";.")} for k, c in t["clues"].items()}}


def lettered_board(spec):
    """Cells that each have a letter and hold a number: `circles`, {name: [x, y, radius]}, with the `joins` between them, each the names along
    one straight stroke, and those drawn `thick`; or the parts of rings (`bands`)."""
    if "circles" in spec:
        at = spec["circles"]
        lines, inside = [{"circle": at[name]} for name in at], {name: at[name][:2] for name in at}
        parts = {}
        for run in spec["joins"]:
            for pair in itertools.pairwise(run):
                (ax, ay, ar), (bx, by, br) = (at[name] for name in pair)
                far = math.dist((ax, ay), (bx, by))
                ends = [(ax + (bx - ax) * ar / far, ay + (by - ay) * ar / far), (bx - (bx - ax) * br / far, by - (by - ay) * br / far)]
                thick = any(set(pair) <= set(other) for other in spec.get("thick") or ())
                parts.setdefault(thick, []).append("M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in ends))
        drawn = [{"path": " ".join(path), "width": "bar" if thick else "thin"} for thick, path in sorted(parts.items())]
    else:
        lines, inside, drawn = bands(spec)
    cols = next(n for n in range(math.isqrt(len(inside) - 1) + 1, len(inside) + 1) if len(inside) % n == 0)
    cells = [{"at": [n % cols, n // cols], "in": q} for n, q in enumerate(inside.values())]
    return {"curves": lines, "cells": cells}, [cols, len(inside) // cols], {"names": list(inside), "drawn": drawn}


def lettered(clues, preamble, spec, board, size, made):
    """A number in each lettered cell, its clues relations of the letters, none of them for a light (Listeners 1905, 2084, 2444)."""
    top = re.search(r"\binteger\s+not\s+greater\s+than\s+(\d+)|\bnumber,\s+not\s+greater\s+than\s+(\d+)|\binteger\s+less\s+than\s+(\d+)", preamble)
    if not top or not re.search(r"\bdifferent\s+(?:positive\s+)?(?:integer|number)\b", preamble):
        raise Held("the preamble does not say that each letter is a different number, and up to what")
    holds = f"1 to {int(top[1] or top[2] or 0) or int(top[3]) - 1}"
    if holds not in square_values.VALUES:
        raise Held(f"no square holds a number from {holds} (tools/square_values.py)")
    names, (cols, rows) = made["names"], size
    known = {*names, *(spec.get("apart") or ())}   # a letter that has no cell, its number a total
    for name, (text, count) in clues.items():
        said = set(re.findall("[A-Za-z]\u0332?", text)) | ({name} if "=" not in text else set())
        if count or not said or said - known:
            raise Held(f"clue {name} is no relation of the cells' letters")
    return {"numeric": True, "squaresHold": holds, "oneSquareLights": True, "looseClues": True, "drawn": made["drawn"],
            "squareLabels": [names[y * cols:(y + 1) * cols] for y in range(rows)],
            "entries": [light(n + 1, "across", [(n % cols, n // cols)], {"lines": []}, label=name) for n, name in enumerate(names)],
            "offGrid": [{"label": name, "noAnswer": True, "clue": worded(clue)} for name, clue in clues.items()]}


def masonry_board(spec):
    """`rows`, from the top: the bricks of each from the left, in halves of one, a gap with a minus sign; `level`, the printed bars, [row, half brick]
    each, a bar below the row."""
    cells, halves = {}, {}
    if len({sum(map(abs, row)) for row in spec["rows"]}) != 1 or any(piece not in (1, 2) and piece > 0 for row in spec["rows"] for piece in row):
        raise Held("the rows of the wall are as wide as each other, of bricks and half bricks")
    for y, row in enumerate(spec["rows"]):
        left = 0
        for piece in row:
            if piece > 0:
                at = ((left + 1) // 2, y)
                cells[at] = [(left / 2, y), ((left + piece) / 2, y), ((left + piece) / 2, y + 1), (left / 2, y + 1)]
                halves.update({(left + k, y): at for k in range(piece)})
            left += abs(piece)
    bars = []
    for row, half in spec["level"]:
        if (half - 1, row - 1) not in halves or (half - 1, row) not in halves:
            raise Held(f"the bar below row {row} at half brick {half} is between no two bricks")
        bars.append([*halves[half - 1, row - 1], *halves[half - 1, row]])
    return {**polygons(cells), "bars": bars}, [max(x for x, _ in cells) + 1, len(spec["rows"])], {"cells": list(cells), "wide": sum(map(abs, spec["rows"][0])) // 2}


def masonry(clues, preamble, spec, board, size, made):
    """The clues of each row and column of a brick wall in the order they go in (Listener 3733): open_grid's way `masonry` says and checks the rule."""
    import open_grid
    rows = ["".join("." if (x, y) in set(made["cells"]) else "#" for x in range(size[0])) for y in range(size[1])]
    lines, under = [], None
    for name, clue in clues.items():
        named = re.fullmatch(r"([a-z])-(across|down)(?:-(\d+))?", name)
        if not named or int(named[3] or 1) != 1 + sum(k == (named[1], named[2]) for k, _ in lines):
            raise Held(f"{name} is no clue of a row or a column, the first, second or third there in turn")
        lines.append(((named[1], named[2]), {**({"heading": named[2].capitalize()} if named[2] != under else {}), "label": named[1].upper(), "clue": worded(clue)}))
        under = named[2]
    u, v = made["wide"] / 2, size[1] / 2
    names = [(chr(65 + k), k + .5 - u, -v - .6) for k in range(made["wide"])] + [(chr(65 + y), -u - .6, y + .5 - v) for y in range(size[1])]
    return {"openGrid": {"way": "masonry"}, "looseClues": True, "entries": open_grid.row_entries(rows), "offGrid": [line for _, line in lines],
            "drawn": [{"words": name, "at": [x, round(y, 3)], "size": 0.55} for name, x, y in names]}


#: The way a straight line of hexagons goes, in columns and halves of a hexagon.
HEXAGON_WAYS = {"N": (0, -2), "NE": (1, -1), "SE": (1, 1), "S": (0, 2), "SW": (-1, 1), "NW": (-1, -1)}


def hexagon(column, half):
    """The corners, clockwise, of a hexagon one high in an upright `column`, its middle `half` halves of one down."""
    x, y, s = column * math.sqrt(3) / 2, half / 2, 1 / math.sqrt(3)
    return [(x - s / 2, y - .5), (x + s / 2, y - .5), (x + s, y), (x + s / 2, y + .5), (x - s / 2, y + .5), (x - s, y)]


def hexagons_board(spec):
    """`columns`, how many hexagons stand in each; `tops`, the halves of one each begins below the highest; `grey`, [column, place from the top]."""
    columns, tops = spec["columns"], spec["tops"]
    if len(columns) != len(tops) or any((a - b) % 2 == 0 for a, b in zip(tops, tops[1:])):
        raise Held("each column of hexagons begins an odd number of halves above or below the last")
    first = min(top - c for c, top in enumerate(tops))   # a row of squares is a line of hexagons down to the right, each touching the next
    at = {(c, k): (c, (top + 2 * k - c - first) // 2) for c, (many, top) in enumerate(zip(columns, tops)) for k in range(many)}
    cells = {at[c, k]: hexagon(c, tops[c] + 2 * k) for c, k in sorted(at, key=lambda held: at[held][::-1])}
    if missing := [[c, k] for c, k in spec["grey"] if (c - 1, k - 1) not in at]:
        raise Held(f"the grey hexagon {missing[0]} is none of the board's")
    grey = [at[c - 1, k - 1] for c, k in spec["grey"]]
    if len(set(grey)) != len(grey):
        raise Held("a grey hexagon is listed twice")
    return polygons(cells), [len(columns), 1 + max(y for _, y in cells)], {"cells": list(cells), "grey": sorted(grey, key=lambda at: at[::-1])}


def chain_sketch(example, after):
    """The `sketch` of a worked example: the letter in its grey cell, printed shaded as the board's are, and the digits of each arm outwards from it."""
    letter, *arms = example
    held = {(0, 0): letter}
    for way, digits in arms:
        for n, digit in enumerate(digits, 1):
            held[HEXAGON_WAYS[way][0] * n, HEXAGON_WAYS[way][1] * n] = digit
    points = [q for at in held for q in hexagon(*at)]
    left, top = (min(q[k] for q in points) for k in (0, 1))
    put = lambda x, y: [round(x - left, 3), round(y - top, 3)]
    return {"kind": "sketch", "after": after, "size": [round(max(q[0] for q in points) - left, 3), round(max(q[1] for q in points) - top, 3)],
            "lines": [{"points": [put(*q) for q in (*hexagon(*at), hexagon(*at)[0])], **({"shaded": True} if at == (0, 0) else {})} for at in held],
            "words": [{"at": put(at[0] * math.sqrt(3) / 2, at[1] / 2), "text": text} for at, text in held.items()]}


def hexagons(clues, preamble, spec, board, size, made):
    """Numbers outwards from the grey cells of a board of hexagons (Listener 3529): open_grid's way `arms` says and checks the rule."""
    import open_grid
    shown = {}
    for example in spec["examples"]:
        said = [m for m in re.finditer(rf"\b{re.escape(example[0])}\s+\d+\s*\([\d, ]+\)(?!\S)", preamble)]
        ends = said and re.search(r"[^.]*\bcould\s+be\s+entered\s+as\s+shown\.", preamble[said[0].end():])
        if len(said) != 1 or not ends or not all(re.search(rf"\b{digits}\b", preamble[said[0].end():][:ends.end()]) for _, digits in example[1:]):
            raise Held(f"the preamble does not work out the example {example[0]}")
        after = re.search(r"(?:\S+\s+){0,14}\S+$", ends[0].strip())[0]
        shown[example[0]] = chain_sketch(example, after)
    rows = ["".join("." if (x, y) in set(made["cells"]) else "#" for x in range(size[0])) for y in range(size[1])]
    return {"numeric": True, "openGrid": {"way": "arms"}, "looseClues": True, "entries": open_grid.row_entries(rows),
            "marked": [{"x": x, "y": y, "shaded": True} for x, y in made["grey"]], "figures": list(shown.values()),
            "offGrid": [{"label": name.upper(), "clue": worded(clue)} for name, clue in clues.items()]}


# --- a flower of petals in rings ---------------------------------------------------------------------------------------

#: How long the petals may be, by where they stand: four reach the disc round the centre, the others between even places the ring round that, the rest five rings.
PETALS = [8, 5, 7, 5, 7, 5] * 4
#: The rings that are lights, from the rim in, with how many squares each has: a ring of petals alone, or of the squares between them as well.
CIRCULAR = {1: 48, 4: 24, 6: 12}


def flower_board(spec):
    """`petals`, how many squares each of 24 has, clockwise from the top; `circles`, {letter: [ring from the rim in from 0, the petal the letter is
    printed in]}. Petal n is column n, from the centre out, and the last row is the squares of the second ring between petals: so a petal
    is one column and no circular light one row. Petals narrow to the centre between black wedges."""
    if spec.get("petals") != PETALS or sorted(ring for ring, _ in spec["circles"].values()) != sorted(CIRCULAR):
        raise Held("a `flower` is laid for petals of 8, 5, 7, 5, 7 and 5 squares four times round, and circular lights in its rings 1, 4 and 6")
    spot = lambda out, turn: [round(out * math.sin(math.radians(turn)), 3), round(-out * math.cos(math.radians(turn)), 3)]
    arc = lambda out, a, b: [spot(out, a + (b - a) * k / 6) for k in range(7)]
    round_by = lambda times: [{"times": times, "turn": 360 / times, "about": [0, 0]}]
    edge = math.sqrt(1.5 ** 2 - .25)   # where an arm's side meets the disc's circle
    lines = [{"circle": [0, 0, k + 1.5]} for k in range(8)]
    for ends, times in (((spot(8.5, 3.75), spot(6.5, 3.75)), 48), ((spot(6.5, 3.75), spot(4.5, 7.5)), 24), ((spot(6.5, 11.25), spot(4.5, 7.5)), 24),
                        ((spot(4.5, 7.5), spot(3.5, 7.5)), 24), ((spot(3.5, 7.5), spot(2.5, 15)), 12), ((spot(3.5, 22.5), spot(2.5, 15)), 12),
                        ((spot(2.5, 15), spot(1.5, 15)), 12), (([-.5, -round(edge, 3)], [-.5, -.5]), 4), (([.5, -round(edge, 3)], [.5, -.5]), 4),
                        (([-.5, -.5], [.5, -.5]), 4)):
        lines.append({"points": [list(at) for at in ends], "repeat": round_by(times)})
    corner = math.degrees(math.asin(1 / 3))   # the bearing of an arm's side on the disc's circle
    black = [[[-.5, -.5], [.5, -.5], [.5, .5], [-.5, .5]]]
    black += [[*arc(8.5, t + 3.75, t + 11.25), *arc(7.5, t + 11.25, t + 3.75)] for t in range(0, 360, 15)]
    black += [[*arc(6.5, t + 3.75, t + 11.25), spot(4.5, t + 7.5)] for t in range(0, 360, 15)]
    black += [[*arc(3.5, t + 7.5, t + 22.5), spot(2.5, t + 15)] for t in range(0, 360, 30)]
    black += [[*arc(1.5, t + corner, t + 90 - corner), spot(math.sqrt(.5), t + 45)] for t in range(0, 360, 90)]
    at = {(n, ring): (n, PETALS[n] - 1 - ring) for n in range(24) for ring in range(PETALS[n])}
    cells = [{"at": list(square), "in": spot(8 - ring, 15 * n)} for (n, ring), square in at.items()]
    cells += [{"at": [n, 8], "in": spot(7, 15 * n + 7.5)} for n in range(24)]
    rings = {name: [at[n, ring] for n in range(24) if (n, ring) in at] + ([(n, 8) for n in range(24)] if ring == 1 else []) for name, (ring, _) in spec["circles"].items()}
    return {"curves": lines, "cells": cells}, [24, 9], {
        "petals": [[(n, y) for y in range(PETALS[n])] for n in range(24)], "rings": rings, "letters": {name: at[n - 1, ring] for name, (ring, n) in spec["circles"].items()},
        "drawn": [{"path": "M" + "L".join(f"{x} {y}" for x, y in shape) + "Z", "fill": "black"} for shape in black]}


def flower_typing(t):
    """A reader's typing with the letter of each circular light a capital, as printed, a verse's two lines as one, and no stop at the end of a numbered clue, which one reader set and one did not."""
    plain = lambda k, text: re.sub(r"(?<=\w)\.$" if k.isdigit() else r"$^", "", re.sub(r"\s*(?:/|\n)\s*", " ", text.strip()))
    return {**t, "labels": {}, "clues": {k.upper(): {**c, "clue": plain(k, c.get("clue") or "")} for k, c in t["clues"].items()}}


def flower(clues, preamble, spec, board, size, made):
    """A light out along each petal, its number at its end, and one round each lettered ring from a square the page does not tell (Listener 1042)."""
    says(preamble, {"that petals are read from the centre": r"\bpetal\s+lights\s+radiate\s+from\s+the\s+centre\b", "that a petal's number is at its end": r"\bnumber\s+is\s+therefore\s+at\s+the\s+end\b",
                    "that a ring's letter is not its start": r"\bletter\s+does\s+not\s+indicate\s+the\s+start\b"})
    same_names(clues, [*made["rings"], *map(str, range(1, 25))])
    rule, labels = round_rule(preamble), [[""] * size[0] for _ in range(size[1])]
    entries = []
    for n, cells in enumerate(made["petals"], 1):
        if str(clues[str(n)][1]) != str(len(cells)):
            raise Held(f"clue {n} has {clues[str(n)][1]} letters and its petal {len(cells)} squares")
        entries.append(light(n, "down", cells, worded(clues[str(n)]), label=str(n)))
        labels[cells[-1][1]][cells[-1][0]] = str(n)
    for n, (name, cells) in enumerate(made["rings"].items(), 25):
        text, count = clues[name]
        if m := re.fullmatch(r"(\d+),\s*(\d+ words)", count or "", re.I):  # "(48, 17 words)": the words in the text, the letters the count
            text, count = f"{text} ({m[2]})", m[1]
        elif m := re.search(r"\s*\((\d+), (\d+ words)\)$", text, re.I):
            text, count = f"{text[:m.start()]} ({m[2]})", m[1]
        if count != str(len(cells)):
            raise Held(f"clue {name} has {count} letters and its ring {len(cells)} squares")
        entries.append(round_light(n, cells, worded((text, count)), rule, board, label=name))
        labels[made["letters"][name][1]][made["letters"][name][0]] = name
    rule["told"] = [f"{n}-down" for n in range(1, 25)]
    return {"startHidden": rule, "entries": entries, "squareLabels": labels, "drawn": made["drawn"]}


# --- cards in rings or in a spiral ----------------------------------------------------------------------------------------

#: From the middle to the first ring of cards, where they lie in rings; how many straight pieces a card's outer edge is drawn in, in a spiral.
CORE, BENDS = 1.7, 6


def carousel_board(spec):
    """`sectors` of cards clockwise from the line at `from` degrees past the top, `rings` of them from the rim in, or with `spiral` the
    turns of one winding path: a card is [sector, ring], from 1. `rim`: a letter outside each sector, in order; `starts` {"a": [1, 1],
    ...}: the letter in the first card of each light round, `long` cards clockwise; `arrows`: the sectors an arrow stands before."""
    count, rings, first, wound = spec["sectors"], spec["rings"], spec["from"], spec.get("spiral")
    bearing = lambda k: first + k * 360 / count
    on = lambda far, k: [round(far * math.sin(math.radians(bearing(k))), 3), round(-far * math.cos(math.radians(bearing(k))), 3)]
    if wound:    # the path comes in by one card's depth a turn, and its last cards reach the middle where it has closed on itself
        rim = lambda k: rings + 1.2 - k / count
        ends = [0 if k == 0 or bearing(k) - first >= 270 - 1e-6 else rim(k + rings * count) for k in range(count)]
        coil = [on(rim(k / BENDS), k / BENDS) for k in range(BENDS * (count * rings + next(k for k in range(1, count) if not ends[k])) + 1)]
        curves = [{"points": coil}]
        core = {"path": "M0,0 L" + " ".join(f"{x:g},{y:g}" for x, y in coil[BENDS * count * rings:]) + " Z", "fill": "black"}
    else:
        rim = lambda k: CORE + rings
        ends = [CORE] * count
        curves = [{"circle": [0, 0, round(CORE + k, 3)]} for k in range(rings + 1)]
        core = {"circle": [0, 0, CORE], "fill": "black"}
    curves += [{"points": [on(ends[k], k), on(rim(k), k)]} for k in range(count)]
    lights = {}
    for name, (sector, ring) in spec["starts"].items():
        run = [(sector - 1 + n, ring - 1) for n in range(spec["long"])]
        lights[name] = [(x % count, y + x // count if wound else y) for x, y in run]
    cells = [(k, ring) for ring in range(rings) for k in range(count)]
    if sorted(c for run in lights.values() for c in run) != sorted(cells):
        raise Held("the lights round do not have every card once")
    if len(spec["rim"]) != count or len({*spec["rim"], *lights}) != count + len(lights):
        raise Held("the letters are not one to a sector and one to a light round, each its own")
    drawn = [core, *({"words": name, "at": on(rim(k + .5) + .4, k + .5), "size": 0.42} for k, name in enumerate(spec["rim"]))]
    for sector in spec.get("arrows") or ():
        (x, y), (a, b) = on(rim(0) + .4, sector - 1), on(1, sector - 1 + count / 4)
        drawn.append({"points": [[x, y], [round(x + .7 * a, 3), round(y + .7 * b, 3)]], "arrow": True})
    if spec.get("top"):
        drawn.append({"words": "Top \u2192", "at": [-.5, round(-rim(0) + .5, 3)], "size": 0.25})
    board = {"curves": curves, "cells": [{"at": [k, ring], "in": on(rim(k + .5 + (ring * count if wound else 0)) - (.5 if wound else ring + .5), k + .5)} for k, ring in cells]}
    return board, [count, rings], {"around": lights, "drawn": drawn}


def carousel(clues, preamble, spec, board, size, made):
    """A pack dealt round: each letter at the rim has the cards from there to the middle, and each letter in a card those of its light
    round. The clues are to words, whose letters stand for the ranks (`square_values.ranks_as_letters`)."""
    says(preamble, {"that a card's rank and suit go in its cell": r"\binsert\s+the\s+rank\s+and\s+suit\s+of\s+each\s+card\b",
                    "that a letter stands for each rank": square_values.RANKS_AS_LETTERS})
    lights = {name: ("down", [(k, y) for y in range(size[1])]) for k, name in enumerate(spec["rim"])}
    lights.update({name: ("across", run) for name, run in made["around"].items()})
    fold = len({name.casefold() for name in lights}) == len(lights)   # a typing may have the letters small
    plain = {name.casefold() if fold else name: name for name in lights}
    keys = {plain.get(k.casefold() if fold else k, k): k for k in clues}
    same_names(keys, list(lights))
    labels = [[""] * size[0] for _ in range(size[1])]
    for name, run in made["around"].items():
        labels[run[0][1]][run[0][0]] = name
    marked = {name: "* " if "*" in (made["labels"].get(keys[name]) or "") else "" for name in lights}   # the preamble's "asterisked clues"
    entries = [light(0, way, run, worded(clues[keys[name]]), label=name) for name, (way, run) in lights.items()]
    for e, name in zip(entries, lights):
        e["clue"]["text"] = marked[name] + e["clue"]["text"]
    return {"numeric": True, "squaresHold": "card", "squareLabels": labels, "drawn": made["drawn"], "entries": in_reading_order(entries, 0)}


# --- magic squares of cards, each line of them lettered -------------------------------------------------------------------

#: The raised figures of a diagonal's name in a clue ("D\u00b9") and the lowered ones beside the board.
RAISED, LOWERED = (str.maketrans("0123456789", said) for said in ("\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089"))


def magic_board(spec):
    """`squares`, each {"below": the letter under it, "at": [x, y] its top left corner, "across": the letters beside its rows, null for
    one the page leaves out, "down": those over its columns, "arrows": the diagonals' names, from the top left and the bottom left}.
    The biggest comes first, and the others stand under it in the grid, side by side."""
    first, *rest = spec["squares"]
    wide, lines, cells, x0 = len(first["down"]), {}, {}, 0
    if sum(len(q["down"]) for q in rest) > wide or len({len(q["down"]) for q in rest}) > 1:
        raise Held("the smaller squares do not stand side by side under the first")
    for q in spec["squares"]:
        side, (left, top) = len(q["down"]), q["at"]
        if len(q["across"]) != side or len(q["arrows"]) != 2:
            raise Held(f"{q['below']} is no square with two diagonals")
        over = 0 if q is first else wide
        at = {(x, y): (x0 + x, over + y) for y in range(side) for x in range(side)}
        cells.update({at[x, y]: square(left + x, top + y) for x, y in at})
        for way, names in (("across", q["across"]), ("down", q["down"])):
            lines.update({name or f"row {k + 1} of {q['below']}": (way, [at[(n, k) if way == "across" else (k, n)] for n in range(side)]) for k, name in enumerate(names)})
        lines[q["arrows"][0].translate(RAISED)] = ("diagonal", [at[n, n] for n in range(side)])
        lines[q["arrows"][1].translate(RAISED)] = ("diagonal", [at[n, side - 1 - n] for n in range(side)])
        x0 += 0 if q is first else side
    if len(lines) != sum(2 * len(q["down"]) + 2 for q in spec["squares"]):
        raise Held("two lines of the squares have one name")
    return polygons(cells), [wide, wide + len(rest[0]["down"]) if rest else wide], {"lines": lines}


def magic(clues, preamble, spec, board, size, made):
    """A pack dealt into magic squares (Listener 3187). A clue's word is as long as a line of the big square, so it is for one of those or
    for two lines of the small ones together, "A + D\u00b9", and a line may serve in two. The words' letters stand for the ranks
    (`square_values.ranks_as_letters`). The one line of the big square that no clue is for is the one the preamble names, and a row whose
    letter the page leaves out has the letter that the clues do."""
    wide = size[0]
    says(preamble, {"that a card's rank and suit go in its cell": r"\bshow\s+the\s+ranks\s+and\s+suits\s+of\s+the\s+52\s+cards\b",
                    "that a letter stands for each rank": square_values.RANKS_AS_LETTERS,
                    "that lines of the smaller squares are coupled": r"\bcouplings\s+of\s+the\s+rows,\s+columns,?\s+and\s+diagonals\s+of\s+the\s+smaller\s+squares\b",
                    "which way a diagonal runs": r"\bDiagonals\s+read\s+in\s+the\s+direction\s+of\s+the\s+arrows\b"})
    named = {k: re.sub(r"-(?:across|down)$", "", k).split(" + ") for k in clues}
    lines, bare = dict(made["lines"]), [name for name in made["lines"] if name.startswith("row ")]
    if extra := sorted({n for of in named.values() for n in of} - set(lines)) + bare:
        letters = [name for name in spec["squares"][0]["across"] if name]
        if len(bare) != 1 or len(extra) != 2 or sorted([*letters, extra[0]]) != [chr(ord(min(letters)) + k) for k in range(wide)] \
                or sorted([*letters, extra[0]]).index(extra[0]) != spec["squares"][0]["across"].index(None):
            raise Held(f"the clues and the lines of the squares are not the same: {extra[:6]}")
        lines = {extra[0] if name == bare[0] else name: line for name, line in lines.items()}
    for k, of in named.items():
        way = (re.search(r"-(across|down)$", k) or [None, "diagonal"])[1]
        if sum(len(lines[n][1]) for n in of) != wide or lines[of[0]][0] != way or len(of) > 2:
            raise Held(f"{k} is for no line of {wide} cards, nor two that make it")
    used = Counter(n for of in named.values() for n in of)
    idle = [n for n, (_, cells) in lines.items() if len(cells) == wide and n not in used]
    said = re.findall(r"\bNo\s+clue\s+is\s+given\s+to\s+(?:Column|Row)\s+(\w)\b", preamble)
    if idle != said:
        raise Held(f"the preamble gives no clue to {said}, and the page to {idle}")
    order, entries = list(named.values()), []
    for n, name in enumerate([name for name in lines if name in used or name in idle], 1):
        way, cells = lines[name]
        entries.append(light(n, "across" if way == "diagonal" else way, cells, {"lines": [k for k, of in enumerate(order, 1) if name in of]}, label=name))
    ids = {e["label"]: f"{e['number']}-{e['direction']}" for e in entries}
    items, over = [], None
    for (k, of), clue in zip(named.items(), clues.values()):
        way, shared = lines[of[0]][0].title(), [ids[n] for n in of if used[n] > 1]
        items.append({**({"heading": way} if way != over else {}), "label": " + ".join(of), "clue": worded(clue), "lights": [[ids[n] for n in of]],
                      **({"shared": shared} if shared else {})})
        over = way
    u, v = middle_of(board, *size)
    drawn = []
    word = lambda text, x, y, high: drawn.append({"words": text, "at": [round(x - u, 3), round(y - v, 3)], "size": high})
    for q in spec["squares"]:
        (left, top), side = q["at"], len(q["down"])
        for k, (row, column) in enumerate(zip(q["across"], q["down"])):
            if row:
                word(row, left - .4, top + k + .5, 0.5)
            word(column, left + k + .5, top - .35, 0.5)
        for name, y, down in zip(q["arrows"], (top, top + side), (-1, 1)):
            word(name.translate(LOWERED), left - .8, y + .85 * down, 0.45)
            drawn.append({"points": [[round(left - .55 - u, 3), round(y + .55 * down - v, 3)], [round(left - .04 - u, 3), round(y + .04 * down - v, 3)]], "arrow": True})
        word(q["below"], left + side / 2, top + side + .4, 0.55)
    return {"numeric": True, "squaresHold": "card", "drawn": drawn, "entries": entries, "offGrid": items, "looseClues": True}


# --- a hexagon of cells named from its middle column, on a circuit ---------------------------------------------------------

#: How far apart the middles of neighbouring cells lie, and how big a cell is.
APART, ROUND = 1.2, 0.5


def letters_said(clue):
    """(the clue as it is filed, how many letters its count says): a count with words in it, "6, hyphen" or "2 abbrevs., 2, 2", stays at
    the end of the clue's own."""
    text, count = clue
    letters = total(re.sub(r"\b\d+ [a-z]+", "", count or ""))
    return worded(clue) if not count or re.fullmatch(r"\d+(?:[,-]\s*\d+)*", count) else {"text": f"{text} ({count})"}, letters


def brain_board(spec):
    """`column`, the last number of the middle column, whose cells count up from 0 at the foot; `branches`, how far one goes out each way.
    Cell n-k is the k-th of the branch that leaves cell n, going up and out."""
    last, out = spec["column"], spec["branches"]
    if not 0 < 2 * out < last:
        raise Held(f"a column up to {last} has no branches of {out}")
    names = {str(n): (out, last - n) for n in range(last + 1)}
    lies = {str(n): (0, n * APART + {0: -0.15, last: 0.15}.get(n, 0)) for n in range(last + 1)}   # the two at the ends stand off a little
    for k in range(1, out + 1):
        for n in range(1, last - k):
            for side, way in (("L", -1), ("R", 1)):
                names[f"{n}-{k}{side}"] = out + way * k, last - n - (k + 1) // 2
                lies[f"{n}-{k}{side}"] = way * k * APART * math.sqrt(3) / 2, (n + k / 2) * APART
    at = {name: (round(x, 3), round(last * APART - y, 3)) for name, (x, y) in lies.items()}
    return {"curves": [{"circle": [x, y, ROUND]} for x, y in at.values()], "cells": [{"at": list(names[name]), "in": list(at[name])} for name in names]}, \
        [2 * out + 1, last + 1], {"names": names, "lies": at}


def circuit(top, foot, side):
    """What the page draws from the cell at `top` round to the one at `foot`, by a line down at `side`: a supply, and a switch left open."""
    (x, high), (_, low) = top, foot
    supply, hinge, far = x - 2.92 * APART, x - 3.33 * APART, x - 2.5 * APART
    bend, small = 0.4, 0.12
    wire = lambda *points: {"points": [[round(a, 3), round(b, 3)] for a, b in points], "width": "bar"}
    turn = [(1 - math.sin(math.radians(a)), 1 - math.cos(math.radians(a))) for a in range(0, 91, 15)]   # from level to upright
    ring = lambda a, b, r: {"circle": [round(a, 3), round(b, 3), r]}
    return [wire((x - ROUND, high), (supply + ROUND, high)), ring(supply, high, ROUND),
            {"words": "~", "at": [round(supply, 3), round(high, 3)], "size": 0.8},
            wire((supply - ROUND, high), *((side + bend * a, high + bend * b) for a, b in turn),
                 *((side + bend * a, low - bend * b) for a, b in reversed(turn)), (hinge - small, low)),
            ring(hinge, low, small), wire((hinge + small * 0.7, low - small * 0.7), (hinge + 0.75, low - 0.6)),
            ring(far, low, small), wire((far + small, low), (x - ROUND, low)),
            {"words": "OUTPUT", "at": [round(x + 2.05, 3), round(high, 3)], "size": 0.5},
            {"words": "INPUT", "at": [round(x + 1.75, 3), round(low, 3)], "size": 0.5}]


def brain(clues, preamble, spec, board, size, made):
    """Each clue is headed by the cells its answer goes in, "7, 4-2L, 8-3R: ..." (Listener 1610), by names the preamble gives them and the
    page prints nowhere. `letters` are the clues' own, as they are printed."""
    last, names = spec["column"], made["names"]
    says(preamble, {"how many cells there are": rf"\b{len(names)}-cell\b",
                    "how the middle column is numbered": rf"\bcells\s+in\s+the\s+central\s+column\s+are\s+numbered\s+0\s+to\s+{last}\s+from\s+Input\b",
                    "how the branches are": r"\bbranches\s+at\s+60\W?\s+left\s+\(=\s?L\)\s+and\s+right\s+\(=\s?R\)\s+are\s+numbered\s+outwards\b",
                    "that the clues list their cells": r"\bentered\s+in\s+(?:the\s+)?cells\s+listed\b"})
    letters = spec["letters"]
    same_names(clues, list(letters.lower()))
    entries, used = [], set()
    for n, letter in enumerate(letters, 1):
        text, count = clues[letter.lower()]
        route, colon, words = text.partition(":")
        listed = re.split(r",\s*", route.strip())
        if not colon or (odd := [name for name in listed if name not in names]):
            raise Held(f"clue {letter} is not headed by cells of the board" + (f": {odd[0]!r}" if colon else ""))
        if len(set(listed)) < len(listed):
            raise Held(f"clue {letter} lists a cell twice")
        clue, long = letters_said((words.strip(), count))
        if long != len(listed):
            raise Held(f"clue {letter} counts {long} letters, and lists {len(listed)} cells")
        cells = [names[name] for name in listed]
        used |= set(listed)
        entries.append({**light(n, "across", cells, clue, label=letter, route=", ".join(listed)), "cells": [{"x": x, "y": y} for x, y in cells]})
    if bare := sorted(set(names) - used):
        raise Held(f"no clue lists the cells {bare[:5]}")
    called = {cell: name for name, cell in names.items()}
    lies = made["lies"]
    return {"lightPaths": "listed", "entries": entries, "squareNames": [[called.get((x, y), "") for x in range(size[0])] for y in range(size[1])],
            "drawn": circuit(lies[str(last)], lies["0"], lies["0"][0] - 6.04 * APART)}


# --- the four hands of a game of bridge ------------------------------------------------------------------------------------

SUITS = {"\u2660": "spades", "\u2665": "hearts", "\u2666": "diamonds", "\u2663": "clubs"}
#: How wide and high a card's square is, and where each hand lies about the table.
CARD = 0.8, 1.23
HANDS = {"North": (4.85, 0), "West": (0, 4.75), "East": (11.1, 4.75), "South": (5.4, 10.45)}
TABLE = (4.7, 5.42, 8.65, 9.2)


def hands_board(spec):
    """{hand: how many squares its row for each suit has, spades first}; a row of the grid is a suit of one hand, or of West's and East's."""
    if set(spec) != set(HANDS) or any(len(rows) != 4 or min(rows) < 1 for rows in spec.values()):
        raise Held("the row does not say how many cards of each suit each hand has")
    runs = tiles.hand_runs(spec)
    cells = {at: square(HANDS[hand][0] + k * CARD[0], HANDS[hand][1] + s * CARD[1], *CARD) for (hand, s), run in runs.items() for k, at in enumerate(run)}
    return polygons(cells), [1 + max(x for x, _ in cells), 12], {"runs": runs}


def hands(clues, preamble, spec, board, size, made):
    """Four hands of cards, a square to each and a row to each suit (Listener 1262): every card stands for a letter, and a suit in rank order is a
    word. A clue is named by its hand and suit, "N. \u2660"; the hands no clue is for are worked out."""
    says(preamble, {"that the cards are letters": r"\bfifty-two\s+cards\b.*\bletter\s+values\b",
                    "that the suits are words": r"\bcards\s+in\s+the\s+suits\s+held\s+by\s+North,\s+South,\s+East,?\s+and\s+West\s+form\s+words\b"})
    runs, entries, clued = made["runs"], [], set()
    at = {f"{hand[0]}. {suit}": (hand, s) for hand in HANDS for s, suit in enumerate(SUITS)}
    for name, clue in clues.items():
        label = made["labels"].get(name)
        if label not in at or at[label] in clued:
            raise Held(f"clue {name} is not named by a hand and a suit of its own: {label!r}")
        clued.add(at[label])
        said, long = letters_said(clue)
        if long != len(runs[at[label]]):
            raise Held(f"clue {label} counts {long} letters, and its row has {len(runs[at[label]])} squares")
        entries.append(light(0, "across", runs[at[label]], said, label=label))
    if odd := [hand for hand in HANDS if 0 < sum(h == hand for h, _ in clued) < 4]:
        raise Held(f"some suits of {odd[0]} have a clue and some none")
    mx, my = middle_of(board, *size)
    put = lambda x, y: [round(x - mx, 3), round(y - my, 3)]
    drawn = [{"words": hand.upper(), "at": put(left + 1.5 * CARD[0], top - 0.42), "size": 0.5} for hand, (left, top) in HANDS.items()]
    drawn += [{"words": suit, "at": put(left - 0.5, top + (s + .5) * CARD[1]), "size": 0.8} for left, top in HANDS.values() for s, suit in enumerate(SUITS)]
    x, y, u, v = TABLE
    drawn.append({"points": [put(x, y), put(u, y), put(u, v), put(x, v), put(x, y)], "width": "bar"})
    left = [{"cells": [{"x": x, "y": y} for x, y in run], "note": f"{hand}\u2019s {list(SUITS.values())[s]}"} for (hand, s), run in runs.items() if (hand, s) not in clued]
    body = {"cardHands": spec, "entries": in_reading_order(entries, 0), "drawn": drawn, **({"unclued": left} if left else {})}
    if why := tiles.hands_fault(body):
        raise Held(why)
    return body


# --- lights that follow a Möbius path ---------------------------------------------------------------------------------
#: The path of the page's example, LISTENER, in squares from the one right of and below the circled number: it crosses itself and closes.
MOBIUS = [(0, -1), (-1, 0), (-2, 1), (-2, -2), (-1, -1), (0, 0), (1, 1), (1, -2)]


def loops_board(spec):
    """`size` [columns, rows]; `numbers` {"1": [x, y]} the crossing of the grid's lines each circled number is printed on; `letters`
    {"a": [x, y]} the square each letter is printed in."""
    cols, rows = spec["size"]
    lights = {}
    for name, (x, y) in spec["numbers"].items():
        run = [(x + dx, y + dy) for dx, dy in MOBIUS]
        inside = [0 <= u < cols and 0 <= v < rows for u, v in run]
        if not all(inside):
            inside = [at in ((0, -1), (-1, 0), (-1, -1), (0, 0)) for at in MOBIUS]   # by the edge, the four squares round the number alone
        lights[name] = [at for at, on in zip(run, inside) if on]
        if any(not (0 <= u < cols and 0 <= v < rows) for u, v in lights[name]):
            raise Held(f"number {name} is not printed inside the grid")
    return polygons({(x, y): square(x, y) for y in range(rows) for x in range(cols)}), [cols, rows], {"lights": lights}


def loops(clues, preamble, spec, board, size, made):
    """Lights that follow the Möbius path the page draws (Listener 3033), from a square the solver finds, and lettered ones entered plainly."""
    says(preamble, {"that the clues follow the path of the example": ring_lights.DRAWN_PATH.pattern})
    ways = {re.sub(r"-(?:across|down)$", "", k): (k, (re.search(r"-(across|down)$", k) or [None, None])[1]) for k in clues}
    same_names(ways, [*spec["numbers"], *spec["letters"]])
    entries, told, squares = [], [], [[""] * size[0] for _ in range(size[1])]
    linked = {k: re.findall(r"\d+", said) for k, said in made["labels"].items() if re.fullmatch(r"\d+(?:\s*(?:&|and|,)\s*\d+)+", said)}
    for name in sorted(spec["numbers"], key=int):
        text, count = clues[ways[name][0]]
        whole = linked.get(name, [name])
        if whole[0] != name or count and total(count) != sum(len(made["lights"][n]) for n in whole):
            raise Held(f"clue {name}'s count ({count}) is not its light's {len(made['lights'][name])} squares")
        cells = ring_lights.clockwise(made["lights"][name], {"way": "path"})
        entries.append(light(int(name), "across", cells, worded((text, count)), label=name, **({"group": [f"{n}-across" for n in whole]} if len(whole) > 1 else {})))
    for n, (name, (x, y)) in enumerate(sorted(spec["letters"].items()), max(map(int, spec["numbers"])) + 1):
        key, way = ways[name]
        if not way or not clues[key][1]:
            raise Held(f"the typing does not say which way {name} runs, and how far")
        cells = [(x + k, y) if way == "across" else (x, y + k) for k in range(total(clues[key][1]))]
        if any(u >= size[0] or v >= size[1] for u, v in cells):
            raise Held(f"{name} runs off the grid")
        squares[y][x] = name
        told.append(f"{n}-{way}")
        entries.append(light(n, way, cells, worded(clues[key]), label=name))
    u, v = size[0] / 2, size[1] / 2
    drawn = []
    def circled(name, x, y):   # white over the grid's lines inside the ring alone: no letter is under it
        cross = [(a * u, b * v) for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1)) for u, v in (((.22, .11), (.11, .11), (.11, .22)) if a == b else ((.11, .22), (.11, .11), (.22, .11)))]
        drawn.extend([{"points": [[round(x + u, 3), round(y + v, 3)] for u, v in cross], "closed": True, "fill": "paper", "line": False},
                      {"circle": [x, y, 0.23], "width": "thin"}, {"words": name, "at": [x, y], "size": 0.24}])
    for name, (x, y) in spec["numbers"].items():
        circled(name, x - u, y - v)
    y0 = -v - 3
    for (x, y), ch in zip(MOBIUS, "LISTENER"):
        drawn += [{"points": [[x + a, y0 + y + b] for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))], "closed": True},
                  {"words": ch, "at": [x + .5, y0 + y + .5], "size": 0.65}]
    for side in (-1, 1):   # from the lower square out, up that side and in to the upper one
        for line in ([(2, 2), (2.6, 2.5)], [(2.6, 2.5), (2.9, 2.5), (3, 2.3), (3, 0)], [(3, 0), (3, -2), (2.8, -2.4), (2.5, -2.5), (2.2, -2.35), (2.04, -2.04)]):
            drawn.append({"points": [[round(u + side * x, 3), round(v + y0 + y, 3)] for x, y in line], "dashed": True, "arrow": True})   # a plain line is measured from the corner
    circled("1", 0, y0)
    return {"startHidden": {"squares": "light", "way": "path", "told": told}, "squareLabels": squares, "drawn": drawn, "entries": entries}


#: What a row names each figure by: (its board, its form).
FIGURES = {"wheels": (wheels_board, wheels), "stars": (stars_board, stars), "clock": (clock_board, clock), "lattice": (lattice_board, lattice),
           "blocks": (blocks_board, blocks), "pyramid": (pyramid_board, pyramid),
           "patches": (patches_board, patches), "football": (football_board, soccer),
           "globe": (globe_board, globe), "hexagram": (hexagram_board, hexagram),
           "dial": (dial_board, dial), "cardiagram": (cardiagram_board, cardiagram), "grids": (grids_board, grids), "hexagons": (hexagons_board, hexagons),
           "wall": (wall_board, wall), "masonry": (masonry_board, masonry), "lettered": (lettered_board, lettered), "flower": (flower_board, flower),
           "brain": (brain_board, brain), "hands": (hands_board, hands),
           "cards": (cards_board, cards), "carousel": (carousel_board, carousel), "magic": (magic_board, magic),
           "loops": (loops_board, loops)}


def board_of(grid):
    """(the key, the board, its size, what its form needs) of a row that names a figure, or None."""
    for key, (board, _) in FIGURES.items():
        if key in grid:
            try:
                made, size, more = board(grid[key])
            except (KeyError, TypeError, ValueError, AttributeError) as why:
                raise Held(f"the row does not say all of its `{key}`: {why!r}") from why
            return key, {"shape": "tiles", **made}, size, more
    return None


def filed(figure, clues, preamble, grid, labels, heads):
    key, board, size, made = figure
    return FIGURES[key][1](clues, preamble, grid[key], board, size, {**made, "labels": labels, "heads": heads})
