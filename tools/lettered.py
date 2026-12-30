"""The lights of a plain across-and-down grid that the page names by a letter printed in their first square.

`squareLabels` holds each square's print: a number, a letter ("a", "Q", or "aa" once an alphabet runs out), or a capital and a
small letter with a space between ("A a") where the page has letters of their own for its across lights and its down ones. On
such a page (`cased`) a capital names an across light and a small letter a down one, wherever it stands. On any other the one
letter names each light that starts in its square, as a number does, and the clue's list says which.

A light named so has the letter as its entry's `label`. Its `number` is ours and is never shown: after the last number
printed, the lettered squares in reading order. puzzle_integrity holds a puzzle to this (faults), and
file_typed_pages.py files by it.
"""
import re

#: One name. A doubled letter goes on from z ("aa"); two that differ are no name.
NAME = re.compile(r"([A-Za-z])\1?")


def names(text):
    """The names printed in a square, [] for one that prints none or is no such print: one, or a capital and then a small
    letter."""
    said = (text or "").split(" ")
    if not all(map(NAME.fullmatch, said)) or len(said) > 2 or len(said) == 2 and not (said[0].isupper() and said[1].islower()):
        return []
    return said


def printed(rows):
    """Whether some square of `rows`, a puzzle's `squareLabels`, prints a letter."""
    return any(names(text) for row in rows or () for text in row)


def cased(rows):
    """Whether capitals are across lights' and small letters down ones': some square prints one of each."""
    return any(len(names(text)) == 2 for row in rows for text in row)


def name_of(rows, y, x, way):
    """The name `rows` prints for the light that runs `way` from the square (y, x), or None."""
    said = names(rows[y][x])
    if cased(rows):
        said = [name for name in said if name.isupper() == (way == "across")]
    return said[0] if said else None


def numbers(rows):
    """{(y, x): the `number` of a light that starts there}: the one printed, or ours for a lettered square."""
    at = [(y, x, text) for y, row in enumerate(rows) for x, text in enumerate(row) if text]
    out = {(y, x): int(text) for y, x, text in at if text.isdigit()}
    last = max(out.values(), default=0)
    out.update({(y, x): last + k for k, (y, x, _) in enumerate(((y, x, t) for y, x, t in at if names(t)), 1)})
    return out


def faults(puzzle, lights):
    """What is wrong with the letters printed in a puzzle's squares and the labels taken from them. `lights`: [(way, [(y, x)])]
    of its grid's lights, but for those listed as unnumbered or unclued."""
    rows, out = puzzle["squareLabels"], []
    if odd := [text for row in rows for text in row if text and not text.isdigit() and not names(text)]:
        return [f"squareLabels has {odd[0]!r}, which is neither a number nor the letters of a light"]
    if other := [key for key in ("numberedParts", "numbersInside", "oneSquareLights") if key in puzzle]:
        return [f"letters in squareLabels go with no {other[0]}"]
    said = [int(text) for row in rows for text in row if text.isdigit()]
    if said != list(range(1, len(said) + 1)):
        out.append("the numbers of squareLabels do not run 1, 2, 3 ... in reading order")
    every = [name for row in rows for text in row for name in names(text)]
    if twice := sorted({name for name in every if every.count(name) > 1}):
        out.append(f"squareLabels prints {twice[0]!r} in two squares")
    used = {name_of(rows, *cells[0], way) for way, cells in lights}
    if idle := [name for name in every if name not in used]:
        out.append(f"no light starts at the letter {idle[0]!r}")
    for way, cells in lights:
        if not rows[cells[0][0]][cells[0][1]].isdigit() and not name_of(rows, *cells[0], way):
            out.append(f"the {way} light at row {cells[0][0] + 1}, column {cells[0][1] + 1} has neither a number nor a letter")
    for e in puzzle["entries"]:
        name = name_of(rows, e["position"]["y"], e["position"]["x"], e["direction"])
        if name and e.get("label") != name:
            out.append(f"{e['number']}-{e['direction']}: label {e.get('label')!r}, where its first square prints {name!r}")
    return out
