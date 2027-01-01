"""The lights of a `startHidden` puzzle (docs/PUZZLE_FORMAT.md): each runs through the squares about the one its number is
printed in, from a square the solver finds. `true` is the eight squares round the number, or six
on a board of hexagons or triangles, either way; an object says what
else its page does (`squares`, `centre`, `way`, `numbersSpell`,
`sidesSpell`, `centres`, `centreIn`, `centreIs`, `pair`, `beside`,
`anticlockwise`, `told`, `open`). An unsolved light's `cells` go clockwise from the top left,
its number's own square last. `squares` "light" is a page whose lights each go round squares of their own, about no printed
number (four pentagons that make a hexagon): a light in one row or column of the grid starts where the page says. `way` "path" is a page
that draws the one path its lights follow, which may cross itself: their `cells` go along it, unsolved from the topmost, and of those the leftmost. Once every answer is known only one grid agrees at every crossing (`turn`)."""
import itertools
import math
import re
from collections import Counter, defaultdict

import cube
import curves
import enumeration
import groups
from groups import entry_id

#: The squares round (0, 0), clockwise from the top left.
ROUND = [(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]
#: The same on a board of hexagons or triangles, whose axes slant (web/app/board.js SIX).
SIX = [(0, -1), (1, -1), (1, 0), (0, 1), (-1, 1), (-1, 0)]
SIX_SIDED = {"hex", "triangle"}


#: The key a rule has beside the file's own on a board of `curves` or of typed corners: {cell: where its middle lies on the page}, as the rows and
#: columns of such cells say nothing of which is beside which.
LAID = "laid"


def rule_of(puzzle):
    """What `startHidden` says beyond the plain ring of eight: {} for `true`."""
    said = puzzle.get("startHidden")
    rule = said if isinstance(said, dict) else {}
    board = puzzle.get("board") or {}
    if not said or "cells" not in board or "net" in board:
        return rule
    cells = curves.cells(board) if "curves" in board else {
        (c["at"][0] + on[0], c["at"][1] + on[1]): [lay(board["points"][n]) for n in c["corners"]]
        for c in board["cells"] for on, lay in curves.copies(c)}
    return {**rule, LAID: {at: curves.middle(points) for at, points in cells.items()}, **({"seam": board["seam"]} if "seam" in board else {})}


def arc(squares):
    """The squares of a light that a thick side keeps from closing on itself (`open`, Listener 3050), clockwise from the end they begin at:
    on a board of hexagons or triangles, those with just one place where the next does not touch the last; else None."""
    turned = clockwise(squares)
    breaks = [i for i, (x, y) in enumerate(turned) if (x - turned[i - 1][0], y - turned[i - 1][1]) not in SIX]
    return turned[breaks[0]:] + turned[:breaks[0]] if len(breaks) == 1 else None


def _spots(squares, rule):
    """Where each of `squares` lies: its column and row, or on a board of `curves` its middle on the page. On one whose edges meet
    (`seam`), the place a whole board over or back that is nearest the first of them."""
    laid = (rule or {}).get(LAID) or {}
    if not laid or not all(at in laid for at in squares):
        return squares
    spots = [laid[at] for at in squares]
    if size := rule.get("seam"):
        spots = [tuple(a - long * round((a - b) / long) for a, b, long in zip(spot, spots[0], size, strict=True)) for spot in spots]
    return spots


def _inside(spots):
    """Of places on the page, those with others all round them: no half turn about one is empty of the rest."""
    def open_(at):
        turns = sorted(math.atan2(v - at[1], u - at[0]) for u, v in spots if (u, v) != at)
        return max(b - a for a, b in zip(turns, [*turns[1:], turns[0] + 2 * math.pi], strict=True))
    return [at for at in spots if open_(at) < math.pi - 0.05]


def _middle(squares, rule):
    """(the middle of `squares`, how near it one of them is the one inside the others). Where the lights of typed cells take their
    number's own (`centre`), that is the one with the rest all round it, wherever the middle of an uneven ring falls."""
    spots = _spots(squares, rule)
    if spots is not squares and "centre" in rule and len(spots) > 3 and len(inner := _inside(spots)) == 1:
        return inner[0], 0.1
    return [sum(axis) / len(spots) for axis in zip(*spots)], 0 if spots is squares else 0.1


def clockwise(squares, rule=None):
    """`squares` clockwise about their middle from the top left, a square in the middle last. Those of a drawn path (`way` "path")
    stay in its order, from the topmost of them, and of those the leftmost."""
    if (rule or {}).get("way") == "path":
        first = min(range(len(squares)), key=lambda i: squares[i][::-1])
        return [*squares[first:], *squares[:first]]
    (u, v), near = _middle(squares, rule)
    spots = dict(zip(squares, _spots(squares, rule)))

    def place(at):
        x, y = spots[at][0] - u, spots[at][1] - v
        return math.hypot(x, y) <= near, (math.atan2(y, x) + 0.75 * math.pi) % (2 * math.pi)
    return sorted(squares, key=place)


def about(puzzle):
    """The squares round (0, 0) on the puzzle's grid."""
    return SIX if (puzzle.get("board") or {}).get("shape") in SIX_SIDED else ROUND


def held(board, cols, x, y):
    """The column that holds the square of ring `y` which column `x` of a `round` board runs through: its first, where
    the ring has fewer squares than there are columns (`rings`), counted on from where its lines stand (`turned`). One cut in
    two (`halved`) is two squares, each held at its own first column."""
    wide, turned = cols // board["rings"][y] if "rings" in board else 1, board["turned"][y] if "turned" in board else 0
    past = (x - turned) % wide
    first = (x - past) % cols
    return (first + wide // 2) % cols if past >= wide / 2 and [first, y] in board.get("halved", ()) else first


def ring_squares(board, cols, y):
    """The columns that hold the squares of ring `y` of a `round` board, clockwise from its first line."""
    turned = board["turned"][y] if "turned" in board else 0
    return [x for x in ((turned + i) % cols for i in range(cols)) if held(board, cols, x, y) == x]


def columns(board, cols, x, y):
    """The columns that the square of ring `y` under column `x` of a `round` board runs through."""
    first, wide = held(board, cols, x, y), cols // board["rings"][y] if "rings" in board else 1
    return {at for at in ((first + i) % cols for i in range(wide)) if held(board, cols, at, y) == first}


def round_from(board, cols, x, y, n):
    """The column of the square `n` squares clockwise of that held at `x` in ring `y` (anticlockwise, below 0). Of a column that
    holds no square, as far on as the ring's squares are wide: it holds none there either."""
    squares, wide = ring_squares(board, cols, y), cols // board["rings"][y] if "rings" in board else 1
    return squares[(squares.index(x) + n) % len(squares)] if x in squares else (x + n * wide) % cols


def halved_faults(board, cols):
    """What is wrong with the `halved` of a `round` board, the squares of a ring that a line cuts in two (Listener 3689): each
    begins where the board's `rings` and `turned` have a square, and is an even number of columns wide, so that its halves are columns too."""
    if "halved" not in board:
        return []
    whole, rings = {k: v for k, v in board.items() if k != "halved"}, board.get("rings") or []
    out = [] if board["halved"] and len({tuple(at) for at in board["halved"]}) == len(board["halved"]) else ["`halved` names no square, or one twice"]
    for x, y in board["halved"]:
        if not (0 <= y < len(rings) and 0 <= x < cols) or held(whole, cols, x, y) != x:
            out.append(f"halved: no square of ring {y} begins at column {x}")
        elif cols // rings[y] % 2:
            out.append(f"halved: the square ({x}, {y}) is {cols // rings[y]} columns wide, which no line halves")
    return out


def bends(squares, rule=None):
    """Whether a light's squares stand in more than one row and more than one column; on a board of `curves` three may."""
    if LAID in (rule or {}):
        return len(squares) > 2
    return len({x for x, _ in squares}) > 1 and len({y for _, y in squares}) > 1


def centred(squares, rule=None):
    """Whether one of a light's squares is in the middle of the others."""
    middle, near = _middle(squares, rule)
    return any(math.dist(at, middle) <= near for at in _spots(squares, rule))


def round_it(puzzle, squares):
    """The squares of a light that goes round to where it began, clockwise, without one inside them; None for one of a page with no
    `startHidden`, and where its lights have squares of their own (`squares` "light") one in a single row or column of the grid."""
    rule = rule_of(puzzle)
    if "startHidden" not in puzzle or rule.get("way") == "steps" or rule.get("squares") == "light" and not bends(squares, rule):
        return None
    if any(groups.cells(e) == squares for e in puzzle["entries"] if entry_id(e) in {*rule.get("told", ()), *rule.get("open", ())}):
        return None
    return clockwise(squares, rule)[:-1] if centred(squares, rule) else clockwise(squares, rule)


def round_centre(puzzle, squares):
    """Whether a light is the cell it ends in and those that touch it, letters in `any` order (the long brick of Listener 1676 and the
    bricks above and below): they need not touch one another."""
    rule = rule_of(puzzle)
    return rule.get("way") == "any" and rule.get("squares") == "light" and "centre" in rule and centred(squares, rule) and clockwise(squares, rule)[-1] == squares[-1]


def ring(x, y, rule=None, steps_round=ROUND):
    """The squares of the light round a number printed at (x, y), clockwise from the top left, that square last. Where only
    some lights take it (`centreIn`), and nobody has found which, no light does."""
    rule = rule or {}
    taken = [d for d in ROUND if 0 in d] if rule.get("squares") == "compass" else steps_round
    return [(x + dx, y + dy) for dx, dy in taken] + ([(x, y)] if "centre" in rule and "centreIn" not in rule else [])


def printed_ring(at, rule, steps_round=ROUND):
    """The squares, clockwise, of the light whose number is printed in the squares `at`."""
    return clockwise(at, rule) if rule.get("squares") == "printed" else ring(*at[0], rule, steps_round)


def round_line(rows, x, y):
    """The squares round the thick line that a number at (x, y) of `rows` (`bars`) stands under or right of, clockwise, in the line's
    whole length; None where neither or both of those sides of its square are thick, the line has begun before it, or the line lies on the grid's edge."""
    def thick(u, v, sign):
        return 0 <= v < len(rows) and 0 <= u < len(rows[v]) and rows[v][u] in (sign, "+")
    under, right = thick(x, y - 1, "b"), thick(x - 1, y, "r")
    if under == right or (thick(x - 1, y - 1, "b") if under else thick(x - 1, y - 1, "r")):
        return None
    long = 1
    while thick(x + long, y - 1, "b") if under else thick(x - 1, y + long, "r"):
        long += 1
    squares = [(u, v) for u in range(x - 1, x + long + 1) for v in (y - 1, y)] if under else [
        (u, v) for u in (x - 1, x) for v in range(y - 1, y + long + 1)]
    return clockwise(squares) if all(0 <= v < len(rows) and 0 <= u < len(rows[v]) for u, v in squares) else None


def steps(squares):
    """Every path through all of `squares`, each step to a square beside, above or below."""
    paths = [[at] for at in squares]
    for _ in squares[1:]:
        paths = [[*path, at] for path in paths for at in squares
                 if at not in path and abs(at[0] - path[-1][0]) + abs(at[1] - path[-1][1]) == 1]
    return paths


def rule_for(rule, eid):
    """`rule` for the one light `eid`: its way is the other where the page's arrow says so (`anticlockwise`), and its squares stand as
    they are where the page shows where it starts (`told`), or take its letters in any order (`jumbled`); one that does not close on itself (`open`) is read from either end."""
    for way in ("told", "open"):
        if eid in (rule or {}).get(way, ()):
            return {**rule, "way": way}
    if eid in (rule or {}).get("jumbled", ()):
        return {**rule, "way": "any"}
    return {**rule, "way": "anticlockwise"} if eid in (rule or {}).get("anticlockwise", ()) else rule


def ways(squares, rule=None):
    """Every order a light's `squares` may be read in: from each square of the ring, clockwise and, but where `rule` says
    `clockwise`, anticlockwise (that alone for a light of its `anticlockwise`, rule_for), the number's own square first, at either end or
    anywhere (`centre`); or by any path of `steps`; or in `any` order."""
    rule = rule or {}
    if rule.get("squares") == "light":
        if rule.get("way") == "told" or not bends(squares, rule):
            return [squares]   # its start is told
        if rule.get("way") == "open":
            return [arc(squares), arc(squares)[::-1]]
        if not centred(squares, rule):
            rule = {k: v for k, v in rule.items() if k != "centre"}
    if "centreIn" in rule and not centred(squares, rule):
        rule = {k: v for k, v in rule.items() if k != "centre"}   # a light that leaves its number's square empty
    squares = clockwise(squares, rule)
    if rule.get("way") == "steps":
        return steps(squares)
    if rule.get("way") == "any":
        return [list(order) for order in itertools.permutations(squares)]
    middle, round_it = (squares[-1:], squares[:-1]) if "centre" in rule else ([], squares)
    turns = {"clockwise": [round_it], "anticlockwise": [round_it[::-1]], "path": [round_it]}.get(rule.get("way"), [round_it, round_it[::-1]])
    found = [way[i:] + way[:i] for way in turns for i in range(len(round_it))]
    places = {None: [0], "first": [0], "end": [0, len(squares) - 1]}.get(rule.get("centre"), range(len(squares)))
    return [way[:k] + middle + way[k:] for way in found for k in places]


def read_so(squares, whole, rule):
    """Whether a light through `whole` may be read in the order `squares`: one of `ways`, which a light read in `any` order has
    too many of to list (362,880 for nine letters, Listener 3487)."""
    if (rule or {}).get("way") == "any":
        return sorted(squares) == sorted(whole)
    return squares in ways(whole, rule)


#: Words that go round squares of their own, and how many words and letters the preamble gives each part: "Each face has to bear
#: four four-lettered words arranged clockwise round the lightly shaded squares" (Listener 1405).
ROUND_SHADED = re.compile(r"\beach\s+face\b[^.]*?\b([a-z]+)\s+([a-z]+)-letter(?:ed)?\s+words\s+arranged\s+clockwise\s+round\s+the\s+"
                          r"(?:\w+\s+)?shaded\s+squares\b", re.IGNORECASE)


def hub_of(squares):
    """{(x, y)} of the one hexagon that all of `squares` touch, or none."""
    return set.intersection(*({(x + dx, y + dy) for dx, dy in SIX} for x, y in squares))


def ringed(puzzle):
    """{(x, y)} of the squares a light goes round and none goes through, on a page whose lights print no middle (`squares`
    "light", no `centre`): the one square that the light's four, or eight, are all beside, or on a board of hexagons its five or six."""
    rule, out = rule_of(puzzle), set()
    if rule.get("squares") != "light" or "centre" in rule:
        return out
    for e in puzzle["entries"]:
        at = groups.cells(e)
        x, y = (sum(c[k] for c in at) // len(at) for k in (0, 1))
        if set(at) in (set(ring(x, y)), set(ring(x, y, {"squares": "compass"}))):
            out.add((x, y))
        elif about(puzzle) is SIX and len(at) > 3:
            out |= hub_of(at)
    return out - {at for e in puzzle["entries"] for at in groups.cells(e)}


def shaded_faults(puzzle):
    """What is wrong where the preamble has the words go round the shaded squares: those are the middles of the lights, each and no other."""
    if not ROUND_SHADED.search(puzzle.get("preamble") or ""):
        return []
    shaded, inside = {(m["x"], m["y"]) for m in puzzle.get("marked") or () if m.get("shaded")}, ringed(puzzle)
    return [*(f"the preamble's words go round the shaded squares, and ({x}, {y}) is shaded with no light round it" for x, y in sorted(shaded - inside)),
            *(f"the preamble's words go round the shaded squares, and ({x}, {y}), which a light goes round, is not shaded" for x, y in sorted(inside - shaded))]


#: A board of hexagons with a quotation round its edge: "an appropriate quotation plus its author's name will appear around the outside of the diagram".
#: Or "Running clockwise around the outside of the diagram will appear an appropriate quotation" (Listener 2877).
OUTSIDE = re.compile(r"\bquotation\b[^.]*\b(?:will\s+)?appears?\s+(?:a)?round\s+the\s+(?:outside|edge)\s+of\s+the\s+(?:diagram|grid)\b"
                     r"|\b(?:a)?round\s+the\s+(?:outside|edge)\s+of\s+the\s+(?:diagram|grid)\s+(?:will\s+)?appears?\b[^.:;]*\bquotation\b", re.I)

#: A page with two lists of clues where the answer to a numbered one is never entered: changed in one letter and put in another
#: order it answers a lettered clue, and that word goes round the number (Listener 2877).
LETTERED_ANSWERS = re.compile(r"\banswer\s+to\s+each\s+numbered\s+clue\b[^.]*\bone\s+letter\s+changed\b[^.]*\bsatisfies\s+one\s+of\s+the\s+lettered"
                              r"\s+clues\.\s+This\s+second\s+word\s+is\s+to\s+be\s+entered\b[^.]*\bnumber\s+of\s+the\s+first\s+clue\b", re.I)


def outline(board):
    """The squares round the edge of a `board` of hexagons ({(x, y)}), clockwise from the left end of its top row; None where its edge
    passes one square twice, or it has squares in more than one piece or none."""
    board = set(board)
    if len(board) < 3:
        return None
    start = min(board, key=lambda at: at[::-1])
    at, way, out = start, 0, []
    while True:
        way = next((k % 6 for k in range(way, way + 6) if (at[0] + SIX[k % 6][0], at[1] + SIX[k % 6][1]) in board), None)
        if way is None or at in out:
            return None
        out.append(at)
        at, way = (at[0] + SIX[way][0], at[1] + SIX[way][1]), (way + 4) % 6   # the next after the way back, clockwise
        if at == start:
            break
    return out if _joined(board) else None


def _joined(board):
    """Whether every square of `board` is reached from any other."""
    seen, todo = set(), [min(board)]
    while todo:
        if (at := todo.pop()) in board and at not in seen:
            seen.add(at)
            todo += [(at[0] + u, at[1] + v) for u, v in SIX]
    return len(seen) == len(board)


def edge_of(puzzle):
    """The `outline` of a puzzle's board, whose `blank` says where it has no square."""
    size, blank = puzzle["dimensions"], puzzle.get("blank") or ()
    return outline({(x, y) for y in range(size["rows"]) for x in range(size["cols"]) if not blank or blank[y][x] != "o"})


def with_outside(puzzle, body):
    """`body` with the edge of `puzzle`'s board among its unclued lights, which the preamble's quotation goes round (`outside_faults`)."""
    light = {"cells": [{"x": x, "y": y} for x, y in edge_of(puzzle)],
             "note": "Round the outside of the diagram, clockwise from the left end of the top row: a quotation and its author, which may begin anywhere"}
    return {**body, "unclued": [light, *(body.get("unclued") or ())]}


def outside_faults(puzzle):
    """What is wrong where the preamble puts a quotation round the outside of a board of hexagons (Listener 3050): that edge is an unclued
    light, whole and clockwise from the left end of the top row, and without it nothing holds the quotation to its squares."""
    if (puzzle.get("board") or {}).get("shape") != "hex" or not OUTSIDE.search(puzzle.get("preamble") or ""):
        return []
    round_it = edge_of(puzzle)
    if round_it is None or any(groups.cells(light) == round_it for light in puzzle.get("unclued") or []):
        return []
    return ["the preamble puts a quotation round the outside of the diagram, and no unclued light is that edge, clockwise from the left end of the top row"]


def lettered_faults(puzzle):
    """What is wrong with the clue lines of a page of LETTERED_ANSWERS: as many numbered lines as lettered ones and as lights, each
    numbered answer `notEntered`, and each lettered one `among` all the lights, as which goes round which number is the solver's."""
    if not LETTERED_ANSWERS.search(puzzle.get("preamble") or ""):
        return []
    lights, lines = [entry_id(e) for e in puzzle["entries"]], puzzle.get("offGrid") or []
    numbered = [item for item in lines if (item.get("label") or "").isdigit()]
    lettered = [item for item in lines if item not in numbered]
    if [item["label"] for item in numbered] != [str(k) for k in range(1, len(lights) + 1)] or len(lettered) != len(lights):
        return [f"{len(numbered)} numbered clues and {len(lettered)} lettered ones for {len(lights)} lights"]
    return [f"clue {item.get('label')}: the answer to a numbered clue is `notEntered`, and a lettered clue's is `among` every light" for item in lines
            if (item.get("notEntered") is not True if item in numbered else "notEntered" in item or set(item.get("among") or ()) != set(lights))]


#: "All other clues are to be entered following the 'Möbius' path as 'Listener' in the example shown; the starting position must be
#: determined by other words cross-checking" (Listener 3033).
DRAWN_PATH = re.compile(r"\bentered\s+following\s+the\b[^.;]{1,30}\bpath\b[^.;]{1,40}\bin\s+the\s+example\s+shown\W+(?:the\s+)?start(?:ing)?\s+"
                        r"(?:position|square|cell)\s+must\s+be\s+(?:determined|found)\b", re.I)


def path_faults(puzzle):
    """What is wrong with a page whose lights follow one drawn path (`way` "path"): the preamble says so, the `told` lights are those in
    one row or column, and every other light of one length is the same path, moved."""
    rule = {k: v for k, v in rule_of(puzzle).items() if k != LAID}
    if (rule.get("way") == "path") != bool(DRAWN_PATH.search(puzzle.get("preamble") or "")):
        return ['startHidden.way "path" goes with a preamble that says the clues are entered following the path in the example, and with no other']
    if rule.get("way") != "path":
        return []
    lights = {entry_id(e): groups.cells(e) for e in puzzle["entries"]}
    plain = {eid for eid, squares in lights.items() if not bends(squares)}
    if rule.get("squares") != "light" or set(rule) - {"squares", "way", "told"} or set(rule.get("told", ())) != plain or plain == set(lights):
        return ['startHidden.way "path" goes with `squares` light and, as `told`, each light in one row or column, and with nothing else']
    shapes = defaultdict(set)
    for eid, squares in lights.items():
        if eid not in plain:
            (x, y), *_ = along = clockwise(squares, rule)
            shapes[len(along)].add(tuple((u - x, v - y) for u, v in along))
    return [f"startHidden.way \"path\": the lights of {long} squares do not follow one path" for long, found in sorted(shapes.items()) if len(found) > 1]


def light_faults(puzzle, e, name):
    """What is wrong with the squares of light `e`, whose printed number is `name`."""
    rule = rule_of(puzzle)
    at = [(x, y) for y, row in enumerate(puzzle.get("squareLabels") or ()) for x, n in enumerate(row) if n == name]
    if rule.get("squares") == "light":
        squares = groups.cells(e)
        middle = hub_of(squares) if about(puzzle) is SIX and len(squares) > 3 else set()   # a number may stand in the hexagon its light goes round
        if at and not e.get("label") and not set(at) & (set(squares) | middle):
            return [f"{name!r} is printed in none of its squares"]
        if entry_id(e) in rule.get("told", ()) or not bends(squares, rule):
            return []
        if entry_id(e) in rule.get("open", ()):
            if not (along := arc(squares)) or squares != along and not (e.get("solution") and squares == along[::-1]):
                return ["a light that does not close on itself runs from one of its ends to the other, clockwise while it is unsolved"]
            return []
        if centred(squares, rule) and "centre" not in rule:
            return ["it has a square in the middle of the others, and startHidden has no `centre`"]
        if e.get("solution"):
            return [] if read_so(squares, squares, rule_for(rule, entry_id(e))) else ["its cells do not go once round, or not the way the page says"]
        return [] if squares == clockwise(squares, rule) else ["an unsolved light's cells go " + ("along its path from the topmost" if rule.get("way") == "path" else "clockwise from the top left")
                                                            + ": nobody has found where it starts"]
    if not at or len(at) > 1 and rule.get("squares") != "printed":
        return [f"{name!r} is printed in {len(at)} squares, not one"]
    whole, squares = printed_ring(at, rule, about(puzzle)), groups.cells(e)
    if squares == whole and not e.get("solution"):
        return []
    if "centreIn" in rule and at[0] in squares:
        whole = [*whole, at[0]]
    if not read_so(squares, whole, rule_for(rule, entry_id(e))):
        return [f"its cells do not go once round the square {name!r} is printed in"]
    if not e.get("solution"):
        return ["an unsolved light's cells go clockwise from the top left: nobody has found where it starts"]
    return []


def unlaid(puzzle, e):
    """The squares of light `e` as an unsolved puzzle lists them, which says nothing of where its answer starts."""
    rule = rule_of(puzzle)
    if rule.get("squares") == "light":
        if entry_id(e) in rule.get("open", ()):
            return arc(groups.cells(e)) or groups.cells(e)
        return clockwise(groups.cells(e), rule) if bends(groups.cells(e), rule) and entry_id(e) not in rule.get("told", ()) else groups.cells(e)
    name = e.get("label") or str(e["number"])
    at = [(x, y) for y, row in enumerate(puzzle["squareLabels"]) for x, n in enumerate(row) if n == name]
    return printed_ring(at, rule, about(puzzle))


def stands(puzzle, e):
    """The square (x, y) that the lights of a page which numbers none are counted by: the first of `e`, or of a ring of its own
    squares (`squares` "light") where it starts unsolved. A solved ring starts where its answer does, often in a square it shares
    with another (Listener 3642), and its number is not to change as it is solved."""
    return unlaid(puzzle, e)[0] if rule_of(puzzle).get("squares") == "light" else (e["position"]["x"], e["position"]["y"])


def set_cells(e, squares):
    if squares == groups.cells(e):
        return   # a plain run states no cells
    e["cells"] = [{"x": x, "y": y} for x, y in squares]
    e["position"] = dict(e["cells"][0])
    e["length"] = len(squares)   # which the answer settles where only some lights take their number's square (`centreIn`)


def room(puzzle, e, word):
    """The squares of light `e` that its answer `word` takes: its own, and on a page where only some lights take the square
    their number is printed in (`centreIn`), that one too for an answer of one letter more."""
    squares = groups.cells(e)
    if "centreIn" not in rule_of(puzzle):
        return squares
    squares = unlaid(puzzle, e)
    name = e.get("label") or str(e["number"])
    return squares + ([at for at in hubs(puzzle) if puzzle["squareLabels"][at[1]][at[0]] == name] if len(word) == len(squares) + 1 else [])


def settled(puzzle, eid, word):
    """`puzzle` with the unsolved light `eid` laid as `word` reads round it, the solved lights' letters agreeing, in a
    copy; `puzzle` itself where the light is solved, `word` does not fit or only one grid is not left."""
    entry = next(e for e in puzzle["entries"] if entry_id(e) == eid)
    if "startHidden" not in puzzle or entry.get("solution") or len(word) != len(room(puzzle, entry, word)):
        return puzzle
    given = {at: ch for e in puzzle["entries"] if e.get("solution") for at, ch in zip(groups.cells(e), e["solution"])}
    for _, light in groups.unclued(puzzle):
        given.update(zip(groups.cells(light), light.get("solution") or ""))
    rule, rings, words = rule_of(puzzle), {eid: room(puzzle, entry, word)}, {eid: word}
    if "equalWays" in rule:     # a count over every light: asked once this is the last, and of them all
        others = {entry_id(e): e for e in puzzle["entries"] if e is not entry}
        if all(e.get("solution") for e in others.values()):
            rings.update({other: groups.cells(e) for other, e in others.items()})
            words.update({other: e["solution"] for other, e in others.items()})
        else:
            rule = {k: v for k, v in rule.items() if k != "equalWays"}
    found = placings(rings, words, rule, given, same=one_of(puzzle))
    if len(found) != 1:
        return puzzle
    set_cells(laid := dict(entry), found[0][eid])
    return {**puzzle, "entries": [laid if e is entry else e for e in puzzle["entries"]]}


def bare(text):
    """The letters of `text`, in capitals."""
    return "".join(ch for ch in str(text).upper() if "A" <= ch <= "Z")


def hubs(puzzle):
    """The squares that hold a printed number."""
    return [(x, y) for y, row in enumerate(puzzle.get("squareLabels") or ()) for x, name in enumerate(row) if name]


def sides(puzzle):
    """The open squares of the grid's four outer lines, which hold the "extreme-most letters on each side"."""
    dims = puzzle["dimensions"]
    return sorted({(x, y) for e in puzzle["entries"] for x, y in groups.cells(e)
                   if x in (0, dims["cols"] - 1) or y in (0, dims["rows"] - 1)})


#: The preamble's words for what some letters of the finished grid make in some order: those of the numbered squares, and
#: the extreme-most of each side (Listener 1550, 2049).
_FORM = r"\s+may\s+be\s+(?:re)?arranged\s+to\s+(?:form|make|spell)\s*:\s*([^.;:]*[^.;:\s])"
SAID = {"numbersSpell": re.compile(r"\bletters\s+(?:appearing\s+|which\s+appear\s+)?in\s+the\s+numbered\s+(?:squares|cells)" + _FORM, re.I),
        # "The letters in the twenty-four peripheral hexagons can be arranged as ..." (Listener 1628).
        "sidesSpell": re.compile(r"\b(?:extreme-?\s?most\s+letters\s+(?:on|of|at)\s+each\s+side"
                                 r"|letters\s+in\s+the\s+(?:[a-z-]+\s+)?peripheral\s+(?:hexagons|squares|cells))"
                                 r"(?:\s+can\s+be\s+(?:re)?arranged\s+as\s*:?\s*([^.;:]*[^.;:\s])|" + _FORM + ")", re.I)}
#: "the letters in the squares form a 6 x 6 word square" (Listener 1628): the numbered squares, row by row, are one
#: light the page gives no clue for, and its answer tells apart the ways round that the crossings allow.
WORD_SQUARE = re.compile(r"\bletters\s+in\s+the\s+(?:numbered\s+)?(?:squares|cells)\s+(?:form|make)\s+an?\s+"
                         r"(\d+)\s*(?:x|×|by)\s*(\d+)\s+word[\s-]square\b", re.I)


#: "When completed, the numbered squares spell out an appropriate quotation" (Listener 2376): one light the page gives no clue for.
QUOTATION = re.compile(r"\bthe\s+numbered\s+(?:squares|cells)\s+spell\s+out\s+an?\s+(?:\w+\s+)?(?:quotation|phrase|saying)\b", re.I)


def quotation(puzzle):
    """The `unclued` light over the numbered squares of `puzzle`, in number order, where its preamble says they spell a
    quotation (QUOTATION) and they are numbered from 1 with none left out, else None."""
    at = {puzzle["squareLabels"][y][x]: {"x": x, "y": y} for x, y in hubs(puzzle)}
    names = [str(n) for n in range(1, len(at) + 1)]
    if not QUOTATION.search(" ".join(str(puzzle.get("preamble") or "").split())) or not at or set(at) != set(names) or len(at) != len(hubs(puzzle)):
        return None
    return {"cells": [at[name] for name in names], "note": "The numbered squares, in order: a quotation"}


def said(preamble, room):
    """{"numbersSpell" | "sidesSpell": the words `preamble` gives} of a page with `room` ({key: how many squares}) for them.
    Words of another number of letters can be no arrangement of those squares, so they are left out."""
    text = " ".join(str(preamble or "").split())
    found = {key: next(g for g in m.groups() if g) for key, says in SAID.items() if (m := says.search(text))}
    return {key: words for key, words in found.items() if len(bare(words)) >= 8 and len(bare(words)) == room.get(key)}


def word_square(puzzle):
    """The `unclued` light over the numbered squares of `puzzle` where its preamble says their letters form a word
    square (WORD_SQUARE) of as many squares as are numbered, else None."""
    text = " ".join(str(puzzle.get("preamble") or "").split())
    squares, m = hubs(puzzle), WORD_SQUARE.search(text)
    if not m or int(m[1]) != int(m[2]) or int(m[1]) ** 2 != len(squares):
        return None
    return {"cells": [{"x": x, "y": y} for x, y in squares],
            "note": f"The numbered squares, in order: a {m[1]} x {m[2]} word square"}


def spelt(puzzle):
    """[(key, squares, words)] of what the rule says some squares make in some order."""
    rule = rule_of(puzzle)
    return [(key, at(puzzle), rule[key]) for key, at in (("numbersSpell", hubs), ("sidesSpell", sides)) if key in rule]


#: How a fault names the squares of each.
SQUARES = {"numbersSpell": "the numbered squares", "sidesSpell": "the outer squares of the four sides"}


#: "The starting cell and direction of entry is indicated for these four lights" (Listener 3050): a dot and an arrow.
START_DRAWN = re.compile(r"\bstarting\s+(?:cell|square|hexagon)s?\s+and\s+(?:the\s+)?directions?\s+of\s+entry\s+(?:is|are)\s+(?:indicated|shown|given)\b", re.I)


#: "Petal lights radiate from the centre" (Listener 1042): those begin there, and the others go round.
FROM_CENTRE = re.compile(r"\blights\s+radiate\s+from\s+the\s+centre\b", re.I)


def drawn_start_faults(puzzle, rule, printed):
    """What is wrong with the lights whose start the page draws (`told`) and those that do not close on themselves (`open`)."""
    out, every = [], {entry_id(e): groups.cells(e) for e in puzzle["entries"]}
    thick = rule.get("way") == "clockwise" and re.search(r"\bbeginning\s+at\s+the\s+thick(?:er)?\s+radi(?:i|us)\b", printed, re.I)
    drawn = "way" not in rule and START_DRAWN.search(printed) or FROM_CENTRE.search(printed)
    if "told" in rule and rule.get("way") != "path" and (   # those of a path are path_faults'
            rule.get("squares") != "light" or not rule["told"] or not set(rule["told"]) < set(every) or not (thick or drawn)):
        out.append("startHidden.told lists the lights, and not all of them, whose start the page draws and its preamble speaks of, of a page whose lights go round squares of their own, "
                   "`clockwise` or as the page draws")
    if "open" in rule:
        loose = {eid for eid, squares in every.items() if arc(squares)} - set(rule.get("told", ()))
        if rule.get("squares") != "light" or "way" in rule or about(puzzle) is not SIX or not loose or set(rule["open"]) != loose:
            out.append("startHidden.open lists every light with one break in its round of hexagons, on a page whose lights go round squares of their own, either way")
    return out


def spell_faults(puzzle):
    """What is wrong with `startHidden.numbersSpell` or `sidesSpell`, the preamble's words for what the letters in the numbered
    squares, or in the outer lines of the grid, make in some order: the preamble prints them, and a solved grid holds just
    those letters there."""
    out, printed = path_faults(puzzle), " ".join(str(puzzle.get("preamble") or "").split())
    rule = rule_of(puzzle)
    if "centres" in rule:
        if rule["centres"] != "different" or "centre" not in rule or not re.search(r"\bdifferent\s+in\s+each\s+case\b", printed, re.I):
            out.append('startHidden.centres is "different", on a page with a `centre` whose preamble says "different in each case"')
        elif all(e.get("solution") for e in puzzle["entries"]):
            letters = {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), e["solution"])}
            if repeats(middles({entry_id(e): groups.cells(e) for e in puzzle["entries"]}, rule), letters):
                out.append("startHidden.centres: two of the middle squares hold the same letter")
    if "centreIs" in rule:
        if rule["centreIs"] != "label" or rule.get("centre") != "any" or rule.get("squares") != "light" or not LABEL_CENTRE.search(printed):
            out.append('startHidden.centreIs is "label", on a page whose preamble puts the letter that labels each clue at the centre of its light')
        elif all(e.get("solution") for e in puzzle["entries"]):
            lines = {entry_id(e): (e["clue"].get("lines") or [None])[0] for e in puzzle["entries"]}
            held, why = labelled(puzzle, {entry_id(e): groups.cells(e) for e in puzzle["entries"]}, lines)
            letters = {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), e["solution"])}
            out += why + [f"startHidden.centreIs: square {at} holds {letters.get(at)}, and its clue's label is {ch}"
                          for at, ch in held.items() if letters.get(at) != ch]
    if bool(EQUAL_WAYS.search(printed)) != ("equalWays" in rule):
        out.append("startHidden.equalWays goes with a preamble that says an equal number of the answers go clockwise and anticlockwise, and with no other")
    elif "equalWays" in rule and ("way" in rule or "squares" in rule or "pair" in rule or len(puzzle["entries"]) % 2):
        out.append("startHidden.equalWays is for an even number of lights, each read either way round its number")
    elif "equalWays" in rule and all(e.get("solution") for e in puzzle["entries"]):
        laid = [(groups.cells(e), e["solution"]) for e in puzzle["entries"]]
        if not equal(senses(squares, word, rule)[frozenset(zip(squares, word))] for squares, word in laid):
            out.append("startHidden.equalWays: more of the answers go one way round than the other")
    if "centreIn" in rule:
        count, held = rule["centreIn"], sum(centred(groups.cells(e), rule) for e in puzzle["entries"])
        if (type(count) is not int or not 0 < count < len(puzzle["entries"]) or "centre" not in rule or "squares" in rule
                or count not in {int(w) if w.isdecimal() else enumeration.NUMBER_WORDS.get(w) for w in re.findall(r"\w+", printed.lower())}):
            out.append("startHidden.centreIn is how many of the lights the preamble says take their number's own square, beside a `centre`")
        elif held > count or held != count and all(e.get("solution") for e in puzzle["entries"]):
            out.append(f"startHidden.centreIn: {held} lights take their number's own square, not {count}")
    if "anticlockwise" in rule and (rule.get("way") != "clockwise" or rule.get("squares") != "light"
                                    or not set(rule["anticlockwise"]) <= {entry_id(e) for e in puzzle["entries"]}
                                    or not re.search(r"\barrows?\b", printed, re.I)):
        out.append("startHidden.anticlockwise lists the lights whose arrow goes the other way, of a page whose lights go `clockwise` round squares of their own")
    even = [entry_id(e) for e in puzzle["entries"] if (e.get("number") or 1) % 2 == 0] if EVEN_JUMBLED.search(printed) else []
    if rule.get("jumbled", []) != even or even and set(rule) != {"jumbled"}:
        out.append("startHidden.jumbled lists the even-numbered lights, where the preamble says they are jumbled, and stands alone")
    out += drawn_start_faults(puzzle, rule, printed)
    if "pair" in rule and (set(rule) != {"pair"} or not re.search(r"\bfour-letter\b", printed, re.I)
                           or any(e["length"] != 8 for e in puzzle["entries"])):
        out.append("startHidden.pair is two answers of the preamble's four letters in a ring of eight, with nothing else said of it")
    for key, squares, words in spelt(puzzle):
        text = " ".join(words.split())
        if text not in printed or key == "numbersSpell" and "centre" not in rule_of(puzzle):
            out.append(f"startHidden.{key} is the preamble's own words, on a page whose {SQUARES[key][4:]} take a letter")
        elif all(e.get("solution") for e in puzzle["entries"]):
            letters = {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), e["solution"])}
            held = "".join(letters.get(at, "") for at in squares)
            if sorted(held) != sorted(bare(text)):
                out.append(f"startHidden.{key}: the letters in {SQUARES[key]}, {held}, do not make {text!r}")
    return out


