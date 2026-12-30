#!/usr/bin/env python3
"""An open grid that marks one whole answer in one square ("the treasure at 55. All of the treasure should be marked with one X",
Listener 3298), under a `markedSquare` grant, and one whose list goes by the numbers its lights would have. The letters are made up."""
import random

import _path  # puts tools/ on sys.path
import groups
import open_grid
import preamble_grants
import solve_packet
from _check import want_got_args as check, fails

SIZE = 6
rng = random.Random(5)
GRID = [[rng.choice("AAEEIOBCDGLMNRST") for _ in range(SIZE)] for _ in range(SIZE)]
ORDER = "Clues are in what would be the numerical order of lights."
SAID = ORDER + " Lights are across or down, except for the treasure at 8. All of the treasure should be marked with one X."
GRANT = [{"grants": ["markedSquare"], "words": "the treasure at 8. All of the treasure should be marked with one X"}]

# A line along every row and down every column, in the order of their squares: numbers 1 to 6 along the top, 7 to 11 down the side.
LINES = [("".join(GRID[y][x] for x, y in run), run) for run in sorted(
    [[(x, y) for x in range(SIZE)] for y in range(SIZE)] + [[(x, y) for y in range(SIZE)] for x in range(SIZE)], key=lambda run: run[0][::-1])]
TREASURE = (GRID[2][0] + "OLDEN", [(0, 2)])
AT = next(k for k, (_, run) in enumerate(LINES) if run[0] == (0, 2)) + 1


def refusals(treasure=TREASURE, preamble=SAID, grants=GRANT, lines=None):
    lines = lines or [*LINES[:AT], *([treasure] if treasure else []), *LINES[AT:]]
    page = {"id": "x-1", "preamble": preamble, "preambleGrants": grants, "dimensions": {"cols": SIZE, "rows": SIZE}, "lightPaths": "line",
            "openGrid": True, "looseClues": True, "squareLabels": [[""] * SIZE] * SIZE, "entries": open_grid.row_entries(["." * SIZE] * SIZE),
            "offGrid": [{"clue": {"text": "A clue"}, "solution": word, "path": " ".join(f"{x},{y}" for x, y in run)} for word, run in lines]}
    for e, row in zip(page["entries"], GRID):
        e["solution"] = "".join(row)
    return open_grid.faults(page) + preamble_grants.problems(page)


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in why for why in got) or got)


check("the marked answer passes at its number", [], refusals())
refused("without the grant it is a line of six letters", refusals(grants=[]), "its path has 1 squares of the grid for the 6 letters")
refused("at another number", refusals((GRID[3][0] + "OLDEN", [(0, 3)])), "the preamble has it at 8")
refused("one that does not begin with the letter there", refusals(("Z" + TREASURE[0][1:], TREASURE[1])), "not its first letter")
refused("none marked", refusals(None), "0 lines have a path of one square")
k = AT + 1
refused("a second one marked", refusals(lines=[*LINES[:AT], TREASURE, (LINES[AT][0], LINES[AT][1][:1]), *LINES[k:]]), "2 lines have a path of one square")
refused("a list out of the order the preamble gives", refusals(lines=[LINES[-1], *LINES[:AT], TREASURE, *LINES[AT:-1]]), "starts before the line above it")
refused("a grant whose words give no number", refusals(grants=[{**GRANT[0], "words": "All of the treasure should be marked with one X"}]), "at which one number")

bare = [[]] * 12
page = {"preamble": ORDER}
check("a list in turn has fewer ways to start", True, open_grid.start_bits(page, bare, 36) < open_grid.start_bits({}, bare, 36) - 20)
check("alphabetical order says nothing of where", False, open_grid.in_turn({"preamble": "Clues are given in alphabetical order of grid entry."}, bare))
check("nor does the order of a list whose numbers are printed", False, open_grid.in_turn(page, [[(0, 0)], []]))

told = {"id": "x-1", "openGrid": True, "looseClues": True, "squareLabels": [[""]], "entries": [], "preambleGrants": GRANT, "offGrid": [{"clue": {"text": "A clue"}}]}
check("the solver is told of it", True, "it has to be number 8" in " ".join(solve_packet.line_lines(told)))
check("and names it by its place", ["1-offgrid"], [cid for cid, _ in groups.off_grid(told)])

if fails:
    raise SystemExit(len(fails))
print("all marked-square checks passed")
