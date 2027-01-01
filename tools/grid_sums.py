"""Clue lines of an open numerical that only say how numbers of its grid are related.

Listener 1402 prints "(1-12)² - (1-2)² = (5-11)² - (23-24)²" and Listener 1212 "3Zm = PM+21 = dc — 36" and "kj is prime": each
number is the figures from one marked square to another, in that order, along a row, a column or a diagonal. Such a line has no answer
(`noAnswer`), which the printed solution proves: hand_answers marks the line so where the grid makes it true (`holds`)."""
import re

import groups

#: A number named by its two end squares, "(23-24)" by printed numbers or "QZ" by letters.
NAMED = r"\((?P<a>\d{1,2})-(?P<b>\d{1,2})\)|(?P<c>[A-Za-z])(?P<d>[A-Za-z])"
TERM = re.compile(rf"(?P<sign>[+-]?)(?:(?P<times>\d*)(?:{NAMED})(?P<square>²?)|(?P<plain>\d+))")
PRIME = re.compile(rf"\s*(?:{NAMED})\s+is\s+(?:a\s+)?prime\.?\s*")


def run(first, last):
    """The squares from `first` to `last` in a straight line, or None."""
    dx, dy = last[0] - first[0], last[1] - first[1]
    size = max(abs(dx), abs(dy))
    if not size or dx and dy and abs(dx) != abs(dy):
        return None
    return [(first[0] + k * dx // size, first[1] + k * dy // size) for k in range(size + 1)]


def number(puzzle, held, match):
    """The number that `match`, of NAMED, names in the grid `held` {square: figure}, or None."""
    marks = {}
    for mark in puzzle.get("marked") or ():
        marks.setdefault(mark.get("text"), []).append((mark["x"], mark["y"]))
    ends = [marks.get(match[a] or match[b]) or () for a, b in (("a", "c"), ("b", "d"))]
    squares = run(ends[0][0], ends[1][0]) if [len(end) for end in ends] == [1, 1] else None
    figures = "".join(held.get(sq) or "?" for sq in squares or ())
    return int(figures) if re.fullmatch("[0-9]+", figures) else None


def value(puzzle, held, side):
    """What one side of an equation comes to, or None where it is not all numbers of the grid and figures."""
    total, at, side = 0, 0, re.sub(r"\s+", "", side)
    while at < len(side):
        term = TERM.match(side, at)
        if not term or at and not term["sign"]:
            return None
        one = int(term["plain"]) if term["plain"] else number(puzzle, held, term)
        if one is None:
            return None
        if not term["plain"]:
            one = (one * one if term["square"] else one) * int(term["times"] or 1)
        total, at = total + (-one if term["sign"] == "-" else one), term.end()
    return total if at else None


def holds(puzzle, held, text):
    """Whether the grid `held` makes the clue line `text` true; None where the line is no such statement."""
    if prime := PRIME.fullmatch(text):
        n = number(puzzle, held, prime)
        return None if n is None else n > 1 and all(n % k for k in range(2, int(n ** .5) + 1))
    sides = [value(puzzle, held, side) for side in re.sub("[–—−]", "-", text).split("=")]
    return None if len(sides) < 2 or None in sides else len(set(sides)) == 1


def statements(puzzle, held):
    """({the ids of the clue lines that only state what the grid `held` shows}, None), or (None, why) where it makes one false."""
    out = set()
    if not (puzzle.get("numeric") and isinstance(puzzle.get("openGrid"), dict) and puzzle["openGrid"].get("ownNames")):
        return out, None
    for cid, item in groups.off_grid(puzzle):
        text = (item.get("clue") or {}).get("text") or ""
        true = None if item.get("solution") or (item.get("clue") or {}).get("enumeration") else holds(puzzle, held, text)
        if true is False:
            return None, f"{cid}: the grid does not make it true: {text}"
        if true:
            out.add(cid)
    return out, None