def apart(paths, word):
    """The `paths` that lay `word` differently, the first of each that put the same letters in the same squares."""
    laid = {}
    for path in paths:
        laid.setdefault(frozenset(zip(path, word)), path)
    return list(laid.values())


def alike(a, b):
    """Whether two letters are next to each other in the alphabet, A and Z too."""
    return (ord(a) - ord(b)) % 26 in (1, 25)


class Beside:
    """The rule of a page whose letters are next in the alphabet to those over a thick line from them (`beside`, Listener 1329):
    of two letters of one light that could change places, the earlier is in the square nearer the grid's middle."""

    def __init__(self, rings):
        self.rings, home = rings, {at: eid for eid, squares in rings.items() for at in squares}
        self.over = {at: [to for dx, dy in ROUND if 0 in (dx, dy) and home.get(to := (at[0] + dx, at[1] + dy), eid) != eid]
                     for at, eid in home.items()}
        self.near = {eid: {home[to] for at in squares for to in self.over[at]} for eid, squares in rings.items()}
        self.middle = [(min(axis) + max(axis)) / 2 for axis in zip(*home)]

    def far(self, at):
        return round(math.dist(at, self.middle), 6)

    def holds(self, eid, letters):
        """Whether the light just laid keeps the rule, and each light all of whose neighbours are now laid its second half."""
        if not all(alike(letters[at], letters[to]) for at in self.rings[eid] for to in self.over[at] if to in letters):
            return False
        return not any(self.swapped(light, letters) for light in {eid, *self.near[eid]}
                       if all(self.rings[other][0] in letters for other in {light, *self.near[light]}))

    def swapped(self, eid, letters):
        """Whether two letters of a light could change places, and the later in the alphabet is the nearer to the middle."""
        return any(letters[a] < letters[b] and self.far(a) > self.far(b)
                   and all(alike(letters[b], letters[to]) for to in self.over[a]) and all(alike(letters[a], letters[to]) for to in self.over[b])
                   for a, b in itertools.permutations(self.rings[eid], 2))


