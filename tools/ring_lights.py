"""The lights of a `startHidden` puzzle (docs/PUZZLE_FORMAT.md): each runs through the squares about the one its number is
printed in, from a square the solver finds. `true` is the eight squares round the number, or six
on a board of hexagons or triangles, either way; an object says what
else its page does (`squares`, `centre`, `way`). An unsolved light's `cells` go clockwise from the top left, its number's
own square last; once every answer is known only one way of reading them agrees at every crossing (`turn`)."""
import math
from collections import defaultdict

import groups
from groups import entry_id

#: The squares round (0, 0), clockwise from the top left.
ROUND = [(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]
#: The same on a board of hexagons or triangles, whose axes slant (web/app/board.js SIX).
SIX = [(0, -1), (1, -1), (1, 0), (0, 1), (-1, 1), (-1, 0)]
SIX_SIDED = {"hex", "triangle"}


def rule_of(puzzle):
    """What `startHidden` says beyond the plain ring of eight: {} for `true`."""
    said = puzzle.get("startHidden")
    return said if isinstance(said, dict) else {}


def clockwise(squares):
    """`squares` clockwise about their middle from the top left, a square in the middle last."""
    u, v = (sum(axis) / len(squares) for axis in zip(*squares))

    def place(at):
        x, y = at[0] - u, at[1] - v
        return (x, y) == (0, 0), (math.atan2(y, x) + 0.75 * math.pi) % (2 * math.pi)
    return sorted(squares, key=place)


def about(puzzle):
    """The squares round (0, 0) on the puzzle's grid."""
    return SIX if (puzzle.get("board") or {}).get("shape") in SIX_SIDED else ROUND


def ring(x, y, rule=None, steps_round=ROUND):
    """The squares of the light round a number printed at (x, y), clockwise from the top left, that square last."""
    rule = rule or {}
    taken = [d for d in ROUND if 0 in d] if rule.get("squares") == "compass" else steps_round
    return [(x + dx, y + dy) for dx, dy in taken] + ([(x, y)] if "centre" in rule else [])


def printed_ring(at, rule, steps_round=ROUND):
    """The squares, clockwise, of the light whose number is printed in the squares `at`."""
    return clockwise(at) if rule.get("squares") == "printed" else ring(*at[0], rule, steps_round)


def steps(squares):
    """Every path through all of `squares`, each step to a square beside, above or below."""
    paths = [[at] for at in squares]
    for _ in squares[1:]:
        paths = [[*path, at] for path in paths for at in squares
                 if at not in path and abs(at[0] - path[-1][0]) + abs(at[1] - path[-1][1]) == 1]
    return paths


def ways(squares, rule=None):
    """Every order a light's `squares` may be read in: from each square of the ring, clockwise and, but where `rule` says
    `clockwise`, anticlockwise, the number's own square first or anywhere (`centre`); or by any path of `steps`."""
    rule, squares = rule or {}, clockwise(squares)
    if rule.get("way") == "steps":
        return steps(squares)
    middle, round_it = (squares[-1:], squares[:-1]) if "centre" in rule else ([], squares)
    turns = [round_it] if rule.get("way") == "clockwise" else [round_it, round_it[::-1]]
    found = [way[i:] + way[:i] for way in turns for i in range(len(round_it))]
    places = {None: [0], "first": [0]}.get(rule.get("centre"), range(len(squares)))
    return [way[:k] + middle + way[k:] for way in found for k in places]


def light_faults(puzzle, e, name):
    """What is wrong with the squares of light `e`, whose printed number is `name`."""
    rule = rule_of(puzzle)
    at = [(x, y) for y, row in enumerate(puzzle["squareLabels"]) for x, n in enumerate(row) if n == name]
    if not at or len(at) > 1 and rule.get("squares") != "printed":
        return [f"{name!r} is printed in {len(at)} squares, not one"]
    whole, squares = printed_ring(at, rule, about(puzzle)), groups.cells(e)
    if squares == whole and not e.get("solution"):
        return []
    if squares not in ways(whole, rule):
        return [f"its cells do not go once round the square {name!r} is printed in"]
    if not e.get("solution"):
        return ["an unsolved light's cells go clockwise from the top left: nobody has found where it starts"]
    return []


def placings(rings, words, rule=None):
    """Up to two ways of laying each word in its ring so that every crossing agrees: {id: its squares in order}."""
    found, letters = [], {}
    orders = {eid: ways(squares, rule) for eid, squares in rings.items()}
    crosses = defaultdict(set)
    for eid, squares in rings.items():
        for at in squares:
            crosses[at].add(eid)
    # Each light laid touches one laid before it wherever one does, so a wrong turn is met at once.
    order, left = [], dict.fromkeys(rings)
    while left:
        done = set(order)
        nearest = max(left, key=lambda eid: sum(bool(crosses[at] & done) for at in rings[eid]))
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
            if any(letters.get(at, ch) != ch for at, ch in zip(way, words[eid])):
                continue
            new = [at for at in way if at not in letters]
            letters.update(zip(way, words[eid]))
            lay(k + 1, {**chosen, eid: way})
            for at in new:
                del letters[at]
    lay(0, {})
    return found


def turn(puzzle, words):
    """Put each light's `cells` in the order its answer in `words` ({entry id: letters}) is read, and return []; or
    change nothing and return why they cannot be."""
    rings = {entry_id(e): groups.cells(e) for e in puzzle["entries"]}
    if short := [eid for eid, squares in rings.items() if len(words.get(eid) or "") != len(squares)]:
        return [f"{', '.join(short)}: no answer of the light's length, and only the whole fill tells where each light starts"]
    found = placings(rings, words, rule_of(puzzle))
    if len(found) != 1:
        return ["no way of turning the lights round their numbers agrees at every crossing" if not found
                else "the answers fit round their numbers in more ways than one"]
    for e in puzzle["entries"]:
        e["cells"] = [{"x": x, "y": y} for x, y in found[0][entry_id(e)]]
        e["position"] = dict(e["cells"][0])
    return []
