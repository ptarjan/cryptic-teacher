"""A magic square of whole numbers and halves whose clues are sums on its squares (Listener 2023, "ENIGMAthematica").

The preamble gives "a biliteral indication to each square": its column's letter and then its row's, so that DL is the square in column D
and row L. A clue line then ends in a sum on such names ("1, 1, 2, 3, 5, 8, 13, —— AL − BJ"), whose value is the line's answer, or relates
several ("AJ + DP = FL + FM"). No light holds such a value, and the printed solution shows the squares alone: the sum worked out on them
gives it, and the file says so in `solutions.workedOut` ("sum"), as for tools/lettered_sums.py.

`lay` gives the puzzle its form whoever files it. `answers` reads the lines off a solved square, and `faults` holds a filed page to the same:
every row, column and main diagonal of one sum; the printed numbers where they stand; every equation true; every other line its sum."""
import re
from fractions import Fraction

import groups
import lettered_sums
import numbered_places
import square_values
from lettered_sums import NoSum

KIND = "halves"
MAGIC = re.compile(r"\bmagic square\b", re.I)
NAMED = re.compile(r"\bbiliteral indication to each square\b", re.I)
CUBE = re.compile(r"\(\s*perfect cube\s*\)", re.I)
#: A gap the solver fills, which is no minus.
GAP = "\u2014\u2014"
#: The word after one of several numbers: "DH doubles".
WORD = re.compile(r"(?:\s+[a-z]+)?\.?\s*$")


def stated(puzzle):
    """{name: its square (x, y)} of an open grid whose preamble says a magic square with two letters to each square, which a letter
    over each column and beside each row give, and that prints a half in one of its squares; else None."""
    said = puzzle.get("preamble") or ""
    said = said if isinstance(said, str) else " ".join(map(str, said))
    if "openGrid" not in puzzle or not MAGIC.search(said) or not NAMED.search(said) \
            or not any("\u00bd" in str(mark.get("text") or "") for mark in puzzle.get("marked") or ()):
        return None
    edges, size = puzzle.get("edgeLabels") or {}, puzzle.get("dimensions") or {}
    over, beside = [((edges.get(side) or {}).get("labels") or []) for side in ("top", "right")]
    names = {str(a) + str(b): (x, y) for x, a in enumerate(over) for y, b in enumerate(beside)}
    n = len(over)
    whole = (size.get("cols"), size.get("rows"), len(beside), len(names)) == (n, n, n, n * n)
    return names if whole and all(re.fullmatch("[A-Z]{2}", name) for name in names) else None


def lay(puzzle):
    """Give a puzzle whose preamble says so this form: changed in place."""
    if stated(puzzle):
        puzzle["numeric"] = True
        puzzle[square_values.KEY] = KIND


def number(text):
    """The number a square's value is: "106\u00bd"."""
    if not re.fullmatch(square_values.VALUES[KIND], text or ""):
        raise NoSum(f"{text!r} is no whole number or half")
    return Fraction(text.rstrip("\u00bd") or 0) + (Fraction(1, 2) if text.endswith("\u00bd") else 0)


def written(value):
    """`value` as a square would hold it."""
    if value <= 0 or value.denominator > 2:
        raise NoSum(f"comes to {value}, no whole number or half above nothing")
    return (str(int(value)) if value >= 1 else "") + ("\u00bd" if value.denominator == 2 else "")


def work(text, values):
    """What the sum `text` comes to, on `values` {name: number}. It has to name a square."""
    known = {}

    def one(match):
        value = values[match[1]]
        if match[2]:
            if value.denominator != 1:
                raise NoSum(f"{match[1]} is {value}, which does not read backwards")
            value = Fraction(str(value)[::-1])
        known[sign := chr(0xE000 + len(known))] = value
        return sign

    said = re.sub(rf"(?<![A-Za-z])({'|'.join(values)})(?![A-Za-z])(\(reversed\))?", one, text)
    if not known:
        raise NoSum(f"{text.strip()!r} names no square")
    return lettered_sums.work(re.sub("[\u2013\u2014]", "-", said), known)