#: "proceed clockwise or anti-clockwise (an equal number each way)" (Listener 2807): half the lights are read each way (`equalWays`).
EQUAL_WAYS = re.compile(r"\bclockwise\W+(?:or|and)\s+(?:anti|counter)-?\s?clockwise\W+(?:in\s+|with\s+)?(?:an\s+)?equal\s+numbers?"
                        r"(?:\s+(?:of|going)\b[\w\s]*?)?\s+(?:each|either)\s+way\b", re.I)


def senses(squares, word, rule=None):
    """{the squares each letter of `word` goes in: the ways round, "clockwise" and "anticlockwise", that put them there}. ZEBEDEE may be laid
    alike both ways."""
    out = defaultdict(set)
    for way in ("clockwise", "anticlockwise"):
        for path in ways(squares, {**(rule or {}), "way": way}):
            out[frozenset(zip(path, word))].add(way)
    return out


def equal(each):
    """Whether as many lights can be read one way as the other: `each`, the senses of every light, and None for one not laid yet, which
    may be either."""
    each = list(each)
    return all(sum(one == {way} for one in each) * 2 <= len(each) for way in ("clockwise", "anticlockwise")) and len(each) % 2 == 0


def one_of(puzzle):
    """{square: the first of the squares that hold what it holds} where the page's meeting edges hold the same (`edgesMatch`)."""
    return {(x, y): min((x, y), *((u, v) for v, u in same)) for (y, x), same in cube.alike(puzzle).items()}


