#!/usr/bin/env python3
"""A grid whose answers turn left at each L and right at each R (`openGrid.handed`), on Listener 3633: its answers go in one way on
the printed bars, and one change breaks each check."""
import copy
import json
import sys

import _path  # puts tools/ on sys.path
import handed_turns
import open_grid
import puzzle_paths
from _check import fails
from _check import want_got_args as check
from groups import cells

PAGE = json.loads(puzzle_paths.find("listener-3633").read_text(encoding="utf-8"))
LETTERS = {sq: ch for e in PAGE["entries"] for sq, ch in zip(cells(e), e["solution"])}
TOLD = {str(k): item["solution"] for k, item in enumerate(PAGE["offGrid"])}
RUNS = [[tuple(map(int, at.split(","))) for at in item["path"].split()] for item in PAGE["offGrid"]]


def bars():
    """The bars of the solution: the sides that no answer crosses, as rows."""
    cols, rows = handed_turns.size_of(PAGE)
    shut = handed_turns.sides((cols, rows)) - handed_turns.crossed(RUNS)
    return ["".join(".rb+"[(((x, y), (x + 1, y)) in shut) + 2 * (((x, y), (x, y + 1)) in shut)] for x in range(cols)) for y in range(rows)]


def one(what, want, change):
    puzzle = copy.deepcopy(PAGE)
    change(puzzle)
    check(what, True, any(want in why for why in open_grid.faults(puzzle)))


def swap(puzzle, j, k):
    """Two clues change answers, each with its path."""
    a, b = puzzle["offGrid"][j], puzzle["offGrid"][k]
    for key in ("solution", "path"):
        a[key], b[key] = b[key], a[key]


def straightened(puzzle):
    """The first answer that turns goes straight on."""
    k = next(k for k, run in enumerate(RUNS) if len({x for x, _ in run}) > 1 and len({y for _, y in run}) > 1)
    x, y = RUNS[k][0]
    puzzle["offGrid"][k]["path"] = " ".join(f"{x + n},{y}" for n in range(len(RUNS[k])))


def refused(what, want, answers=None, letters=None, thick=None):
    laid, why = handed_turns.lay(PAGE, letters or LETTERS, answers or TOLD, thick or bars())
    check(what, (None, True), (laid, want in (why or "")))


check("the page's answers follow the rule", [], open_grid.faults(PAGE))
check("the filer lays them as they are filed", ({str(k): item["path"] for k, item in enumerate(PAGE["offGrid"])}, None),
      handed_turns.lay(PAGE, LETTERS, TOLD, bars()))

ALTERED = TOLD["0"][:-1] + ("E" if TOLD["0"][-1] != "E" else "S")
one("an answer of another letter", "does not read along", lambda p: p["offGrid"][0].update(solution=ALTERED))
one("an answer that goes straight on past its L or R", "does not turn left", straightened)
one("two answers out of the clues' order", "usual order of lights", lambda p: swap(p, 0, 1))
one("a preamble with no rule to find", "leaves the rule", lambda p: p.update(preamble="Answers are entered in the grid."))
one("the key beside another", "is alone", lambda p: p["openGrid"].update(solvedBars=1))
one("an answer with no path", "written with the answers", lambda p: p["offGrid"][0].pop("path"))

refused("an altered answer has no place", "goes in at 0 places", {**TOLD, "0": ALTERED})
refused("two answers in each other's clue", "usual order", {**TOLD, "0": TOLD["1"], "1": TOLD["0"]})
refused("an answer left out leaves sides that nothing crosses", "no answer crosses them", {k: v for k, v in TOLD.items() if k != "0"})
refused("an altered letter of the grid", "goes in at 0 places", letters={**LETTERS, RUNS[0][0]: "0"})
refused("no bars, so nothing ends an answer", "places of the printed solution", thick=["." * 12] * 12)
refused("bars of another size", "are not 12 by 12", thick=bars()[1:])

sys.exit(1 if fails else 0)
