#!/usr/bin/env python3
"""An open grid whose lettered clues fill the 3 x 3 block about their letter in any order, beside numbered ones that wind from
number to number (openGrid `centred`, Listener 3368). The letters are made up: a set of letters is held to its block, a winding
line to its squares, and all of them to one another."""
import copy
import random

import _path  # puts tools/ on sys.path
import groups
import open_grid
import solve_packet
from _check import want_got_args as check, fails

SIZE = 11
rng = random.Random(3)
GRID = [[rng.choice("AAEEEIIOOUBCDGHLMNNPRRSSTTVWY") for _ in range(SIZE)] for _ in range(SIZE)]
# Letters a to y at the odd columns of the odd rows; 1 to 6 wind along the even rows, right and left in turn, each on to the
# square under its last; 7, which no clue has, is where 6 ends.
NAMES = [["" for _ in range(SIZE)] for _ in range(SIZE)]
WORDS, PATHS = {}, {}
for n, (y, x) in enumerate((y, x) for y in range(1, SIZE, 2) for x in range(1, SIZE, 2)):
    NAMES[y][x] = chr(ord("a") + n)
    WORDS[NAMES[y][x]] = "".join(sorted(GRID[v][u] for u, v in open_grid.about((x, y))))
for n in range(1, 7):
    y = 2 * (n - 1)
    row = [(x, y) for x in range(SIZE)][::1 if n % 2 else -1]
    PATHS[str(n)] = row + ([(row[-1][0], y + 1)] if n < 6 else [])
    WORDS[str(n)] = "".join(GRID[v][u] for u, v in PATHS[str(n)])
    NAMES[y][row[0][0]] = str(n)
NAMES[10][0] = "7"


def refusals(words=WORDS, names=NAMES, grid=GRID):
    page = {"id": "x-1", "preamble": "Made up.", "dimensions": {"cols": SIZE, "rows": SIZE}, "lightPaths": "line",
            "openGrid": {"way": "centred"}, "looseClues": True, "squareLabels": names, "entries": open_grid.row_entries(["." * SIZE] * SIZE),
            "offGrid": [{"label": k, "clue": {"text": "A clue"}, "solution": w} for k, w in words.items()]}
    for e, row in zip(page["entries"], grid or [[]] * SIZE):
        e["solution"] = "".join(row) or None
    return open_grid.faults(page)


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in why for why in got) or got)


def renamed(x, y, name):
    names = copy.deepcopy(NAMES)
    names[y][x] = name
    return names


check("blocks and winding lines that agree everywhere prove themselves", [], refusals())
check("the letters of a block in another order are the same answer", [], refusals({**WORDS, "a": WORDS["a"][::-1]}))
other = next(ch for ch in "QXZ" if ch not in WORDS["h"])
refused("one letter of a block's answer wrong", refusals({**WORDS, "h": other + WORDS["h"][1:]}), "is not the nine letters of the block about h")
refused("a letter short", refusals({**WORDS, "h": WORDS["h"][1:]}), "is not the nine letters of the block about h")
refused("a winding line that stops short of the next number", refusals({**WORDS, "2": WORDS["2"][:-2]}), "2 " + WORDS["2"][:-2] + " does not go from its number")
over = "".join(GRID[y][x] for x, y in [(0, 0), (1, 1), (2, 2), (3, 3), (4, 2), (5, 1), (6, 0), (7, 1), (8, 2), (9, 1)])
refused("one that crosses a lettered square", refusals({**WORDS, "1": over}), f"1 {over} does not go from its number")
wrong = [list(row) for row in GRID]
wrong[5][5] = "Q"
refused("a square that its block has not", refusals(grid=wrong), "is not the nine letters of the block about m")
alone = {k: w for k, w in WORDS.items() if not k.isdigit()}
refused("the blocks alone, whose letters could lie anyhow", refusals(alone, [[n if not n.isdigit() else "" for n in row] for row in NAMES]), "too few to prove a fill")
check("an unsolved page passes", [], refusals({k: None for k in WORDS}, grid=None))
refused("a number with none after it", refusals({k: None for k in WORDS}, renamed(0, 10, ""), None), "no number after 6 is printed")
edge = renamed(0, 5, "z")
refused("a letter at the edge", refusals({**{k: None for k in WORDS}, "z": None}, edge, None), "the block about z is not all in the grid")

page = {"id": "x-1", "openGrid": {"way": "centred"}, "looseClues": True, "squareLabels": NAMES, "entries": [], "offGrid": [{"label": "a", "clue": {"text": "A clue"}}]}
said = " ".join(solve_packet.line_lines(page))
check("the solver is told how the answers lie", (True, True), ("in any order" in said, "No path is asked for" in said))
check("a line is still named by its place in the list", ["1-offgrid"], [cid for cid, _ in groups.off_grid(page)])

if fails:
    raise SystemExit(len(fails))
print("all centred-block checks passed")