#: How many squares `scattered` tries letters in before it says that the words alone do not settle the grid.
TRIES = 200_000


def scattered(rings, words, letters, same):
    """placings of words whose letters go in their rings' squares in any order, nothing but the crossings and `letters` ({square:
    the letter it is known to hold}) placing them (Listener 3487): up to two, or two alike where TRIES run out first."""
    lights = {eid: [same.get(at, at) for at in squares] for eid, squares in rings.items()}
    through = defaultdict(list)
    for eid, squares in lights.items():
        for at in squares:
            through[at].append(eid)
    left, held, found, tries = {eid: Counter(words[eid]) for eid in rings}, {}, [], 0

    def put(at, ch, by):
        for eid in through[at]:
            left[eid][ch] += by
        if by < 0:
            held[at] = ch
        else:
            del held[at]

    def choices():
        """The fewest [(square, letter)] one of which must be so: what a square may hold, or where a light's letter may go."""
        may = {at: {ch for ch in left[eids[0]] if all(left[eid][ch] > 0 for eid in eids)} for at, eids in through.items() if at not in held}
        options = [[(at, ch) for ch in sorted(some)] for at, some in may.items()]
        for eid, squares in lights.items():
            for ch, count in left[eid].items():
                if count > 0:
                    where = [(at, ch) for at in squares if ch in may.get(at, ())]
                    if len(where) <= count or count == 1:   # so no two choices lead to one grid
                        options.append(where[:1] if len(where) == count else where if count == 1 else [])
        return min(options, key=len)

    def lay():
        nonlocal tries
        tries += 1
        if len(held) == len(through):
            found.append(dict(held))
            return
        for at, ch in choices():
            if len(found) > 1 or tries > TRIES:
                break
            put(at, ch, -1)
            lay()
            put(at, ch, 1)

    for at, ch in letters.items():
        if at in through:
            if not all(left[eid][ch] > 0 for eid in through[at]):
                return []
            put(at, ch, -1)
    lay()
    if tries > TRIES:
        found = (found or [None]) * 2

    def order(eid, fill):
        spare = list(zip(rings[eid], lights[eid]))
        out = []
        for ch in words[eid]:
            out.append(spot := next(s for s in spare if fill[s[1]] == ch))
            spare.remove(spot)
        return [at for at, _ in out]
    return [fill and {eid: order(eid, fill) for eid in rings} for fill in found[:2]]


