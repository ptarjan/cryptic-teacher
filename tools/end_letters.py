"""A diagram whose squares print letters, and whose clue table gives each light "by the reference letter of its first and last digits
respectively" (Listener 1328, "Queen's Moves", where lights run along a row, a column or a diagonal, either way).

A clue line is "[B] d — c F (6, 1)": the light's own name, the letters of its two ends, and the value. The ends are in the table
the solver works from, so they stay in the clue as printed. The light is every square between them, in a straight line. A wrong page is
refused: each letter stands in one square, no two clues have one light, the lights cover the diagram, and where the preamble
counts the digits of a light each has that many."""
import re

import groups
from unclued_counts import number

SAYS = re.compile(r"\bits position being indicated\b[^.]*\bby the reference letter of its first and last (?:digit|letter)s respectively\b")
COUNT = re.compile(r"\bis (?:a number|a word) of (\w+) (?:digit|letter)s\b")
ENDS = re.compile(r"(\S+)\s*[-\u2013\u2014]\s*(\S+)\s+(?=\S)")


def said(preamble):
    """Whether the preamble names each light by the letters of its two ends."""
    return bool(SAYS.search(" ".join((preamble or "").split())))


def between(first, last):
    """The squares from `first` to `last` along a row, a column or a diagonal, or None where they are on none."""
    dx, dy = last[0] - first[0], last[1] - first[1]
    far = max(abs(dx), abs(dy))
    if not far or not (0 in (dx, dy) or abs(dx) == abs(dy)):
        return None
    return [(first[0] + dx // far * i, first[1] + dy // far * i) for i in range(far + 1)]


def laid(labels, lines, preamble):
    """(the entries, None) of the page whose `squareLabels` are `labels` and whose clue lines are `lines`, or (None, why)."""
    at = {}
    for y, row in enumerate(labels):
        for x, name in enumerate(row):
            if name and at.setdefault(name, (x, y)) != (x, y):
                return None, f"the letter {name} stands in two squares"
    counted = COUNT.search(" ".join((preamble or "").split()))
    size = counted and number(counted.group(1))
    entries, runs, names = [], set(), set()
    for n, line in enumerate(lines, 1):
        name, clue = line.get("label"), line.get("clue") or {}
        ends = ENDS.match(clue.get("text") or "")
        if not name or name in names or line.get("heading"):
            return None, f"clue {n} has no name of its own"
        names.add(name)
        if not ends or any(end not in at for end in ends.groups()):
            return None, f"clue {name} does not open with the letters of two squares"
        cells = between(*(at[end] for end in ends.groups()))
        if not cells:
            return None, f"clue {name}: no straight line joins {' and '.join(ends.groups())}"
        if size and len(cells) != size:
            return None, f"clue {name} has {len(cells)} squares and the preamble says {size}"
        if frozenset(cells) in runs:
            return None, f"clue {name} is over the squares of another"
        runs.add(frozenset(cells))
        entry = {"number": n, "direction": "across", "label": name, "position": {"x": cells[0][0], "y": cells[0][1]}, "length": len(cells),
                 "cells": [{"x": x, "y": y} for x, y in cells], "clue": clue, "solution": None}
        if groups.straight(cells) == "across" and cells[0] == min(cells):
            del entry["cells"]  # the plain run
        entries.append(entry)
    if set().union(*runs) != {(x, y) for y, row in enumerate(labels) for x in range(len(row))}:
        return None, "the lights do not cover the diagram"
    return entries, None


def puzzle_of(built, rows, lines, numbers, preamble):
    """(the unsolved puzzle, None) of such a page, or (None, why). `built` is the puzzle of its grid, with the page's date and the rest;
    `rows` its .grid; `numbers` {(row, col): the letter printed there}."""
    if any(set(row) - {"."} for row in rows):
        return None, "the diagram prints a bar or a black square"
    labels = [[str(numbers.get((r, c), "")) for c in range(len(row))] for r, row in enumerate(rows)]
    entries, why = laid(labels, lines, preamble)
    if why:
        return None, why
    return {**{k: v for k, v in built.items() if k not in ("unnumberedRuns", "unclued")}, "lightPaths": "line", "squareLabels": labels,
            "preamble": preamble, "entries": entries}, None


def faults(puzzle):
    """What is wrong with the lights of a puzzle whose preamble names them by the letters of their ends."""
    if not said(puzzle.get("preamble")):
        return []
    entries = puzzle.get("entries") or []
    want, why = laid(puzzle.get("squareLabels") or [], [{"label": e.get("label"), "clue": e.get("clue")} for e in entries], puzzle["preamble"])
    if not why and [groups.cells(e) for e in want] != [groups.cells(e) for e in entries]:
        why = "a light does not run from its first letter to its last"
    return [f"lights named by the letters of their ends: {why}"] if why else []
