#!/usr/bin/env python3
"""A grid one reader drew, whose perimeter the preamble says is written and no clue is for, is proved by the counts of its other
lights, and a bar wrongly laid anywhere in it is still refused."""
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_typed_pages as ftp
import settled_grid as sg
from _check import fails, plain

# Listener 3518's: the four sides have no number and no clue
ROWS = ["..b...b.b..", "..brr.b....", ".b..rr.....", "....b.r+r+.", "...r.b.bb..", "rr+b.b.rrr.", ".b.b..+....", "rrrr.....b.",
        "....+r..b..", "..b.brr.b..", "..........."]
SAID = "The perimeter, reading anti-clockwise from a point to be located, gives a quotation and its author's name."
END = len(ROWS) - 1


def edged(cells):
    return all(y in (0, END) or x in (0, END) for y, x in cells)


CLUES = {k: ("a clue", str(len(cells))) for k, cells in sg.lights_named(ROWS, {}).items() if not edged(cells)}


def why(rows, texts=(SAID, SAID), clues=CLUES):
    """Why `rows`, one reader's with the counts alone to prove them, are refused, or None."""
    line = {"id": "listener-1", "rows": rows, "method": "counts", "by": "a typing", "evidence": ["typed"], "folder": Path(".")}
    return sg.checked(line, [clues, clues], unsaid=lambda lights, bare, agreed: [] if ftp.perimeter_whole(rows, lights, bare, list(texts), [clues, clues]) else bare)[1]


def flipped(y, x, side):
    """ROWS with the bar right of (`side` "r") or below ("b") one square read the other way."""
    has = {".": set(), "r": {"r"}, "b": {"b"}, "+": {"r", "b"}}
    marks = has[ROWS[y][x]] ^ {side}
    rows = [list(r) for r in ROWS]
    rows[y][x] = next(c for c, m in has.items() if m == marks)
    return ["".join(r) for r in rows]


plain("the right grid is proved", why(ROWS) is None)
passed = [(y, x, side) for y in range(END + 1) for x in range(END + 1) for side in "rb"
          if (x < END if side == "r" else y < END) and why(flipped(y, x, side)) is None]
plain(f"a bar laid wrong, or left out, at any one place is refused: {passed}", not passed)
plain("no word of the perimeter in one reader's preamble, no proof", why(ROWS, (SAID, "Each clue has a misprint.")))
plain("no preamble at all, no proof", why(ROWS, ()))
plain("a light inside with no clue is still refused", why(ROWS, clues={k: v for i, (k, v) in enumerate(CLUES.items()) if i != 5}))
for said in ("Titles of four works appear clockwise in the perimeter.",
             "Starting from the top left-hand corner, three familiar mottos are inscribed clockwise around the grid."):
    plain(f"what is written round the edge is said: {said}", why(ROWS, (said, said)) is None)
plain("numbers set round a grid are no words in it", why(ROWS, ("Clues run clockwise around the grid.",) * 2))
sys.exit(1 if fails else 0)