def placings(rings, words, rule=None, given=None, made=(), same=None):
    """Up to two grids that hold each word in its ring with every crossing agreeing: {id: its squares in order}. Ways of
    one word that put the same letters in the same squares (TSETSE from either T, ZEBEDEE either way round) are one, the first
    of `ways`. `given`: {square: the letter it is known to hold}. `made`: [(squares, the letters they hold in some order)].
    `same`: one_of, the squares that count as one."""
    same = same or {}
    found, letters = [], {same.get(at, at): ch for at, ch in (given or {}).items()}
    if (rule or {}).get("way") == "any" and not (rule.get("beside") or made):
        return scattered(rings, words, letters, same)
    pools = [(set(squares), Counter(held)) for squares, held in made]
    unlike = middles(rings, rule) if (rule or {}).get("centres") == "different" else set()
    orders = {eid: apart(ways(squares, rule_for(rule, eid)), words[eid]) for eid, squares in rings.items()}
    beside = Beside(rings) if (rule or {}).get("beside") else None
    turned = {eid: senses(squares, words[eid], rule) for eid, squares in rings.items()} if (rule or {}).get("equalWays") else None
    crosses = defaultdict(set)
    for eid, squares in rings.items():
        for at in squares:
            crosses[same.get(at, at)].add(eid)
    # Each light laid touches one laid before it wherever one does, so a wrong turn is met at once.
    order, left = [], dict.fromkeys(rings)
    while left:
        done = set(order)
        nearest = max(left, key=lambda eid: len(beside.near[eid] & done) if beside else sum(bool(crosses[same.get(at, at)] & done) for at in rings[eid]))
        order.append(nearest)
        del left[nearest]

    def lay(k, chosen):
        if len(found) > 1:
            return
        if k == len(order):
            found.append(dict(chosen))
            return
        eid = order[k]
        for way in orders[eid]:
            laid = [(same.get(at, at), ch) for at, ch in zip(way, words[eid])]
            if turned and not equal(turned[other][frozenset(zip(path, words[other]))] if path else None
                                    for other, path in {**dict.fromkeys(rings), **chosen, eid: way}.items()):
                continue
            new = {at: ch for at, ch in laid if at not in letters}
            if any({**new, **letters}[at] != ch for at, ch in laid):
                continue
            if unlike & new.keys() and repeats(unlike, {**letters, **new}):
                continue
            used = [Counter(ch for at, ch in new.items() if at in among) for among, _ in pools]
            if any(took - spare for took, (_, spare) in zip(used, pools)):
                continue
            for took, (_, spare) in zip(used, pools):
                spare.subtract(took)
            letters.update(new)
            if not beside or beside.holds(eid, letters):
                lay(k + 1, {**chosen, eid: way})
            for took, (_, spare) in zip(used, pools):
                spare.update(took)
            for at in new:
                del letters[at]
    lay(0, {})
    return found


