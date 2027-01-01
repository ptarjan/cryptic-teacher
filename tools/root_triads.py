"""Triads of the lights' numbers, the roots of two adding to the root of the third (Listener 3303, "Unsquare Dance").

The lights of a numerical are lettered, and a letter stands for its light's number. The preamble says what every clue line is:
"The clues are all triads α, β, γ such that √α + √β = √γ. α* denotes the reverse of α." So "M - 2l + J, L, e" has three
sums on the letters, one a term, and answers nothing (`noAnswer`). The last, "o*, k*, X", has a letter that is in no light
(`notEntered`): the two terms before it give its number.

`answers(puzzle, held)` works that number out from the squares of a printed solution, as lettered_sums.py does, and `faults(puzzle)`
holds a filed page to the same: every triad, and what the preamble says of the numbers' ends, of a number whose reverse is in the
clues too, and of the one it calls a perfect square. A term the paper misprinted stays as printed in the clue, and is read here as
the page's `paperErrorNote` quotes it: "“M − 2l + J” should read “M − 2I + J”".
"""
import re
from fractions import Fraction
from math import isqrt

import groups
from lettered_sums import NoSum, work
from paper_notes import MENDS

#: The Times set a tick for the root sign.
TRIADS = re.compile(r"\bclues are all triads α\s*,\s*β\s*,\s*γ such that [√✓]\s*α\s*\+\s*[√✓]\s*β\s*=\s*[√✓]\s*γ")
REVERSED = re.compile(r"α\* denotes the reverse of α")
NO_ZERO = re.compile(r"\bstarts with a zero nor does its reverse if it appears in the clues\b", re.I)
NO_PALINDROME = re.compile(r"\bWhere a number and its reverse are both in the clues,? the number is not a palindrome\b", re.I)
SQUARE = re.compile(r"(?<![A-Za-z])([A-Za-z])(\*?) is a perfect square\b")
NAME = re.compile(r"([A-Za-z])(\*?)")


def lines(puzzle):
    """{clue id: its three terms} of the page's triads; {} of a page whose preamble does not say its clues are such."""
    preamble = puzzle.get("preamble") or ""
    if puzzle.get("numeric") is not True or not TRIADS.search(preamble) or not REVERSED.search(preamble):
        return {}
    meant = dict(MENDS.findall(puzzle.get("paperErrorNote") or ""))
    return {cid: [meant.get(term.strip(), term.strip()) for term in ((item.get("clue") or {}).get("text") or "").split(",")]
            for cid, item in every(puzzle).items()}


def every(puzzle):
    """{clue id: its line} of all the lines in no light, those with no answer too, which groups.off_grid passes over."""
    return {f"{k}-{groups.OFF_GRID}": item for k, item in enumerate(puzzle.get("offGrid") or (), 1)}


def value(term, numbers):
    """The number a term comes to, each letter's (a string of figures) in `numbers`. A star reverses the one letter before it."""
    known, signs = {}, {}

    def sign(match):
        name, star = match.groups()
        if name not in numbers:
            raise NoSum(f"{term!r}: {name} is in no light")
        return signs.setdefault(match[0], chr(0xE000 + len(signs)))
    text = NAME.sub(sign, re.sub("[–—]", "-", term))
    for named, mark in signs.items():
        figures = numbers[named[0]]
        known[mark] = int(figures[::-1] if named.endswith("*") else figures)
    return work(text, known)


def joins(a, b, c):
    """Whether √a + √b = √c, in whole numbers: c - a - b is 2√(ab)."""
    return min(a, b, c) > 0 and c >= a + b and (c - a - b) ** 2 == 4 * a * b


def third(a, b):
    """The whole number whose root is √a + √b, or None."""
    if min(a, b) <= 0 or Fraction(4 * a * b).denominator != 1 or isqrt(int(4 * a * b)) ** 2 != 4 * a * b:
        return None
    return a + b + isqrt(int(4 * a * b))


def answers(puzzle, held):
    """({clue id: its number}, None) of the triads whose last term is a letter in no light, from `held` {(x, y): the figure in the
    square}; (None, why) where a triad or a rule of the preamble is broken; ({}, None) for a page of another kind."""
    asked = lines(puzzle)
    if not asked:
        return {}, None
    numbers, out, bad = {}, {}, []
    for e in puzzle["entries"]:
        figures = "".join(str(held.get(at) or "?") for at in groups.cells(e))
        if not figures.isdigit():
            return None, f"{groups.entry_id(e)} reads {figures}, which is no number"
        numbers[e.get("label")] = figures
    items = every(puzzle)
    for cid, terms in asked.items():
        if len(terms) != 3:
            return None, f"{cid}: {', '.join(terms)!r} is no triad"
        try:
            if items[cid].get("notEntered"):
                if not re.fullmatch("[A-Za-z]", terms[2]) or terms[2] in numbers:
                    return None, f"{cid}: {terms[2]} is no letter that is in no light"
                got = third(value(terms[0], numbers), value(terms[1], numbers))
                if got is None:
                    return None, f"{cid}: no whole number makes a triad with {terms[0]} and {terms[1]}"
                out[cid] = str(got)
            elif not joins(*(got := [value(term, numbers) for term in terms])):
                bad.append(f"{cid}: {', '.join(terms)} come to {', '.join(map(str, got))}, which is no triad")
        except NoSum as err:
            return None, f"{cid}: {err}"
    bad += broken(puzzle["preamble"], [term for terms in asked.values() for term in terms], numbers)
    return (None, bad[0]) if bad else (out, None)


def broken(preamble, terms, numbers):
    """What the preamble says of the numbers that is not so of `numbers`."""
    used = {(name, star) for term in terms for name, star in NAME.findall(term) if name in numbers}
    out = []
    if NO_ZERO.search(preamble):
        out += [f"{name} is {figures}, which starts with a zero" for name, figures in numbers.items() if figures[0] == "0"]
        out += [f"{name}* is the reverse of {numbers[name]}, which starts with a zero"
                for name, star in sorted(used) if star and numbers[name][-1] == "0"]
    if NO_PALINDROME.search(preamble):
        out += [f"{name} is {numbers[name]}, a palindrome, and its reverse is in the clues too" for name, star in sorted(used)
                if star and (name, "") in used and numbers[name] == numbers[name][::-1]]
    for name, star in SQUARE.findall(preamble):
        if name in numbers:
            n = int(numbers[name][::-1] if star else numbers[name])
            if isqrt(n) ** 2 != n:
                out.append(f"{name}{star} is {n}, which is no perfect square")
    return out


def faults(puzzle):
    """What is wrong with the numbers of a solved page of this kind."""
    asked = lines(puzzle)
    if not asked or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    want, why = answers(puzzle, {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), e["solution"])})
    return [why] if why else [f"{cid}: {item['solution']!r}, and its triad comes to {want[cid]}"
                              for cid, item in groups.off_grid(puzzle) if cid in want and item.get("solution") not in (None, "", want[cid])]
