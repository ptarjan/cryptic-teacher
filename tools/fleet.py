"""An open page whose solver blacks out a fleet of ships (Listener 1919): blocks a given number of squares long that "do not touch even at
corners", where a clue leads "either to the light or to the name of the ship".

Each clue is labelled with one square, by the letters at the edges ("CN" is column C, row N), and the clues "hit each light and each ship
once". So in the solved page:

- the squares left empty are the fleet the preamble counts: "five 1 x 1 ships, four 2 x 1, ...", each straight, none touching another;
- a clue that leads to a ship's name is `notEntered`, its square is in a ship, and each ship has one;
- any other has its square in a run of two squares or more between the ships that reads its answer, and each run has one.

The print shows no ship's name, so each is worked out from its clue and listed in `solutions.workedOut`.

`stated(puzzle)`: whether the page is one. `lay(puzzle, black, letters, told)`: which clues name ships, or why the answers do not fit.
`faults(puzzle)`: what is wrong with the filed page.
"""
import re
from collections import Counter
from itertools import groupby

from unclued_counts import COUNT, number

UNTOUCHING = re.compile(r"\bblacked[\s-]+out\s+squares\s+in\s+horizontal\s+and\s+vertical\s+blocks\s+which\s+do\s+not\s+touch\s+even\s+at\s+corners\b", re.I)
SHIPS = re.compile(r"\bThere\s+are\s+([^.]*\bships\b[^.]*)\.")
SIZE = re.compile(rf"\b{COUNT}\s+(\d+)\s*[x×]\s*1\b", re.I)
LEADS = re.compile(r"\bclues\s+hit\s+each\s+light\s+and\s+each\s+ship\s+once\s+and\s+lead\s+either\s+to\s+the\s+light\s+or\s+to\s+the\s+name\s+of\s+the\s+ship\b", re.I)


def fleet(puzzle):
    """{squares in a ship: how many ships} as the preamble counts them, or {} where it does not."""
    said = SHIPS.search(puzzle.get("preamble") or "")
    found = SIZE.findall(said[1]) if said else []
    return {int(size): number(many) for many, size in found} if len({size for _, size in found}) == len(found) else {}


def stated(puzzle):
    """Whether `puzzle` is such a page."""
    said = puzzle.get("preamble") or ""
    return puzzle.get("openGrid") == {"way": "either"} and puzzle.get("blocksToAdd") is True and "bars" not in puzzle \
        and bool(UNTOUCHING.search(said) and LEADS.search(said) and fleet(puzzle))


def ships(black):
    """The groups of the squares `black` that touch, at a side or a corner, each a frozenset."""
    left, out = set(black), []
    while left:
        group, edge = set(), {left.pop()}
        while edge:
            x, y = edge.pop()
            group.add((x, y))
            near = {(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)} & left
            left -= near
            edge |= near
        out.append(frozenset(group))
    return out


def runs(puzzle, black):
    """The rows' and the columns' runs of two squares or more between `black`, each a tuple of squares."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lines = [[(x, y) for x in range(cols)] for y in range(rows)] + [[(x, y) for y in range(rows)] for x in range(cols)]
    return [run for line in lines for dark, part in groupby(line, key=black.__contains__) if not dark and len(run := tuple(part)) > 1]


def square(puzzle, label):
    """The square a label names, by its column's letter and then its row's; else None."""
    edges = puzzle.get("edgeLabels") or {}
    tops, lefts = ((edges.get(side) or {}).get("labels") or [] for side in ("top", "left"))
    return (tops.index(label[0]), lefts.index(label[1])) if label and len(label) == 2 and label[0] in tops and label[1] in lefts else None


def lay(puzzle, black, letters, told):
    """({line id of a clue that leads to a ship's name}, None) on a stated() page whose solution leaves the squares `black` empty, holds
    `letters` {square: letter}, and answers its lines `told` {line id: ANSWER}; or (None, why)."""
    afloat, want = ships(black), fleet(puzzle)
    if bent := [ship for ship in afloat if len({x for x, _ in ship}) > 1 and len({y for _, y in ship}) > 1]:
        return None, f"blocks that touch or bend at {sorted(min(bent, key=sorted))}, and the preamble has none"
    if (have := Counter(map(len, afloat))) != Counter(want):
        return None, f"ships of {dict(sorted(have.items()))} squares, and the preamble has {dict(sorted(want.items()))}"
    lights = runs(puzzle, black)
    fits, hit = {}, Counter()
    for k, item in enumerate(puzzle["offGrid"], 1):
        cid, at = f"{k}-offgrid", square(puzzle, item.get("label"))
        if at is None:
            return None, f"{cid}: its label {item.get('label')!r} names no square"
        if at in black:
            hit[next(ship for ship in afloat if at in ship)] += 1
            continue
        fits[cid] = [n for n, run in enumerate(lights) if at in run and "".join(letters.get(sq, "?") for sq in run) == told[cid]]
        if not fits[cid]:
            return None, f"{cid}: {told[cid]} is no light through its square {item['label']}"
    if set(hit) != set(afloat) or max(hit.values()) > 1:
        return None, f"the clues' squares hit {len(hit)} of the {len(afloat)} ships, {sum(hit.values())} times in all, and the preamble has each hit once"
    used = Counter(n for found in fits.values() for n in found)
    if len(fits) != len(lights) or len(used) != len(lights) or any(len(found) > 1 for found in fits.values()):
        return None, f"{len(fits)} clues hit {len(used)} of the {len(lights)} lights, and the preamble has each hit once"
    return {f"{k}-offgrid" for k in range(1, len(puzzle["offGrid"]) + 1)} - set(fits), None


def faults(puzzle):
    """What is wrong with a stated() page: a clue marked as a ship's before it is solved, or a solution the rules above do not fit."""
    if not stated(puzzle):
        return []
    items = list(enumerate(puzzle.get("offGrid") or (), 1))
    marked = {f"{k}-offgrid" for k, item in items if item.get("notEntered")}
    if not all(one.get("solution") for one in (*puzzle["entries"], *(item for _, item in items))):
        return ["which clues lead to ships is for the solver to find, and lines are notEntered before the page is solved"] if marked else []
    black = {(s["x"], s["y"]) for s in puzzle.get("fullSquares") or () if s.get("empty")}
    letters = {}
    for e in puzzle["entries"]:     # the whole rows, whose answers pass over the squares left empty
        row = [(e["position"]["x"] + k, e["position"]["y"]) for k in range(e["length"])]
        letters |= dict(zip([sq for sq in row if sq not in black], e["solution"]))
    named, why = lay(puzzle, black, letters, {f"{k}-offgrid": item["solution"] for k, item in items})
    if why:
        return [f"fleet: {why}"]
    return [] if named == marked else [f"fleet: the clues whose squares are in ships are {sorted(named)[:5]}, and {sorted(marked)[:5]} are notEntered"]