def middles(rings, rule=None):
    """The middle square of each of `rings` ({id: squares}) that has one inside the others."""
    return {clockwise(squares, rule)[-1] for squares in rings.values() if centred(squares, rule)}


def repeats(squares, letters):
    """Whether two of `squares` hold one letter."""
    held = [letters[at] for at in squares if at in letters]
    return len(held) != len(set(held))


#: "THE letter used to label each clue ... should be placed in the isolated box at the centre of a 3 by 3 square" (Listener 3642).
LABEL_CENTRE = re.compile(r"\bletters?\s+used\s+to\s+label\s+each\s+clue\b[^.]*\.\s+This\s+letter\s+should\s+be\s+(?:placed|entered)\s+in\s+the\s+"
                          r"(?:isolated\s+)?(?:box|square|cell)\s+at\s+the\s+cent(?:re|er)\b", re.I)


def labelled(puzzle, rings, lines):
    """({square: letter}, []) of the middle squares of `rings`, each holding the letter that labels the clue its light answers
    (`centreIs`). `lines`: {entry id: the number of its clue line}. Or ({}, why they are not known)."""
    clues, out = puzzle.get("offGrid") or [], {}
    for eid, squares in rings.items():
        n = lines.get(eid)
        label = clues[n - 1].get("label") if type(n) is int and 0 < n <= len(clues) else None
        if not re.fullmatch(r"[A-Z]", str(label or "")):
            return {}, [f"{eid}: its middle square takes the letter that labels its clue, and no such clue line is given"]
        out[clockwise(squares, rule_of(puzzle))[-1]] = label
    used = [lines[eid] for eid in rings]
    return (out, []) if len(set(used)) == len(used) else ({}, ["startHidden.centreIs: one clue line is given for two lights"])


