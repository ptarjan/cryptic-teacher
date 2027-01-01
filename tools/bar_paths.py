"""Lights that cross the page's bars (`lightsCrossBars`). Some pages say a light begins in its numbered square and runs the
way its name says for as many squares as its count, whatever bars stand in it: Listener 1688's bars part the words of a chain
round the grid's edges, and its clued lights run on through them. That chain is the page's unclued light: the bars leave one
closed corridor for it, and its words' counts, less the letters they share, fill it."""
import re

import enumeration
import numbered_squares
import word_squares
from unclued_counts import NUMBER_WORDS

#: The preamble's own words for it: "numbered clues are given to words which begin in the correspondingly numbered squares
#: and run horizontally or vertically as indicated (A = across, B = back, D = down, U = up)".
RUN_AS_INDICATED = re.compile(
    r"\bbegin\s+in\s+the\s+correspondingly\s+numbered\s+squares\s+and\s+run\s+horizontally\s+or\s+vertically\s+as\s+indicated\b", re.I)

#: "A continuous chain of thirty-three words is to be entered in the diagram so as to proceed clockwise in the peripheral
#: squares. The last two letters of each word in the chain serve in the diagram as the first two letters of the next word."
CHAIN = re.compile(
    r"\bcontinuous\s+chain\s+of\s+(?P<words>[a-z-]+)\s+words\s+is\s+to\s+be\s+entered\s+in\s+the\s+diagram\s+so\s+as\s+to\s+proceed\s+clockwise\s+in\s+"
    r"the\s+peripheral\s+squares\.\s+The\s+last\s+(?P<shared>[a-z]+)\s+letters\s+of\s+each\s+word\s+in\s+the\s+chain\s+serve\s+in\s+the\s+"
    r"diagram\s+as\s+the\s+first\s+(?P=shared)\s+letters\s+of\s+the\s+next\b", re.I)


def chain_squares(preamble, lines):
    """The squares the chain of a CHAIN preamble fills, by the counts of its clue `lines` (`offGrid`) less the letters each
    word shares with the next, the last with the first (it is continuous); None where the preamble tells of no chain, or not of as many words as there are lines."""
    said = CHAIN.search(preamble or "")
    counts = [sum(enumeration.counts(line["clue"].get("enumeration"))) for line in lines or ()]
    if not said or not all(counts) or NUMBER_WORDS.get(said["words"].lower()) != len(counts):
        return None
    shared = NUMBER_WORDS.get(said["shared"].lower())
    return shared and sum(counts) - shared * len(counts)


def corridor(rows):
    """The one closed corridor the bars of the .grid `rows` leave through every square that is not black, as its (row, column)s
    from the first of the top row, clockwise along that row; None where a square has another way out, or none."""
    high, wide = len(rows), len(rows[0])
    ways = {(y, x): [] for y in range(high) for x in range(wide) if rows[y][x] != "#"}
    for y, x in ways:
        for other, shut in (((y, x + 1), "r+"), ((y + 1, x), "b+")):
            if other in ways and rows[y][x] not in shut:
                ways[y, x].append(other)
                ways[other].append((y, x))
    start = min(ways, default=None)
    if start is None or any(len(out) != 2 for out in ways.values()):
        return None
    run = [start, max(ways[start])]
    while run[-1] != start:
        run.append(next(at for at in ways[run[-1]] if at != run[-2]))
    run = run[:-1]
    if len(run) != len(ways):
        return None
    along = sum((b[1] - a[1]) for a, b in zip(run, [*run[1:], start]) if a[0] == b[0] == 0)  # rightwards along the top row
    return run if along > 0 else [start, *run[:0:-1]]


def chain_light(rows, preamble, lines):
    """(the `unclued` light of the chain a CHAIN preamble tells of, None), or (None, why) where its words do not fill the corridor
    between the bars."""
    run, size = corridor(rows), chain_squares(preamble, lines)
    if not run or len(run) != size:
        return None, f"held: the chain's words fill {size} squares, and the corridor between the bars has {len(run or ())}"
    return {"cells": [{"x": x, "y": y} for y, x in run],
            "note": "The chain, clockwise round the grid from its top left square. It closes on itself, so it has no first word."}, None


def chained(puzzle):
    """Whether the clue lines of a `lightsCrossBars` puzzle are the words of a chain that fills one of its unclued lights."""
    size = "lightsCrossBars" in puzzle and chain_squares(puzzle.get("preamble"), puzzle.get("offGrid"))
    return bool(size) and any(len(light.get("cells") or ()) == size for light in puzzle.get("unclued") or [])


def crossing(rows, lights):
    """Those of `lights` (each its [(row, column)], straight and square by square either way) that a bar of the .grid `rows`
    crosses."""
    def parted(one, other):
        (y, x), (down, right) = min(one, other), max(one, other)
        return rows[y][x] in ("b+" if down > y else "r+")
    return [cells for cells in map(list, lights) if any(parted(*pair) for pair in zip(cells, cells[1:]))]


def faults(puzzle, rows, lights):
    """What is wrong with `lightsCrossBars` of a puzzle whose grid is `rows` and whose entries' squares are `lights`: it is
    true, on lights that follow their own squares, where the preamble says they run so and one does cross a bar."""
    if "lightsCrossBars" not in puzzle:
        return []
    out = [] if puzzle["lightsCrossBars"] is True else ["lightsCrossBars is true or left out"]
    if puzzle.get("lightPaths") != "line":
        out.append("lightsCrossBars goes with lightPaths line")
    if word_squares.said(puzzle.get("preamble")):    # their outlines cut the lights where one overlaps another
        return out + word_squares.faults(puzzle, rows)
    if numbered_squares.said(puzzle.get("preamble")) == "ends":
        return out + numbered_squares.faults(puzzle, rows)
    if not RUN_AS_INDICATED.search(puzzle.get("preamble") or ""):
        out.append("lightsCrossBars, but the preamble does not say that lights run from their numbers as indicated")
    if CHAIN.search(puzzle.get("preamble") or ""):
        run = set(corridor(rows) or ())
        if not chained(puzzle) or not any({(c["y"], c["x"]) for c in light["cells"]} == run for light in puzzle["unclued"]):
            out.append("lightsCrossBars, but the chain the preamble tells of is no unclued light that fills the corridor between the bars")
    return out + ([] if crossing(rows, lights) else ["lightsCrossBars, but no light crosses a bar"])
