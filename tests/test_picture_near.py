#!/usr/bin/env python3
"""PICTURE_NEAR: a grid picture refused as no crossword's ("the lights are not one connected patch") is evidence, not discarded.

trove_grid.read_grid(refused=) hands over the measured cells it turned away; ftp.rebuild_picture finds the one grid the clue list's
numbers and counts allow that those cells disagree with least. Pure functions on a built puzzle, no OCR.

Run directly: python3 tests/test_picture_near.py
"""
import _path  # puts tools/ on sys.path
import inspect
import sys

import _solved
import file_trove_puzzles as ftp
import reconstruct_grid as R
import trove_grid
from fetch_puzzle import read_puzzle_file, resolve_puzzle

# Its answers are kept between CI runs (tests/_solved.py): the picture of nothing but blocks is a search to its end.
ftp.rebuild_picture = _solved.keeping(ftp, "rebuild_picture")
fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (f" {detail}" if detail and not ok else ""))
    if not ok:
        fails.append(name)


puz = read_puzzle_file(resolve_puzzle("cyclops-278"))
want = R.grid_of(puz)
side = len(want)
parsed = {"across": [], "down": []}
for e in sorted(puz["entries"], key=lambda e: e["number"]):
    parsed[e["direction"]].append({"tokens": [{e["number"]}], "text": "", "see": None, "enums": {str(e["length"])}})

check("a refused picture is named by its reason",
      ftp.refused_picture("the lights are not one connected patch")
      and ftp.refused_picture("the light at r3c4 has no neighbouring light")
      and not ftp.refused_picture("too few neighbouring white cells to measure the lattice")
      and not ftp.refused_picture(None))

# Light cells misread as blocks (a numeral's ink), the pattern then no crossword's.
flipped = [list(r) for r in want]
lights = [(y, x) for y in range(side) for x in range(side) if flipped[y][x] == "."]
for y, x in lights[::9][:6]:
    flipped[y][x] = "#"
picture = tuple("".join(r) for r in flipped)
grid, why = ftp.rebuild_picture(parsed, [picture])
check("the clue list picks the grid under a noisy picture", grid is not None and tuple(grid) == want, str(why))

# A picture of nothing but blocks is near no grid the list allows.
blocks = tuple("#" * side for _ in range(side))
check("a picture that says nothing files nothing", ftp.rebuild_picture(parsed, [blocks])[0] is None)
check("no picture, no grid", ftp.rebuild_picture(parsed, [])[0] is None)
check("read_grid takes refused", "refused" in inspect.signature(trove_grid.read_grid).parameters)

# DETACHED_PICTURE: a symmetric picture whose blocks wall off part of the lights, every light clued (the 1946-09-26 Times grid).
walled = ("..........#.###", ".#.#.#.#.......", "..........#.#.#", ".#.#.#.#.......", "..........#.#.#", ".#.#.#.#.......",
          "#.#.#.....#.#.#", ".....#####.....", "#.#.#.....#.#.#", ".......#.#.#.#.", "#.#.#..........", ".......#.#.#.#.",
          "#.#.#..........", ".......#.#.#.#.", "###.#..........")
lit = R.light_cells(walled)
walled_clues = {"across": [], "down": []}
for (number, way), cells in sorted(lit.items()):
    walled_clues[way].append({"tokens": [{number}], "text": "", "see": None, "enums": {str(len(cells))}})
check("the walled picture breaks only connectivity", R.conventions_broken(walled) == ftp.DETACHED)
check("a walled picture every clue lies on is the grid", ftp.detached_picture(walled_clues, walled) == walled)
short = {w: [dict(c, enums={str(int(next(iter(c["enums"]))) + 1)}) if i == 3 and w == "across" else c
             for i, c in enumerate(cs)] for w, cs in walled_clues.items()}
check("a count the picture refuses leaves it unfiled", ftp.detached_picture(short, walled) is None)
check("a clue list missing a light's clue leaves it unfiled", ftp.detached_picture(
    {"across": walled_clues["across"][:-3], "down": walled_clues["down"]}, walled) is None)
check("a connected picture is not this rule's", ftp.detached_picture(parsed, want) is None)

sys.exit(1 if fails else 0)
