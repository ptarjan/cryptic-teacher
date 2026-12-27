"""Cyclops jumbos with a preamble: unclued lights, shaded words and a perimeter ring.

Two kinds of Cyclops puzzle print a caption the clue list does not carry
(tools/data/cyclops_jumbos.json holds each caption, read off the page image
and checked against the issue's archive.org OCR text):

  "unclued": lights the preamble says have no clue (No 199's
      1/29/40/78/58/60, "See Preamble"). They stay entries, because the
      numbering is read off the entries' grid; the caption's list of counts is
      the head's enumeration, in place of the one the lights' lengths invent.
  "ring": the outer ring of squares, an unclued light running clockwise from
      the top left square (Nos 205, 226, 277). The scan's grid prints the
      ring's four edges as lights the clue list never numbers, so
      ring_masked() turns every ring square no clued light crosses black
      before the grid is matched to the clue list. "keep" names the edges
      that are clued (No 205's top row is 1 across, "see preamble").
  "shaded": across lights of unclued words, [x, y, length] each, which the
      print neither numbers nor lists (No 251). The squares no down light
      crosses are turned black for matching the grid to the clue list, and
      each light is filed whole in `unclued`, with "shadedAnswers", the words
      the next issue's printed solution gives them, in the same order.

Where neither the captures nor a scan holds the caption or the diagram,
"preambleReport" and "preambleGrants" (docs/PUZZLE_FORMAT.md) stand for
"preamble", and "grid" for the scan's grid: the one grid the clue numbers and a
solver's blog answers make, with "gridFrom" saying how (No 459, whose ring
letters the blog quotes; the page is `gridOrigin: reconstructed`).
"""

import json
from pathlib import Path

DATA = Path(__file__).parent / "data" / "cyclops_jumbos.json"


def config(num):
    """The jumbo's caption data for Cyclops `num`, or None."""
    return json.loads(DATA.read_text()).get(str(num))


def ring_cells(size):
    """The ring's squares clockwise from the top left, (x, y)."""
    last = size - 1
    return ([(x, 0) for x in range(size)] + [(last, y) for y in range(1, size)]
            + [(x, last) for x in range(last - 1, -1, -1)] + [(0, y) for y in range(last - 1, 0, -1)])


def ring_masked(grid, keep=()):
    """`grid` with each ring square black unless a light crosses it at right
    angles to its edge, or it lies on an edge in `keep` ("top", "bottom",
    "left", "right")."""
    size = len(grid)
    last = size - 1
    rows = [list(r) for r in grid]
    white = lambda x, y: 0 <= x < size and 0 <= y < size and grid[y][x] == "."
    kept = set()
    for edge, cells in (("top", [(x, 0) for x in range(size)]), ("bottom", [(x, last) for x in range(size)]),
                        ("left", [(0, y) for y in range(size)]), ("right", [(last, y) for y in range(size)])):
        if edge in keep:
            kept.update(cells)
    for x, y in ring_cells(size):
        if (x, y) in kept or not white(x, y):
            continue
        if y in (0, last) and x not in (0, last):
            crossed = white(x, 1 if y == 0 else last - 1)
        elif x in (0, last) and y not in (0, last):
            crossed = white(1 if x == 0 else last - 1, y)
        else:
            crossed = False
        if not crossed:
            rows[y][x] = "#"
    return ["".join(r) for r in rows]


def shaded_masked(grid, runs):
    """(`grid` with each square of the `runs` no down light crosses turned
    black, None), or (None, why) when a run is not a whole across light."""
    size = len(grid)
    white = lambda x, y: 0 <= x < size and 0 <= y < size and grid[y][x] == "."
    rows = [list(r) for r in grid]
    for x, y, length in runs:
        cells = range(x, x + length)
        if white(x - 1, y) or white(x + length, y) or not all(white(c, y) for c in cells):
            return None, f"the shaded word at ({x}, {y}) is not a {length}-square across light of the scan's grid"
        for c in cells:
            if not white(c, y - 1) and not white(c, y + 1):
                rows[y][c] = "#"
    return ["".join(r) for r in rows], None


def apply(puzzle, cfg):
    """Carry the preamble into `puzzle`, make its unclued light(s), or return
    (None, why)."""
    for key in ("preamble", "preambleReport", "preambleGrants"):
        if key in cfg:
            puzzle[key] = cfg[key]
    unclued = []
    if "ring" in cfg:
        d = puzzle["dimensions"]
        ring = [{"x": x, "y": y} for x, y in ring_cells(d["cols"])]
        light = {"cells": ring}
        enum = cfg["ring"].get("enumeration")
        if enum:
            if sum(int(n) for n in enum.split(",")) != len(ring):
                return None, f"the ring's counts {enum} do not make its {len(ring)} squares"
            light["enumeration"] = enum
        unclued.append(light)
    words = cfg.get("shadedAnswers")
    for n, (x, y, length) in enumerate(cfg.get("shaded", ())):
        light = {"cells": [{"x": x + i, "y": y} for i in range(length)]}
        if words:
            if len(words[n]) != length:
                return None, f"the shaded answer {words[n]} does not make its {length} squares"
            light["solution"] = words[n]
        unclued.append(light)
    if unclued:
        puzzle["unclued"] = unclued
    return puzzle, None
