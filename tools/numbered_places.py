"""A magic square whose numbers say where the answers of a second grid go (Listener 3179, "Crossmot").

Part I of the page (`numberedParts`) holds 1 to its number of squares, each once. The preamble gives each number a letter ("A = 1, B = 2,
...Z = 25 (Q being absent)"), so a clue of `offGrid` whose `cells` are squares of part I has the word their numbers spell. Every other
clue is numbered 1 to 25, and its whole answer stands in one square of part II: the square whose place in part I holds the clue's number.
The preamble leaves that for the solver to find, so nothing here takes it as known: the printed solution must say it, in a note two
readers typed alike, which the file keeps in `solutions.placed`.

`answers(puzzle, held, words)` works out those answers from the squares of a printed solution; `faults(puzzle)` holds a filed page to the
same. Both refuse a part I that is no magic square: rows, columns and main diagonals of one sum, the broken diagonals too where the
preamble says so. One figure misread breaks two of those sums or more.
"""
import re
import string
from fractions import Fraction

import full_squares
import groups
from unclued_counts import COUNT, number

#: What the preamble says of part I.
MAGIC = re.compile(r"\bgrid I is a magic square\b", re.I)
BROKEN = re.compile(r"\bbroken\W+diagonals\b", re.I)
#: The numbers' letters: the last letter's number, and the letters left out.
CODE = re.compile(r"\bA ?= ?1, ?B ?= ?2,[ .…]*Z ?= ?(\d\d) \(([A-Z])(?: being| is)? absent\)")
#: What the note beside the printed solution says of part II, and how long its answers are.
PLACED = re.compile(rf"\bsolution to Grid I gave the location of each answer \(all {COUNT}[- ]letter words\) in Grid II\b", re.I)


def stated(puzzle):
    """The squares of part I and of part II, each row by row, of a page of this kind, or None."""
    parts = puzzle.get("numberedParts") or []
    if puzzle.get("digits") is not True or not MAGIC.search(puzzle.get("preamble") or "") or len(parts) != 2:
        return None
    one, two = ([(p["x"] + x, p["y"] + y) for y in range(p["rows"]) for x in range(p["cols"])] for p in parts)
    size = parts[0]["cols"]
    return (one, two) if [p["name"] for p in parts] == ["I", "II"] and all((p["cols"], p["rows"]) == (size, size) for p in parts) else None


def code(preamble):
    """{number: letter} as the preamble gives them, or {}."""
    said = CODE.search(preamble or "")
    letters = [ch for ch in string.ascii_uppercase if said and ch != said[2]]
    return dict(enumerate(letters, 1)) if said and len(letters) == int(said[1]) else {}


def lettered(puzzle, held):
    """`held` {(x, y): what the square holds} with each number of grid I as the letter the preamble gives it; any other page's as it is."""
    squares, letters = stated(puzzle), code(puzzle.get("preamble"))
    return held if not squares or not letters else {
        at: letters.get(int(said), said) if at in squares[0] and (said or "").isdecimal() else said for at, said in held.items()}


def magic_fault(numbers, broken, square="grid I"):
    """Why `numbers`, row by row, are no magic square of 1 to their count (`broken`: its broken diagonals count too), or None."""
    if sorted(numbers) != list(range(1, len(numbers) + 1)):
        return f"{square} does not hold 1 to {len(numbers)}, each once"
    return sums_fault(numbers, broken, square)


def sums_fault(numbers, broken, square):
    """Why the rows, columns and diagonals of `numbers`, row by row, whatever numbers they are, have not one sum, or None."""
    n = round(len(numbers) ** 0.5)
    at = [numbers[k * n:k * n + n] for k in range(n)]
    lines = {f"row {k + 1}": at[k] for k in range(n)} | {f"column {k + 1}": [row[k] for row in at] for k in range(n)}
    for k in range(n if broken else 1):
        lines[f"the falling diagonal from column {k + 1}"] = [at[y][(k + y) % n] for y in range(n)]
        lines[f"the rising diagonal to column {(n - 1 + k) % n + 1}"] = [at[y][(n - 1 + k - y) % n] for y in range(n)]
    want = Fraction(sum(numbers)) / n
    off = [f"{name} adds up to {sum(line)}" for name, line in lines.items() if sum(line) != want]
    return f"{square} is no magic square of {want}: {', '.join(off)}" if off else None


def answers(puzzle, held, words):
    """({clue id: its answer}, None) of the `offGrid` clues of such a page, from `held` {(x, y): what the square holds} and the `words` of
    the note; (None, why) where they do not follow; ({}, None) for any other page."""
    squares = stated(puzzle)
    if not squares:
        return {}, None
    one, two = squares
    if not all((held.get(at) or "").isdecimal() for at in one):
        return None, "a square of grid I holds no number"
    numbers = [int(held[at]) for at in one]
    if why := magic_fault(numbers, bool(BROKEN.search(puzzle["preamble"]))):
        return None, why
    said, letters = PLACED.search(words or ""), code(puzzle["preamble"])
    if not said:
        return None, "no two readers typed alike a note of the printed solution that says how grid I places the answers of grid II (`note`)"
    if off := [held.get(at) for at in two if not re.fullmatch(f"[A-Z]{{{number(said[1])}}}", held.get(at) or "")]:
        return None, f"the note has {said[1]} letters in every square of grid II, and one holds {off[0]!r}"
    out, clued = {}, {}
    for cid, item in groups.off_grid(puzzle):
        if item.get("cells"):
            path = [(c["x"], c["y"]) for c in item["cells"]]
            if not letters or not set(path) <= set(one):
                return None, f"{cid}: its squares are not all in grid I, or the preamble gives the numbers no letters"
            out[cid] = "".join(letters[int(held[at])] for at in path)
        else:
            clued[cid] = str(item.get("label"))
    if sorted(clued.values()) != sorted(str(n) for n in numbers):
        return None, f"the clues of grid II are not numbered 1 to {len(numbers)}, each once"
    return out | {cid: held[two[numbers.index(int(label))]] for cid, label in clued.items()}, None


def note(readings):
    """The words of PLACED that two of `readings` ({reader: [grid]}) or more typed alike in a grid's `note`, or None."""
    typed = [m[0] for grids in readings.values() for m in [PLACED.search(" ".join(" ".join(g.get("note") or "" for g in grids).split()))] if m]
    return next((words for words in typed if typed.count(words) > 1), None)


def faults(puzzle):
    """What is wrong with a solved page of this kind, or with `solutions.placed`."""
    words = ((puzzle.get("solutions") or {}).get("placed") or {}).get("words")
    if not stated(puzzle):
        return ["solutions.placed, and the page has no magic square that places the answers of a second grid"] if words else []
    if not all(e.get("solution") for e in puzzle["entries"]):
        return ["solutions.placed, on a puzzle with a light unanswered"] if words else []
    held = {at: part for e in puzzle["entries"] for at, part in zip(groups.cells(e), full_squares.parts(e))}
    if not words:
        one = [held.get(at) or "" for at in stated(puzzle)[0]]
        why = magic_fault([int(n) for n in one], bool(BROKEN.search(puzzle["preamble"]))) if all(n.isdecimal() for n in one) else "a square of grid I holds no number"
        return [why] if why else []
    want, why = answers(puzzle, held, words)
    return [why] if why else [f"{cid}: {item.get('solution')!r}, and its number in grid I has {want[cid]}"
                              for cid, item in groups.off_grid(puzzle) if item.get("solution") != want[cid]]
