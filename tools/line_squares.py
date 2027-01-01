"""Clue lines that say which squares their answer fills (`offGrid` `cells`), squares that make no light of their own.

Listener 3197 prints A to N in the squares of one row, and each lettered clue's answer goes, jumbled, down the seven squares
round its letter, over the lights that cross them (`jumbled`). Listener 3179 letters some squares of a diagram with no bars, and
"b) ... (3)" under Across is three squares from b, wherever the row's other clues start.

The page says the squares, so they are worked out once, where the page is filed (`along`), and tools/puzzle_integrity.py holds
each line to them (`faults`)."""
import re
from collections import Counter

import enumeration
import groups
import nets
import numbered_squares

#: The preamble's words for an answer whose letters are not in their order in the squares.
JUMBLED = re.compile(r"\bjumbled\b", re.IGNORECASE)
#: The same of an answer that is a light's letters and one more, in the cell that light goes round ("contains all the (mixed) letters of
#: a five-letter word ... plus one extra letter", Listener 1757).
MIXED = re.compile(r"\bmixed\b[^.]*\bextra\s+letter\b", re.IGNORECASE)
#: What a line that has squares of its own cannot say too: each is another place for its answer, or none.
APART = ("lights", "among", "spread", "answers", "notEntered", "noAnswer", "after", "backwards")


def points(cells):
    return [{"x": x, "y": y} for y, x in cells]


def squares(item):
    """[(y, x)] of the line's own squares, in the order they are read."""
    return [(c["y"], c["x"]) for c in item.get("cells") or ()]


def along(start, way, size, before=0):
    """The `size` squares (y, x) of a run `way` that has `before` squares ahead of `start`."""
    y, x = start
    return [(y, x + k) if way == "across" else (y + k, x) for k in range(-before, size - before)]


def printed(puzzle):
    """{(y, x): the words printed in the square}, by the page's own labels and its marks."""
    out = {(y, x): name.split() for y, row in enumerate(puzzle.get("squareLabels") or ()) for x, name in enumerate(row) if name}
    for mark in puzzle.get("marked") or ():
        if mark.get("text"):
            out.setdefault((mark["y"], mark["x"]), []).append(mark["text"])
    return out


def about(puzzle, item):
    """Whether the line's squares are those of the light that goes round its number (`startHidden`), and then the number's own."""
    run, rule = squares(item), puzzle.get("startHidden")
    light = next((e for e in puzzle["entries"] if e.get("label") and e["label"] == item.get("label")), None)
    return (isinstance(rule, dict) and rule.get("squares") == "light" and light is not None and item.get("jumbled") is True
            and item["label"] in printed(puzzle).get(run[-1], ()) and sorted(run[:-1]) == sorted((y, x) for x, y in groups.cells(light)))


def on_a_cube(puzzle, item):
    """Whether the line's squares are the cube of its number, on a page of cubes' nets (nets.CUBES): its top, where the number is, and
    the four squares about it. The word's sixth letter is on the face the page leaves out (`unseen`)."""
    run = squares(item)
    return (len(run) == 5 and item.get("jumbled") is True and item.get("unseen") == 1 and item.get("label") in printed(puzzle).get(run[0], ())
            and {(y - run[0][0], x - run[0][1]) for y, x in run[1:]} == {(0, 1), (0, -1), (1, 0), (-1, 0)}
            and bool(nets.CUBES.search(puzzle.get("preamble") or "")))


def faults(puzzle, items, white, letters):
    """What is wrong with the lines of `items` that have squares of their own: squares that are not a straight run of the grid's
    `white` ones ((x, y)), or that also have a light; a run that is not the line's count, or that does not start at the square with the line's
    letter (`jumbled`: is not centred on it); `jumbled` on a page that does not say so; and an answer that is not in its squares
    (`letters`, {(x, y): letter})."""
    out = []
    for k, item in enumerate(items, 1):
        name = f"clue line {k} [{item.get('label', '')}]"
        if "cells" not in item:
            out += [f"{name}: {key}, but it has no squares of its own" for key in ("jumbled", "unseen") if key in item]
            continue
        run, mixed = squares(item), item.get("jumbled") is True
        if both := [key for key in APART if key in item]:
            out.append(f"{name}: squares of its own beside {', '.join(both)}")
        if any((x, y) not in white for y, x in run):
            out.append(f"{name}: a square of its own is no white square of the grid")
        cube = on_a_cube(puzzle, item)
        listed = numbered_squares.run_of(puzzle.get("preamble"), numbered_squares.places(puzzle), item)   # squares named by the numbers in them
        if listed and listed != run:
            out.append(f"{name}: its squares are not those its numbers name")
        whole = cube or listed == run or len(run) > 1 and about(puzzle, item)
        if "unseen" in item and not cube:
            out.append(f"{name}: unseen, but its squares are no cube of a page that leaves a face of each out")
            continue
        if not whole and (len(run) < 2 or run not in (along(run[0], "across", len(run)), along(run[0], "down", len(run)))):
            out.append(f"{name}: its squares are not one run")
            continue
        count, solution = sum(enumeration.counts(item["clue"].get("enumeration"))), item.get("solution")
        size = len(run) + cube
        if count and count != size or solution and len(solution) != size:
            out.append(f"{name}: {len(run)} squares{' and a face unseen' if cube else ''} for {count or len(solution)} letters")
            continue
        if not whole and (item.get("label") not in printed(puzzle).get(run[len(run) // 2 if mixed else 0], ()) or mixed and not len(run) % 2):
            out.append(f"{name}: its letter is not printed {'in the middle' if mixed else 'at the start'} of its squares")
        if mixed and not cube and not (MIXED if whole else JUMBLED).search(puzzle.get("preamble") or ""):
            out.append(f"{name}: jumbled, but the preamble does not say so")
        held = [letters.get((x, y)) for y, x in run]
        if solution and all(held) and (len(Counter(held) - Counter(solution)) > 0 if cube else sorted(held) != sorted(solution) if mixed else held != list(solution)):
            out.append(f"{name}: solution {solution}, but its squares hold {''.join(held)}")
    return out
