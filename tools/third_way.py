"""The third way lights run on a board of hexagons (`board.third`, docs/PUZZLE_FORMAT.md): the page heads a list for it as it does
Across and Down, and one number may start a light each way (book-9034).

An entry has only the directions "across" and "down", so such a light is kept as a cube's through light is (tools/cube.py): `direction`
"down", a `number` of ours after the last printed one, the page's own name as its `label` ("9 Up") and its squares as `cells`.

Squares are (x, y)."""
import re
from collections import Counter

import groups

#: How each way steps on the net of hexagons (ring_lights.SIX): the third goes right along the slant that rises.
STEPS = {"across": (1, 0), "down": (0, 1), "third": (1, -1)}


def called(puzzle):
    """What the page calls its third way ("Up"), or None for a puzzle with two."""
    return (puzzle.get("board") or {}).get("third")


def printed_number(puzzle, entry):
    """The printed number of a light of the third way, or None for any other light."""
    name = called(puzzle)
    m = name and re.fullmatch(rf"(\d{{1,2}}) {re.escape(name)}", entry.get("label") or "")
    return int(m[1]) if m else None


def runs(squares, bars=()):
    """{(way, first square): [square, ...]} of every run of two or more of `squares` each way. `bars`: the pairs of squares, each
    [x, y, u, v], with a thick side between them."""
    shut = {frozenset(((x, y), (u, v))) for x, y, u, v in bars}

    def after(at, step):
        on = (at[0] + step[0], at[1] + step[1])
        return on if on in squares and frozenset((at, on)) not in shut else None
    out = {}
    for way, (dx, dy) in STEPS.items():
        for x, y in squares:
            back = (x - dx, y - dy)
            if back in squares and after(back, (dx, dy)):
                continue
            run = [(x, y)]
            while following := after(run[-1], (dx, dy)):
                run.append(following)
            if len(run) > 1:
                out[way, (x, y)] = run
    return out


def numbers(lights):
    """{first square: number} of the `runs` lights, 1, 2, 3 ... along the rows."""
    starts = sorted({at for _, at in lights}, key=lambda at: at[::-1])
    return {at: n for n, at in enumerate(starts, 1)}


def faults(puzzle):
    """What is wrong with a board of three ways: every run of its open squares is one entry and every entry one run, the printed
    numbers are those of the runs, and a light of the third way is stored and labelled as such."""
    if not called(puzzle):
        return []
    entries = puzzle["entries"]
    lights = runs({at for e in entries for at in groups.cells(e)}, puzzle["board"].get("bars") or ())
    printed = numbers(lights)
    out, seen = [], Counter()
    if {(x, y): name for y, row in enumerate(puzzle["squareLabels"]) for x, name in enumerate(row) if name} != {
            at: str(n) for at, n in printed.items()}:
        out.append("the printed numbers are not 1, 2, 3 ... along the rows on the squares where lights start")
    for e in entries:
        eid, squares, number = groups.entry_id(e), groups.cells(e), printed_number(puzzle, e)
        way = "third" if number else e["direction"]
        seen[way, squares[0]] += 1
        if lights.get((way, squares[0])) != squares:
            out.append(f"{eid}: not a whole light {called(puzzle).lower() if number else way}")
        if number and (e["direction"] != "down" or e["number"] <= len(printed)):
            out.append(f"{eid}: a light {called(puzzle).lower()} is down in the file and numbered after {len(printed)}")
        if printed.get(squares[0]) != (number or e["number"]):
            out.append(f"{eid}: {number or e['number']} is not the number at its first square")
    if left := sorted(printed[at] for way, at in lights if seen[way, at] != 1):
        out.append(f"{len(left)} lights of the grid are not one entry each, the first at {left[0]}")
    return out
