"""Squares that hold the numbers 1, 2, 3 ... in turn, as the preamble says ("our first eleven appear in the field in normal order",
Listener 3160), each number a square and "10" one square too.

`stated(puzzle)` is how many there are, by the words of the puzzle's `fullSquares` grant, or None. `settled(puzzle, letters)` holds
the squares of a printed solution to that: read row by row they are 1 to that number, each once. Print of the day has one shape for
the figure 1 and the letter I, so readers of one square may all type I. Where 2 and every number after it stand in turn, 1 is the
only one missing and just one I comes before the 2, that I is the 1. No other square is ever changed: two such squares, or any other
number missing, twice or out of turn, is refused. The square is listed in the file's `solutions.figures`, so that a reader of the
file can tell what the print shows from what the preamble says; `faults` holds a filed page to both.
"""
import re

import groups
import full_squares
from unclued_counts import COUNT, number

#: What a preamble says of such squares: how many, and that they are in turn.
IN_TURN = re.compile(rf"\bfirst\s+{COUNT}\b[^.;]*\bin\s+(?:the\s+)?(?:normal|usual|natural|numerical|ascending|correct)\s+order\b", re.I)


def stated(puzzle):
    """How many numbers the puzzle's squares hold in turn, by the preamble's words a `fullSquares` grant quotes, or None."""
    if puzzle.get("digits") is not True:
        return None
    said = {number(m[1]) for g in full_squares.granted(puzzle) for m in IN_TURN.finditer(g["words"])}
    return said.pop() if len(said) == 1 else None


def in_turn(letters):
    """[(square, number)] of the squares of `letters` {(x, y): what it holds} that hold a number, row by row."""
    return [(at, int(letters[at])) for at in sorted(letters, key=lambda at: at[::-1]) if (letters[at] or "").isdecimal()]


def settled(puzzle, letters):
    """(`letters` with the 1 read as I put right, its square or None, None), or (None, None, why) where the numbers are not 1, 2, 3 ..."""
    n, held = stated(puzzle), in_turn(letters)
    numbers = [k for _, k in held]
    if n is None or numbers == list(range(1, n + 1)):
        return letters, None, None
    if numbers != list(range(2, n + 1)):
        return None, None, f"the preamble has the numbers 1 to {n} in turn, and the squares hold {' '.join(map(str, numbers)) or 'none'}"
    like = [at for at in letters if letters[at] == "I" and at[::-1] < held[0][0][::-1]]
    if len(like) != 1:
        return None, None, f"the preamble has the numbers 1 to {n} in turn, no square reads 1, and {len(like)} hold an I before the 2"
    return {**letters, like[0]: "1"}, like[0], None


def faults(puzzle):
    """What is wrong with the numbers of a solved page that has them in turn, or with its `solutions.figures`."""
    figures = (puzzle.get("solutions") or {}).get("figures")
    n = stated(puzzle)
    if n is None:
        return ["solutions.figures, and the preamble has no numbers in turn"] if figures else []
    if not all(e.get("solution") for e in puzzle["entries"]):
        return ["solutions.figures, on a puzzle with a light unanswered"] if figures else []
    letters = {at: part for e in puzzle["entries"] for at, part in zip(groups.cells(e), full_squares.parts(e))}
    held = in_turn(letters)
    if [k for _, k in held] != list(range(1, n + 1)):
        return [f"the preamble has the numbers 1 to {n} in turn, and the squares hold {' '.join(str(k) for _, k in held) or 'none'}"]
    if figures and [((f["x"], f["y"]), f["read"]) for f in figures] != [(held[0][0], "I")]:
        return ["solutions.figures lists the one square whose 1 the print shows as I"]
    return []
