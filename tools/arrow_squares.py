"""A page that enters the points of the compass as arrows, with North at the top for the lights across and at the right for those down
(Listener 1114, "Northern Lights").

One arrow is then a letter of the across light and another of the down light: one that points up is N across and W down. So wherever an
arrow is crossed the two answers have different letters there, each the other a quarter turn on, and the square is a full one
(full_squares) that holds both. A pair, NE, SE, SW or NW, may take one arrow or two (the page's own ANSWER is A/N/SW/E/R, and its SWAP
S/W/A/P), so how a light is cut is not the fill's to say: its length and its crossings have to leave one way only (unproved)."""
import re

import preamble_grants
from groups import cells, entry_id

STATED = re.compile(r"\bletters N, S, E, W, or one of the pairs NE, SE, SW, NW\b[^.]*\brepresented by an arrow\b[^.]*\bNorth lying, for the lights "
                    r"across(?: or back)?, at the top\b[^.]*\bdown(?: or up)?, at the right\b", re.I)
#: What the arrow of an across light's letters is in a down one.
TURNED = {"N": "W", "E": "N", "S": "E", "W": "S", "NE": "NW", "SE": "NE", "SW": "SE", "NW": "SW"}
PAIRS = frozenset(name for name in TURNED if len(name) == 2)
#: The most steps `unproved` takes: a grid whose crossings settle its cuts takes about one a light.
MOST = 20_000


def stated(puzzle):
    """Whether the preamble says so."""
    return bool(STATED.search(preamble_grants.stated(puzzle or {})))


def seen(eid, part):
    """What is drawn in a square where the light `eid` has the letters `part`, written as a down light reads it."""
    return part if eid.endswith("-down") else TURNED.get(part, part)


def cuts(answer, n):
    """Every way to put `answer` in `n` squares with a letter, or a pair that is one arrow, in each."""
    if not n:
        return [] if answer else [[]]
    if not n <= len(answer) <= 2 * n:
        return []
    return [[answer[:k], *rest] for k in (1, 2) if k == 1 or answer[:2] in PAIRS for rest in cuts(answer[k:], n - 1)]


def unproved(puzzle, laid_in):
    """Why the squares of a whole fill, {entry id: what it puts in each square}, are not proved, or None: every crossing is one arrow or
    one letter, and the same answers can be cut in no other way that has it so."""
    lights, ways, mine = {entry_id(e): cells(e) for e in puzzle["entries"]}, {}, {}
    for eid, squares in lights.items():
        ways[eid] = cuts("".join(laid_in[eid]), len(squares))
        if list(laid_in[eid]) not in ways[eid]:
            return f"{eid} is cut {'/'.join(laid_in[eid])}, and a square takes one letter or one of the pairs NE, SE, SW, NW"
        for c, part in zip(squares, laid_in[eid]):
            if mine.setdefault(c, (eid, seen(eid, part)))[1] != seen(eid, part):
                other = mine[c][0]
                return (f"cell {c} takes {part} from {eid} and {laid_in[other][lights[other].index(c)]} from {other}, which are not one arrow: "
                        "across N, E, S, W are down W, N, E, S, and NE, SE, SW, NW are NW, NE, SE, SW")
    left, steps = [(frozenset(ways), {})], 0
    while left:
        todo, filled = left.pop()
        steps += 1
        if steps > MOST:
            return f"more than {MOST} ways to cut the answers were tried"
        if not todo:
            if other := sorted(c for c, what in filled.items() if what != mine[c][1]):
                return f"the crossings let the answers be cut in more ways than one, at cells {other}"
            continue
        fits = {eid: [w for w in ways[eid] if all(filled.get(c, seen(eid, p)) == seen(eid, p) for c, p in zip(lights[eid], w))] for eid in todo}
        eid = min(sorted(todo), key=lambda i: len(fits[i]))
        left += [(todo - {eid}, {**filled, **{c: seen(eid, p) for c, p in zip(lights[eid], w)}}) for w in fits[eid]]
    return None


def told(puzzle):
    """What the solver's packet says of it, [] for any other page."""
    return ["An arrow is another letter in each direction: across N, E, S, W are down W, N, E, S, and across NE, SE, SW, NW are down NW, NE, SE, SW. "
            "Give each answer in its own light's letters, cut at its squares where a pair takes one arrow (\"A/SW/E/L/L\"); the squares are worked "
            "out from the answers.", ""] if stated(puzzle) else []