#: "odd-numbered entries can be clockwise or anticlockwise around the number ...; even-numbered entries are jumbled" (Listener 3628).
EVEN_JUMBLED = re.compile(r"\beven-numbered\s+entries\s+are\s+jumbled\b", re.I)
#: The same page's two clues a number: "in each pair of clues, two or more letters from the end of the first answer, together with two
#: or more letters from the beginning of the second, form an \"irrational woman\" to be discarded" (`joinLoses`).
JOIN_LOSES = re.compile(r"\btwo\s+or\s+more\s+letters\s+from\s+the\s+end\s+of\s+the\s+first\s+answer,?\s+together\s+with\s+two\s+or\s+more\s+"
                        r"letters\s+from\s+the\s+beginning\s+of\s+the\s+second\b[^.]*\bdiscarded\b", re.I)


def joined(first, second, size, loses):
    """Every word of `size` letters that `first` and `second` make run together, `loses` or more letters left off the end of the one
    and as many or more, maybe not the same number, off the start of the other."""
    return {first[:k] + second[len(second) - size + k:] for k in range(max(0, size - len(second) + loses), min(size, len(first) - loses) + 1)}


def jumble(rings, words, laid, given):
    """`laid` ({id: its squares in order}) with the lights of `rings` it lacks, whose letters stand in no order: each takes what `laid`
    puts in its squares, what is `given` there, and the one letter left where no other light goes. None where the letters do not agree, or more than one
    kind of letter is left for several squares, which nothing places."""
    at = {**given, **{spot: ch for eid, squares in laid.items() for spot, ch in zip(squares, words[eid])}}
    out = dict(laid)
    for eid in rings:
        if eid in laid:
            continue
        bare_squares = [spot for spot in rings[eid] if spot not in at]
        left = Counter(words[eid]) - Counter(at[spot] for spot in rings[eid] if spot in at)
        if sum(left.values()) != len(bare_squares) or len(left) > 1 < len(bare_squares):
            return None
        at.update(zip(bare_squares, left.elements()))
        spare, out[eid] = list(rings[eid]), []
        for ch in words[eid]:
            out[eid].append(next(spot for spot in spare if at[spot] == ch))
            spare.remove(out[eid][-1])
    return out


