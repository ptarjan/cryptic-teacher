"""A page whose letters stand for whole numbers and whose every row and column has a number base (the Listener book's "Alphanumerics II",
book-31017, Listener 3329). An answer is worth the product of its letters; two words add theirs, and a hyphen takes the second from the
first. A light holds that number in the base of its row or column, X for ten and Y for eleven, so the count at a clue is of the letters
of the answer and says nothing of the squares.

The puzzle files `numberBases`: {"values": {letter: its number}, "across": the bases of the rows from the top, "down": those of the
columns from the left, "words": the preamble's own}. An `inBase` step is then worked out from them."""
import re
from math import prod

import enumeration
import groups
import preamble_grants

#: The book's words ("answers", "grid") and the Listener's own ("solutions", "diagram") for one rule.
STATED = re.compile(r"\b(?:answers|solutions) are (?:to be )?entered in the (?:grid|diagram) in the appropriate number base\b", re.I)
PALINDROMES = re.compile(r"\bonly palindromic (?:answers|solutions)\b.*\bpalindromic (?:grid|diagram) entries\b", re.I | re.S)
NO_ZERO_FIRST = re.compile(r"\bno (?:grid|diagram) entry has zero as its first digit\b", re.I)
FIGURES = "0123456789XY"


def written(number, base):
    """`number` in `base`, 2 to 12, or None for one below nothing."""
    if number < 0:
        return None
    out = FIGURES[number % base]
    while number := number // base:
        out = FIGURES[number % base] + out
    return out


def worth(answer, values, joined=None):
    """The numbers `answer`, capitals alone, may be worth. `joined` is how its clue says it is made (enumeration.worded): None for one
    word, 2 for two and "-" for a hyphened one, whose break is not printed, so each place it may stand gives a number."""
    if not answer or any(ch not in values for ch in answer):
        return set()
    of = [values[ch] for ch in answer]
    if joined is None:
        return {prod(of)}
    return {prod(of[:n]) + (-1 if joined == "-" else 1) * prod(of[n:]) for n in range(1, len(of))}


def enters(puzzle):
    """The `inBase` op of a puzzle that files `numberBases`: some base has `after` as a number that `before` may be worth. Which base, and
    whether the clue is of one word, is the light's to say (faults)."""
    values = puzzle["numberBases"]["values"]
    return lambda before, after: any(written(n, base) == after for joined in (None, 2, "-") for n in worth(before, values, joined)
                                     for base in range(2, 13))


def faults(puzzle):
    """What is wrong with the `numberBases` a puzzle files, and with which of its solved lights are the numbers of their answers."""
    if "numberBases" not in puzzle:
        return []
    said, filed, out = preamble_grants.stated(puzzle), puzzle["numberBases"], []
    if not STATED.search(said):
        out.append("numberBases: the preamble does not have the answers entered in a number base")
    if " ".join(filed["words"].split()) not in " ".join(said.split()):
        out.append("numberBases: its `words` are not in the preamble")
    if puzzle.get("digits") is not True:
        out.append("numberBases: the squares hold figures, so the puzzle files `digits: true`")
    if sorted(filed["values"].values()) != list(range(len(filed["values"]))) or not all(re.fullmatch("[A-Z]", ch) for ch in filed["values"]):
        out.append("numberBases: `values` does not give each letter a number of its own, from 0 up")
    size = puzzle.get("dimensions") or {}
    sides = {"across": size.get("rows"), "down": size.get("cols")}
    for side, lines in sides.items():
        if len(set(filed[side])) != len(filed[side]) or len(filed[side]) != lines:
            out.append(f"numberBases: `{side}` is not a base of its own for each of the {lines} lines")
    if out:
        return out
    for e in puzzle.get("entries") or []:
        entered, answer = e.get("solution"), (e.get("alteration") or {}).get("from")
        if not entered:
            continue
        light = groups.entry_id(e)
        if not answer:
            out.append(f"{light}: {entered} is no word, and no `alteration` says which answer it is the number of")
            continue
        base = filed[e["direction"]][e["position"]["y" if e["direction"] == "across" else "x"]]
        joined = (enumeration.worded((e.get("clue") or {}).get("text")) or (0, None))[1]
        letters = re.sub("[^A-Z]", "", answer.upper())
        if entered not in {written(n, base) for n in worth(letters, filed["values"], joined)}:
            out.append(f"{light}: {entered} is not {answer} in base {base}")
        elif PALINDROMES.search(said) and (letters == letters[::-1]) != (entered == entered[::-1]):
            out.append(f"{light}: only one of {answer} and {entered} reads the same backwards")
        elif NO_ZERO_FIRST.search(said) and entered[0] == "0":
            out.append(f"{light}: {entered} begins with zero")
    return out
