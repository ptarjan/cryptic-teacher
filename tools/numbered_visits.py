"""Answers entered along a path whose squares, numbered in the order it visits them, make a magic square (Listener 3257, "Inner Circle").

The clues of `offGrid` are lettered, and each letter is printed in the shaded square where its answer starts. The answers go into the shaded
area one after another, each square visited once, and the preamble says that the squares "numbered in the (clue) order they are visited,
from 1-64" form a magic square: rows and columns of one sum, not the diagonals. How the path moves is for the solver to find. The
printed solution shows the numbers, which readers type in a grid's `visits` and the file keeps in `solutions.visits`.

`answers(puzzle, held, rows)` reads the answers off the path and the squares of a printed solution; `faults(puzzle)` holds a filed page to
the same. Both refuse numbers that are not 1 to the last, each once, in rows and columns of one sum. Any one number misread, and any two
changed about, break that.
"""
import re

import full_squares
import groups

VISITED = re.compile(r"\bsquares are numbered in the \(clue\) order they are visited, from 1\W(\d+), they form a \W?magic square\b", re.I)


def stated(puzzle):
    """The shaded squares, row by row, of a puzzle whose preamble numbers them as they are visited; None of any other."""
    said = VISITED.search(puzzle.get("preamble") or "")
    if not said:
        return None
    shaded = {(m["x"], m["y"]) for m in puzzle.get("marked") or () if m.get("shaded") is True}
    across, down = sorted({x for x, _ in shaded}), sorted({y for _, y in shaded})
    whole = len(across) == len(down) and len(shaded) == len(across) * len(down) == int(said[1])
    return [[(x, y) for x in across] for y in down] if whole else None


def path(squares, rows):
    """(the squares in the order visited, None), or (None, why the numbers in `rows` are not the printed square's)."""
    side = len(squares)
    if [len(row) for row in rows] != [side] * side:
        return None, f"the numbers are not {side} rows of {side}"
    if sorted(n for row in rows for n in row) != list(range(1, side * side + 1)):
        return None, f"the numbers are not 1 to {side * side}, each once"
    want = (side * side + 1) * side // 2
    lines = {f"row {y}": row for y, row in enumerate(rows, 1)} | {f"column {x}": column for x, column in enumerate(zip(*rows), 1)}
    if off := [f"{name} adds up to {sum(line)}" for name, line in lines.items() if sum(line) != want]:
        return None, f"the numbers are no magic square of {want}: {', '.join(off)}"
    at = {n: square for numbers, line in zip(rows, squares) for n, square in zip(numbers, line)}
    return [at[n] for n in sorted(at)], None


def answers(puzzle, held, rows):
    """({clue id: its answer}, None) of the lettered clues of such a page, from `held` {(x, y): what the square holds} and the numbers in
    `rows`; (None, why) where they do not follow; ({}, None) for any other page."""
    squares = stated(puzzle)
    if not squares:
        return {}, None
    if not rows:
        return None, "no two readers typed alike the numbers the printed solution gives the squares in the order they are visited (`visits`)"
    order, why = path(squares, rows)
    if why:
        return None, why
    starts = {m["text"]: order.index((m["x"], m["y"])) for m in puzzle["marked"] if m.get("text") and (m["x"], m["y"]) in order}
    clues = [(cid, str(item.get("label"))) for cid, item in groups.off_grid(puzzle) if not item.get("cells")]
    if sorted(label for _, label in clues) != sorted(starts):
        return None, "the letters printed in the shaded squares are not the clues' letters, each once"
    firsts = [starts[label] for _, label in clues]
    if firsts[0] != 0 or firsts != sorted(firsts):
        return None, f"the clues' letters are at numbers {', '.join(str(n + 1) for n in firsts)}, which is not their order from 1"
    if missing := [n for n, square in enumerate(order, 1) if not held.get(square)]:
        return None, f"the square numbered {missing[0]} holds no letter"
    return {cid: "".join(held[square] for square in order[start:end])
            for (cid, _), start, end in zip(clues, firsts, [*firsts[1:], len(order)])}, None


def typed(readings):
    """The `visits` two of `readings` ({reader: [grid]}) or more typed alike, or None."""
    all_ = [g["visits"] for grids in readings.values() for g in grids[:1] if g.get("visits")]
    return next((rows for rows in all_ if all_.count(rows) > 1), None)


def faults(puzzle):
    """What is wrong with a solved page of this kind, or with `solutions.visits`."""
    rows = ((puzzle.get("solutions") or {}).get("visits") or {}).get("rows")
    if not rows:
        return []
    if not stated(puzzle):
        return ["solutions.visits, and the preamble numbers no shaded square of squares in the order they are visited"]
    if not all(e.get("solution") for e in puzzle["entries"]):
        return ["solutions.visits, on a puzzle with a light unanswered"]
    held = {at: part for e in puzzle["entries"] for at, part in zip(groups.cells(e), full_squares.parts(e))}
    want, why = answers(puzzle, held, rows)
    return [why] if why else [f"{cid}: {item.get('solution')!r}, and the squares visited from its letter on hold {want[cid]}"
                              for cid, item in groups.off_grid(puzzle) if cid in want and item.get("solution") != want[cid]]
