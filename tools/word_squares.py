"""A grid of word squares, where the corner of one lies on the corner of another (Listeners 1068, 1119, 1171, 1224): "nine
word-squares, four of four-letter words, four of five-letter words, and one of six-letter words. One corner of each of the
five-letter word-squares overlaps one corner of the six-letter word-square".

Each square is drawn round with thick bars, so an overlap is boxed by the bars of both, and the bars cut the lights that run
through it. The lights are laid here from what the page prints instead: a number at the left end of each word, and the clues under
a heading that gives their length. N words under each other are one square's rows, and its columns "give the same words", so the
column that reads as the word numbered 7 is filed as 7 down. A clue is the word's both ways (`offGrid`, `bothWays`).

A wrong page is refused: the squares have to be those the preamble counts, cover the grid, share just the corners it says, and
the bars have to be their outlines and no others."""
import re
from collections import Counter

import unclued_counts

#: The preamble's words for the numbers, and for the corners that lie on each other.
SERIAL = re.compile(r"\bserial numbers of the clues are the numbers at the left-hand end of the respective words\b", re.I)
CORNERS = re.compile(r"\bOne corner of each of the (\w+)-letter word-squares overlaps one corner of the (\w+)-letter word-square\b", re.I)
HEADING = re.compile(r"(\w+)-letter\s+word-squares?\.?", re.I)
LABEL = re.compile(r"\[?\(?(\d+)\)?\]?")


def said(preamble):
    """({letters: words each way}, the size of the squares that overlap, that of the one they overlap) as the preamble has it, or None."""
    text = " ".join((preamble or "").split())
    words, corners = unclued_counts.word_squares(text), CORNERS.search(text)
    if not (words and corners and SERIAL.search(text)):
        return None
    outer, inner = map(unclued_counts.number, corners.groups())
    return (words, outer, inner) if {outer, inner} <= set(words) and words[inner] == inner else None


def lines_of(lines):
    """The clue `lines` of a typed page under its headings, each with its number alone for a label ("[(2)]" is 2) and the count its
    heading prints for it; None where a line has no number or no heading gives its length."""
    out, size = [], None
    for line in lines:
        if "heading" in line:
            head = HEADING.fullmatch(line["heading"].strip())
            size = head and unclued_counts.number(head[1])
        label = LABEL.fullmatch(line.get("label") or "")
        if not (size and label) or line["clue"].get("enumeration"):
            return None
        out.append({**line, "label": label[1], "clue": {**line["clue"], "enumeration": str(size)}})
    return out


def squares(rows, numbers, lines, told):
    """([(x, y, size, [its words' numbers, top to bottom])], None), or (None, why): the word squares that the printed `numbers`
    ({(row, column): number}) and the clue `lines` (lines_of) make on the .grid `rows`, as the preamble has `told` (said)."""
    words, outer, inner = told
    at = {str(n): square for square, n in numbers.items()}
    size = {line["label"]: int(line["clue"]["enumeration"]) for line in lines}
    if len(at) < len(numbers) or len(size) < len(lines) or set(at) != set(size):
        return None, "the clues' numbers are not those the grid prints, each once"
    out = []
    for n in sorted({*size.values()}):
        left = sorted((at[label][1], at[label][0], int(label)) for label in size if size[label] == n)
        for k in range(0, len(left), n):
            part = left[k:k + n]
            x, y = part[0][:2]
            if [(u, v) for u, v, _ in part] != [(x, y + i) for i in range(n)] or x + n > len(rows[0]) or y + n > len(rows):
                return None, f"the {n}-letter words numbered {[label for *_, label in part]} are not one under the other in a square"
            out.append((x, y, n, [label for *_, label in part]))
    if Counter(n for _, _, n, _ in out) != Counter({n: many // n for n, many in words.items()}):
        return None, "the word squares are not as many of each size as the preamble counts"
    on = Counter((v, u) for x, y, n, _ in out for u in range(x, x + n) for v in range(y, y + n))
    if set(on) != {(y, x) for y in range(len(rows)) for x in range(len(rows[0]))}:
        return None, "the word squares do not cover the grid"
    corners = lambda s: {(s[1] + j, s[0] + i) for i in (0, s[2] - 1) for j in (0, s[2] - 1)}
    middle = next(corners(s) for s in out if s[2] == inner)
    if {square for square, many in on.items() if many > 1} != middle or max(on.values()) > 2 or any(
            len(corners(s) & middle) != 1 for s in out if s[2] == outer):
        return None, "the word squares do not overlap at just the corners the preamble says"
    return (out, None) if outlines(out, rows) == [*rows] else (None, "the thick bars are not the word squares' outlines")


def outlines(found, rows):
    """The .grid rows whose bars go round each of the squares `found` and nowhere else."""
    right, below = set(), set()
    for x, y, n, _ in found:
        right |= {(v, u) for v in range(y, y + n) for u in (x - 1, x + n - 1)}
        below |= {(v, u) for u in range(x, x + n) for v in (y - 1, y + n - 1)}
    high, wide = len(rows), len(rows[0])
    return ["".join(".rb+"[((y, x) in right and x < wide - 1) + 2 * ((y, x) in below and y < high - 1)] for x in range(wide)) for y in range(high)]


def entries_of(found):
    """The lights of the squares `found`: each word's row under its number, and the column that reads the same under it too."""
    lights = [(way, number, x + (way == "down") * i, y + (way == "across") * i, n)
              for x, y, n, labels in found for i, number in enumerate(labels) for way in ("across", "down")]
    return [{"number": number, "direction": way, "position": {"x": x, "y": y}, "length": n, "clue": {"lines": []}, "solution": None}
            for way, number, x, y, n in sorted(lights)]


def puzzle_of(built, rows, numbers, lines, preamble):
    """(the puzzle `built` (file_gale_listener.build) with its lights laid as the word squares', None), or (None, why it is held)."""
    told, clued = said(preamble), lines_of(lines)
    if not told or not clued:
        return None, "held: word squares: a clue has no number, or no heading gives its length"
    found, why = squares(rows, numbers, clued, told)
    if why:
        return None, f"held: word squares: {why}"
    return {**{k: v for k, v in built.items() if k not in ("unnumberedRuns", "unclued")}, "lightPaths": "line", "lightsCrossBars": True, "sharedLights": True,
            "squareLabels": [[str(numbers.get((y, x), "")) for x in range(len(rows[0]))] for y in range(len(rows))],
            "entries": entries_of(found), "looseClues": True, "offGrid": unclued_counts.as_said(preamble, clued)}, None


def faults(puzzle, rows):
    """What is wrong with a `lightsCrossBars` puzzle of word squares whose .grid is `rows`: its lights are those its own numbers,
    headings and bars make."""
    lines = puzzle.get("offGrid") or []
    if any(not (line.get("label") or "").isdigit() or not (line["clue"].get("enumeration") or "").isdigit() for line in lines):
        return ["word squares: a clue line with no number or no count"]
    numbers = {(y, x): name for y, row in enumerate(puzzle.get("squareLabels") or ()) for x, name in enumerate(row) if name}
    found, why = squares(rows, numbers, lines, said(puzzle.get("preamble")))
    place = lambda e: (e["direction"], e["number"], e["position"]["x"], e["position"]["y"], e["length"], "cells" in e)
    if not why and sorted(map(place, puzzle["entries"])) != sorted(map(place, entries_of(found))):
        why = "the lights are not the rows and the columns of the word squares"
    return [f"word squares: {why}"] if why else []
