"""The lights of a `startHidden` puzzle (docs/PUZZLE_FORMAT.md): each fills the eight squares round the square its number
is printed in, one way or the other from a square the solver finds. An unsolved light's `cells` go clockwise from the
top left; once every answer is known only one way of turning them agrees at every crossing (`turn`)."""
from collections import defaultdict

import groups
from groups import entry_id

#: The squares round (0, 0), clockwise from the top left.
ROUND = [(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]


def ring(x, y):
    """The eight squares round (x, y), clockwise from the top left."""
    return [(x + dx, y + dy) for dx, dy in ROUND]


def ways(squares):
    """Every order a closed ring of squares is read in: from each square, clockwise and anticlockwise."""
    return [way[i:] + way[:i] for way in (squares, squares[::-1]) for i in range(len(squares))]


def light_faults(puzzle, e, name):
    """What is wrong with the squares of light `e`, whose printed number is `name`."""
    at = [(x, y) for y, row in enumerate(puzzle["squareLabels"]) for x, n in enumerate(row) if n == name]
    if len(at) != 1:
        return [f"{name!r} is printed in {len(at)} squares, not one"]
    whole, squares = ring(*at[0]), groups.cells(e)
    if squares not in ways(whole):
        return [f"its cells do not go once round the square {name!r} is printed in"]
    if not e.get("solution") and squares != whole:
        return ["an unsolved light's cells go clockwise from the top left: nobody has found where it starts"]
    return []


def placings(rings, words):
    """Up to two ways of laying each word round its ring so that every crossing agrees: {id: its squares in order}."""
    found, letters = [], {}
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
        for way in ways(rings[eid]):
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
    found = placings(rings, words)
    if len(found) != 1:
        return ["no way of turning the lights round their numbers agrees at every crossing" if not found
                else "the answers fit round their numbers in more ways than one"]
    for e in puzzle["entries"]:
        e["cells"] = [{"x": x, "y": y} for x, y in found[0][entry_id(e)]]
        e["position"] = dict(e["cells"][0])
    return []