def turn(puzzle, words, lines=None, printed=None):
    """Put each light's `cells` in the order its answer in `words` ({entry id: letters}) is read, and return []; or
    change nothing and return why they cannot be. The words may answer an unclued light too ("1-unclued": what the
    perimeter or the numbered squares read), which then settles the lights that fit more than one way. `lines`: each
    light's clue line, where the clue's label is its middle letter. `printed`: {square: the letter its solution prints there}."""
    rings = {entry_id(e): room(puzzle, e, words.get(entry_id(e)) or "") for e in puzzle["entries"]}
    if short := [eid for eid, squares in rings.items() if len(words.get(eid) or "") != len(squares)]:
        return [f"{', '.join(short)}: no answer of the light's length, and only the whole fill tells where each light starts"]
    rule, given = rule_of(puzzle), dict(printed or {})
    if "centreIn" in rule and (held := sum(centred(squares, rule) for squares in rings.values())) != rule["centreIn"]:
        return [f"{held} answers take the square their number is printed in, and the preamble says {rule['centreIn']} do"]
    if "centreIs" in rule:
        labels, why = labelled(puzzle, rings, lines or {})
        if why:
            return why
        given |= labels
    for uid, light in groups.unclued(puzzle):
        for at, ch in zip(groups.cells(light), words.get(uid) or light.get("solution") or ""):
            if given.setdefault(at, ch) != ch:
                return [f"{uid}: puts {ch} in square {at}, where another unclued light has {given[at]}"]
    mixed = {eid: squares for eid, squares in rings.items() if eid in rule.get("jumbled", ())}
    found = placings({eid: squares for eid, squares in rings.items() if eid not in mixed}, words, rule, given,
                     [*((squares, bare(text)) for _, squares, text in spelt(puzzle)), *((squares, words[eid]) for eid, squares in mixed.items())],
                     one_of(puzzle))
    found = [whole for laid in found if (whole := jumble(rings, words, laid, given))] if mixed else found
    if len(found) != 1:
        return ["no way of turning the lights round their numbers agrees at every crossing" if not found
                else "the answers fit round their numbers in more ways than one, and not with the same letters in every "
                     "square. Where the preamble says what the perimeter or the numbered squares read, give that as the "
                     "answer of its unclued light (\"1-unclued\"); a puzzle with none listed needs one filed"]
    for e in puzzle["entries"]:
        set_cells(e, found[0][entry_id(e)])
    return []


#: A list headed by the circles its answers go round, and the words that say how circles are counted and that the answers meet end to end.
CIRCLES_HEAD = re.compile(r"^(?:CIRCLES?|RINGS?) (\d+(?:/\d+)*)$", re.I)
OUTWARDS = re.compile(r"\bfrom the (?:sun|centre|middle) outwards\b", re.I)
NO_OVERLAP = re.compile(r"\bContents of (?:the )?(?:circles|rings) never overlap\b", re.I)


def worded(puzzle):
    """({clue line, from 1}, [its rings' squares]): the lines of a list headed by the circles that hold their answers ("CIRCLES
    4/6"), on a round board whose preamble counts the circles outwards and says their contents never overlap (Listener 2746).
    Each such ring is an unclued light; (set(), []) on any other page."""
    board, said, lines, at = puzzle.get("board") or {}, puzzle.get("preamble") or "", {}, None
    wide, cols = board.get("rings") or [], (puzzle.get("dimensions") or {}).get("cols") or 0
    if board.get("shape") != "round" or not OUTWARDS.search(said) or not NO_OVERLAP.search(said):
        return set(), []
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        at = item.get("heading") or at
        if head := CIRCLES_HEAD.match(at or ""):
            lines.setdefault(head[1], set()).add(k)
    if len(lines) != 1:
        return set(), []
    (head, mine), = lines.items()
    numbers = [int(n) for n in head.split("/")]
    if not all(1 <= n <= len(wide) for n in numbers):
        return set(), []
    rings = [[(x, len(wide) - n) for x in ring_squares(board, cols, len(wide) - n)] for n in numbers]
    unclued = [groups.cells(light) for light in puzzle.get("unclued") or []]
    return (mine, rings) if all(ring in unclued for ring in rings) else (set(), [])


def go_round(rings, words):
    """Whether `words`, each used once, stand end to end clockwise round the closed `rings` of letters, from a square of
    each that the page leaves to the solver, and fill every one."""
    if not rings:
        return not words
    ring = rings[0]

    def laid(rest, left):
        if not rest:
            return go_round(rings[1:], left)
        return any(rest.startswith(w) and laid(rest[len(w):], left[:i] + left[i + 1:]) for i, w in enumerate(left) if w)
    return any(laid(ring[at:] + ring[:at], words) for at in range(len(ring)))


def worded_faults(puzzle):
    """Why the answers of `worded` lines are not what their rings hold, once both are known."""
    lines, rings = worded(puzzle)
    held = {tuple(groups.cells(light)): light.get("solution") for light in puzzle.get("unclued") or []}
    words = [puzzle["offGrid"][k - 1].get("solution") for k in sorted(lines)]
    runs = [held.get(tuple(ring)) for ring in rings]
    if not lines or not all(words) or not all(runs) or go_round(runs, words):
        return []
    return [f"lines {min(lines)} to {max(lines)}: their answers end to end do not go round the circles their heading names"]
