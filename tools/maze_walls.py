"""A barred grid that is a maze the solver completes: `bars` has the walls printed with the puzzle, `mazeWalls` all those of the solution.

Listener 3596: "With the help of the direction arrows, solvers must complete the maze in the manner in which it has been started." The
maze is one way with no branch, so the finished walls prove themselves: every square but those of `blank` is on one path from end to end.
One wall more cuts that path, and one fewer opens a second way. `mazeWalls` is written with the answers, as rows like `bars`."""
import re

import handed_turns
import preamble_grants

KEY = "mazeWalls"
STATED = re.compile(r"\bsolvers\s+must\s+complete\s+the\s+maze\s+in\s+the\s+manner\s+in\s+which\s+it\s+has\s+been\s+started\b", re.I)


def stated(puzzle):
    """Whether the preamble has the solver add the rest of the walls to those its `bars` print."""
    return "bars" in puzzle and "board" not in puzzle and bool(STATED.search(preamble_grants.stated(puzzle)))


def walls_fault(puzzle, walls):
    """Why `walls`, rows like `bars`, are not the finished maze, or None."""
    cols, rows = size = handed_turns.size_of(puzzle)
    if len(walls or ()) != rows or any(len(row) != cols or set(row) - set(".rb+") for row in walls):
        return f"the walls are not {rows} rows of {cols} squares"
    given, drawn = handed_turns.barred(puzzle["bars"]), handed_turns.barred(walls)
    if lost := sorted(given - drawn):
        return f"{len(lost)} walls that the puzzle prints are not in the finished maze: {lost[:3]}"
    if over := sorted(drawn - handed_turns.sides(size)):
        return f"walls on the edge of the grid: {over[:3]}"
    blank = {(x, y) for y, row in enumerate(puzzle.get("blank") or ()) for x, ch in enumerate(row) if ch != "."}
    beside = {(x, y): [] for y in range(rows) for x in range(cols) if (x, y) not in blank}
    for a, b in handed_turns.sides(size) - drawn:
        if a in beside and b in beside:
            beside[a].append(b)
            beside[b].append(a)
    if odd := sorted(sq for sq, near in beside.items() if len(near) not in (1, 2)):
        return f"the maze is one path, and {len(odd)} squares are shut in or a fork in it: {odd[:3]}"
    ends = [sq for sq, near in beside.items() if len(near) == 1]
    if len(ends) != 2:
        return f"the maze is one path, and it has {len(ends)} ends"
    seen, here = set(), ends[0]
    while here:
        seen.add(here)
        here = next((sq for sq in beside[here] if sq not in seen), None)
    if left := sorted(set(beside) - seen):
        return f"the maze is one path, and {len(left)} squares are not on it: {left[:3]}"
    return None


def faults(puzzle):
    """What is wrong with the `mazeWalls` of a puzzle."""
    if KEY not in puzzle:
        return []
    if not stated(puzzle):
        return ["`mazeWalls`, and the preamble does not have the solver complete a maze that `bars` start"]
    if puzzle["solutions"].get("origin") == "unsolved":
        return ["`mazeWalls` are of the solution, so an unsolved page has none"]
    why = walls_fault(puzzle, puzzle[KEY])
    return [f"`mazeWalls`: {why}"] if why else []
