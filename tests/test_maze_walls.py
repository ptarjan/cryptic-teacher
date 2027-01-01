#!/usr/bin/env python3
"""A maze the solver completes (`mazeWalls`), and the signs its preamble has in two squares, on Listener 3596: the printed walls leave
one path, and one wall more or fewer, or one letter changed, is refused."""
import copy
import json
import sys

import _path  # puts tools/ on sys.path
import maze_walls
import named_signs
import puzzle_paths
from _check import fails
from _check import want_got_args as check
from groups import cells

PAGE = json.loads(puzzle_paths.find("listener-3596").read_text(encoding="utf-8"))
WALLS = PAGE["mazeWalls"]
HEARTS = [(5, 7), (6, 7)]


def put(rows, x, y, ch):
    return [row[:x] + ch + row[x + 1:] if at == y else row for at, row in enumerate(rows)]


def refused(what, want, walls):
    check(what, True, want in (maze_walls.walls_fault(PAGE, walls) or ""))


def told(what, want, change):
    puzzle = copy.deepcopy(PAGE)
    change(puzzle)
    check(what, True, any(want in why for why in maze_walls.faults(puzzle)))


check("the printed walls are one maze", [], maze_walls.faults(PAGE))
check("a page without the key is none of these", [], maze_walls.faults({k: v for k, v in PAGE.items() if k != "mazeWalls"}))
LIT = [(x, y) for y, row in enumerate(WALLS) for x, ch in enumerate(row) if PAGE["blank"][y][x] == "."]
# every wall taken off, and every wall put in, one at a time; the sides of the blank square are no part of the path
for had, left in (("r", "."), ("b", "."), ("+", "r"), ("+", "b")):
    missed = [(x, y) for x, y in LIT if WALLS[y][x] == had and maze_walls.walls_fault(PAGE, put(WALLS, x, y, left)) is None]
    check(f"no wall {had} can go to {left}", [], missed)
BESIDE = {(11, 9), (10, 10)}     # whose side to the blank square may be open or shut
for had, more in ((".", "r"), (".", "b"), ("r", "+"), ("b", "+")):
    missed = [(x, y) for x, y in LIT if WALLS[y][x] == had and (x, y) not in BESIDE and maze_walls.walls_fault(PAGE, put(WALLS, x, y, more)) is None]
    check(f"no side {had} can be {more}", [], missed)
refused("the puzzle's own walls are not the whole maze", "the maze is one path", PAGE["bars"])
refused("no walls read", "are not 12 rows", None)
told("a preamble with no maze", "does not have the solver", lambda p: p.update(preamble="Solvers must admire the maze."))
told("an unsolved page", "has none", lambda p: p["solutions"].update(origin="unsolved"))

GRID = [["#"] * 12 for _ in range(12)]
for e in PAGE["entries"] + PAGE["unclued"]:
    for (x, y), ch in zip([(c["x"], c["y"]) for c in e["cells"]], e["solution"]):
        GRID[y][x] = ch
FILED = ["".join(row) for row in GRID]
SIGNED = put(put(put(FILED, 5, 7, "*"), 6, 7, "*"), 11, 10, "*")


# before the print is filed, the file holds the answers its clues were solved to
MODEL = {**PAGE, "solutions": {**PAGE["solutions"], "origin": "model"}}


def settled(rows):
    out, why = named_signs.settled(MODEL, {"one": [{"grid": rows}]})
    return out and out["one"][0]["grid"], why


check("the preamble names the two squares", HEARTS, named_signs.squares(PAGE))
check("each sign is the letter its answers cross in", (FILED, None), settled(SIGNED))
check("a grid with no sign is as it was", (FILED, None), settled(FILED))
check("a sign in another square is refused", True, "the preamble names" in settled(put(SIGNED, 0, 0, "*"))[1])
check("one sign alone is refused", True, "the preamble names" in settled(put(SIGNED, 5, 7, "H"))[1])
for name in ("DASHEKI", "CHANOYU", "HIGHLONE", "DROICHY"):
    run = next(cells(e) for e in PAGE["entries"] if e["solution"] == name)
    x, y = next(sq for sq in run if sq not in HEARTS)
    check(f"an altered letter in {name} leaves the sign unread", True, bool(settled(put(SIGNED, x, y, "Q"))[1]))

sys.exit(1 if fails else 0)