def is_cube(value):
    return value.denominator == 1 and value > 0 and round(int(value) ** (1 / 3)) ** 3 == value


def true(text, values):
    """Whether the equation `text` is true: "(AJ)(Perfect cube) = BM = (BK + BP)/2", "(FK)(GK) = 13493 where FK > GK"."""
    text, _, more = text.partition(" where ")
    if more:
        big, sign, small = more.rstrip(". ").partition(">")
        if not sign:
            raise NoSum(f"{more!r} is no condition known")
        if not work(big, values) > work(small, values):
            return False
    sides = text.split("=")
    plain = []
    for side in sides:
        if not CUBE.search(side):
            try:
                plain.append(work(side, values))
            except NoSum:
                if not re.fullmatch(r"\s*\d+\s*", side):
                    raise
                plain.append(Fraction(side.strip()))
    if not plain:
        raise NoSum(f"{text!r} has no side to work out")
    return len(set(plain)) == 1 and all(is_cube(plain[0] / work(CUBE.sub("", side), values)) for side in sides if CUBE.search(side))


def line(text, values):
    """The answer of the clue line `text`, or None where it has no one answer: it is an equation, which has to be true, or gives
    several numbers ("DH doubles; (AJ)(EH) singles."). NoSum where it cannot be worked out."""
    if "=" in text:
        if not true(text, values):
            raise NoSum(f"the squares do not make it true: {text}")
        return None
    tail = text.rpartition("?")[2]
    if ";" in tail:
        for part in tail.split(";"):
            written(work(WORD.sub("", part), values))
        return None
    return written(work(re.split(rf"[?,]|{GAP}", text)[-1].rstrip(". "), values))


def answers(puzzle, held):
    """({clue id: its answer, or None for a line that has none}, None) from `held` {(x, y): what the square holds}; (None, why) where
    a line does not come out; ({}, None) for any other page."""
    if puzzle.get(square_values.KEY) != KIND or not (names := stated(puzzle)):
        return {}, None
    out = {}
    try:
        values = {name: number(held.get(at)) for name, at in names.items()}
    except NoSum as err:
        return None, str(err)
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        cid = f"{k}-{groups.OFF_GRID}"
        try:
            out[cid] = line((item.get("clue") or {}).get("text") or "", values)
        except (NoSum, IndexError, ZeroDivisionError) as err:
            return None, f"{cid}: {err}"
    return out, None


def faults(puzzle):
    """What is wrong with a page whose squares hold halves, or with its answers."""
    if puzzle.get(square_values.KEY) != KIND:
        return []
    names = stated(puzzle)
    if not names:
        return [f"{square_values.KEY} {KIND}: the preamble does not say a magic square with two letters to each square, or no half is printed in it"]
    if not all(e.get("solution") for e in puzzle["entries"]):
        return []
    held = {at: part for e in puzzle["entries"] for at, part in zip(groups.cells(e), (e.get("split") or "").split("/"))}
    want, why = answers(puzzle, held)
    if why:
        return [why]
    n = len(puzzle["edgeLabels"]["top"]["labels"])
    out = [f"row {m['y'] + 1} column {m['x'] + 1} holds {held[m['x'], m['y']]}, and {m['text']} is printed there"
           for m in puzzle["marked"] if m.get("text") and held[m["x"], m["y"]] != m["text"]]
    if why := numbered_places.sums_fault([number(held[x, y]) for y in range(n) for x in range(n)], False, "the grid"):
        out.append(why)
    for (cid, answer), item in zip(want.items(), puzzle.get("offGrid") or ()):
        if answer is None and not item.get("noAnswer"):
            out.append(f"{cid}: it gives no one number, and is not marked noAnswer")
        elif answer is not None and (item.get("noAnswer") or item.get("solution") != answer or not item.get("notEntered")):
            out.append(f"{cid}: its sum comes to {answer}, in no light (notEntered), and it is filed {item.get('solution') or 'without an answer'}")
    return out
