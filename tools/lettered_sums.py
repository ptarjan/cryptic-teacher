"""Numbers that go in no light, each given by a sum on the lights' own (Listener 1825, "Runs amuck").

The lights of a numerical are lettered, and a letter stands for its light's number. A line of `offGrid` with a letter that is in
no light has a sum on the others: "Z = 8h³/27d³". The printed solution shows the grid and not that number, so the sum worked out on
the printed lights gives it, and the file says so in `solutions.workedOut` ("sum"). Letters side by side multiply before a `/` divides.

`answers(puzzle, held)` works the lines out from the squares of a printed solution; `faults(puzzle)` holds a filed page to the same,
and to the sums its lights' own clues give. Both refuse a number that breaks what the preamble says of every one of them.
"""
import re
from fractions import Fraction

import groups

LETTERS = re.compile(r"\beach letter\b[^.]*\bstands for a number\b", re.I)
CONSECUTIVE = re.compile(r"\bstands for a number formed from a set of consecutive digits, zero excluded\b", re.I)
#: "Y (a multiple of e) = ...": a second thing the clue says of its number
MULTIPLE = re.compile(r"\(a multiple of ([A-Za-z])\)")
POWERS = {"²": 2, "³": 3, "⁴": 4}
PARTS = {"¼": Fraction(1, 4), "½": Fraction(1, 2), "¾": Fraction(3, 4)}


class NoSum(ValueError):
    """A clue that is no sum on the letters known."""


def work(text, values):
    """The number the sum `text` comes to, each letter's in `values`."""
    todo = re.findall(r"\d+|\S", text.replace("−", "-"))

    def factor():
        sign = todo.pop(0)
        if sign == "(":
            out = total()
            if not todo or todo.pop(0) != ")":
                raise NoSum(f"{text!r}: a bracket is not closed")
        elif sign.isascii() and sign.isdigit():
            out = Fraction(int(sign))
        elif sign in PARTS:
            out = PARTS[sign]
        elif sign in values:
            out = Fraction(values[sign])
        else:
            raise NoSum(f"{text!r}: {sign!r} is no number known")
        while todo and todo[0] in POWERS:
            out **= POWERS[todo.pop(0)]
        return out

    def product():
        if not todo:
            raise NoSum(f"{text!r} ends too soon")
        out = factor()
        while todo and todo[0] not in "+-/)":
            out *= factor()
        return out

    def quotient():
        out = product()
        while todo and todo[0] == "/":
            todo.pop(0)
            under = product()
            if not under:
                raise NoSum(f"{text!r} divides by nothing")
            out /= under
        return out

    def total():
        out = quotient()
        while todo and todo[0] in "+-":
            out += quotient() if todo.pop(0) == "+" else -quotient()
        return out

    out = total()
    if todo:
        raise NoSum(f"{text!r}: {todo[0]!r} is out of place")
    return out


def lines(puzzle):
    """{clue id: (its letter, its sum, the letter it is a multiple of or None)} of the lines that are a sum for a letter in no light;
    {} of a puzzle whose preamble does not make its letters numbers."""
    if puzzle.get("numeric") is not True or not LETTERS.search(puzzle.get("preamble") or ""):
        return {}
    lit, out = {e.get("label") for e in puzzle["entries"]}, {}
    for cid, item in groups.off_grid(puzzle):
        text = (item.get("clue") or {}).get("text") or ""
        name, equals, sum_ = MULTIPLE.sub("", text).partition("=")
        label = item.get("label")
        if item.get("notEntered") and equals and name.strip() == label and label not in lit:
            out[cid] = (label, sum_, (MULTIPLE.search(text) or [None, None])[1])
    return out


def broken(puzzle, name, number):
    """What the preamble says of every letter's number that `number` is not, or None."""
    digits = sorted(str(number))
    if CONSECUTIVE.search(puzzle["preamble"]) and "".join(digits) not in "123456789":
        return f"{name} = {number} is not made of consecutive digits, each once"
    return None


def answers(puzzle, held):
    """({clue id: its number}, None) of lines(puzzle), from `held` {(x, y): the figure in the square}; (None, why) where one does not come
    out; ({}, None) for a puzzle with none."""
    asked = lines(puzzle)
    if not asked:
        return {}, None
    values, out = {}, {}
    for e in puzzle["entries"]:
        number = "".join(str(held.get(at) or "?") for at in groups.cells(e))
        if not number.isdigit():
            return None, f"{groups.entry_id(e)} reads {number}, which is no number to work a sum with"
        values[e.get("label")] = int(number)
    for cid, (label, sum_, of) in asked.items():
        try:
            got = work(sum_, values)
        except NoSum as err:
            return None, f"{cid}: {err}"
        if got.denominator != 1 or got <= 0:
            return None, f"{cid}: {label} comes to {got}, no whole number"
        if of and (of not in values or got % values[of]):
            return None, f"{cid}: {label} comes to {got}, which is no multiple of {of}"
        out[cid], values[label] = str(got), int(got)
    bad = [why for name, number in values.items() if (why := broken(puzzle, name, number))]
    for e in puzzle["entries"]:     # a light's own sum, where its clue is one
        left, equals, right = ((e.get("clue") or {}).get("text") or "").partition("=")
        try:
            if equals and work(left, values) != work(right, values):
                bad.append(f"{groups.entry_id(e)}: its clue {left.strip()} = {right.strip()} is not true of the numbers held")
        except NoSum:
            continue
    return (None, bad[0]) if bad else (out, None)


def faults(puzzle):
    """What is wrong with the numbers of a solved page of this kind."""
    asked = lines(puzzle)
    if not asked or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    want, why = answers(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), e["solution"])})
    return [why] if why else [f"{cid}: {item['solution']!r}, and its sum comes to {want[cid]}"
                              for cid, item in groups.off_grid(puzzle) if cid in want and item.get("solution") not in (None, "", want[cid])]
