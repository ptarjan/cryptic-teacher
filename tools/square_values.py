"""Squares that hold a value of several characters (`squaresHold`, docs/PUZZLE_FORMAT.md): a playing card, its rank and its suit
("10H"), or a number of two digits ("37"); `00 to 99` is a page whose numbers of one digit are entered with a 0 before them ("07"),
`0 to 11` one of the twelve
digits of the duodecimal scale, 10 and 11 a square each, by the preamble's words for it (DUODECIMAL, Listener 1580); `1 to 20`, `1 to 22`, `1 to 36`, `1 to 70`, `1 to 99` or `1 to 100` one whose numbers are entered as they are, some of one digit and some of two or three; `terms in x` is a page whose lights are
algebraic expressions, a term a square with its sign ("13", "-2X", "8X4" for 8x to the fourth: Listener 822); `halves` is one of whole
numbers and halves, below a thousand ("106½", "47": Listener 2023), which tools/square_sums.py grants.

A light's `solution` is its values run together and its `split` cuts it a square at a time, "AS/10H/KC", as in a grid whose squares take
several letters (tools/full_squares.py); here every square does, so none is listed and two lights that cross have to give the
whole value alike. The clues are sums, so the puzzle is `numeric`. web/app/values.js has the same values for what is typed."""
import re

import groups

KEY = "squaresHold"
#: What a square holds, by the name of its kind.
VALUES = {"card": r"(?:A|[2-9]|10|J|Q|K)[CDHS]", "two digits": r"[1-9][0-9]", "00 to 99": r"[0-9][0-9]", "1 to 22": r"[1-9]|1[0-9]|2[0-2]",
          "0 to 11": r"1[01]|[0-9]",
          "1 to 20": r"[1-9]|1[0-9]|20", "1 to 36": r"[1-9]|[12][0-9]|3[0-6]",
          "1 to 70": r"[1-9]|[1-6][0-9]|70", "1 to 99": r"[1-9][0-9]?", "1 to 100": r"[1-9][0-9]?|100",
          "terms in x": r"-?(?:(?:[2-9]|[1-9][0-9])?X[2-9]?|[1-9][0-9]?)",
          "halves": r"(?:[1-9][0-9]{0,2})?½|[1-9][0-9]{0,2}"}
#: Kinds a run of whose values can be cut in more than one way ("112" is 1, 12 or 11, 2): only strokes say how.
NEEDS_STROKES = ("0 to 11", "1 to 20", "1 to 22", "1 to 36", "1 to 70", "1 to 99", "1 to 100", "terms in x", "halves")
#: What a value is called, where it is no number of two digits.
NAMES = {"card": "card", "0 to 11": "number from 0 to 11", "1 to 20": "number from 1 to 20", "1 to 22": "number from 1 to 22", "1 to 36": "number from 1 to 36", "1 to 70": "number from 1 to 70",
         "1 to 99": "number from 1 to 99", "1 to 100": "number from 1 to 100", "terms in x": "term in x",
         "halves": "whole number or half"}
#: What a value of a kind may not hold, where it is not of figures alone.
NOT_IN = {"card": r"[^0-9ACDHJKQS]", "terms in x": r"[^0-9X-]", "halves": r"[^0-9½]"}
#: Attributes that say something else of what a square takes. An open grid does but for the one way of numbers (tools/batched_rows.py)
#: and the page whose clues have names of their own, of halves (tools/square_sums.py) or of numbers printed in squares, which start
#: no light, under headed columns (Listener 1537).
NOT_WITH = ("fullSquares", "digits", "symbols", "alphabet", "lettersAsNumbers", "respelt", "printed", "openGrid")
NUMBER_WAY = {"way": "batches"}
NAMED_SQUARES = {"ownNames": True}
NAMED_KINDS = ("halves", "1 to 20")
#: A page of cards whose clues are to words, a letter for each rank (Listeners 3014, 3075).
RANKS_AS_LETTERS = r"\beach\s+rank\s+is\s+represented\s+by\s+a\s+different\s+letter\b"
#: The preamble's words for squares that hold a duodecimal digit, ten and eleven among them (Listener 1580: "10 and 11 are to be
#: reckoned as digits in the duodecimal scale").
DUODECIMAL = r"\b10\s+and\s+11\s+are\s+to\s+be\s+reckoned\s+as\s+digits\s+in\s+the\s+duodecimal\s+scale\b"
_SUITS = str.maketrans("\u2663\u2667\u2666\u2662\u2665\u2661\u2660\u2664", "CCDDHHSS")
_TERMS = str.maketrans("\u2010\u2011\u2012\u2013\u2014\u2212\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079", "------23456789")


def ranks_as_letters(puzzle):
    """Whether the lights' answers are words whose letters stand for the ranks of their cards."""
    return puzzle.get(KEY) == "card" and bool(re.search(RANKS_AS_LETTERS, puzzle.get("preamble") or "", re.IGNORECASE))


def duodecimal_stated(puzzle):
    """Whether the preamble says 10 and 11 are digits of the duodecimal scale (DUODECIMAL)."""
    return bool(re.search(DUODECIMAL, puzzle.get("preamble") or "", re.IGNORECASE))


def lay(puzzle):
    """Make a page whose preamble says so a numerical whose squares hold 0 to 11."""
    if KEY not in puzzle and duodecimal_stated(puzzle):
        puzzle["numeric"] = True
        puzzle[KEY] = "0 to 11"


def held(puzzle, answer):
    """`answer` without anything a value does not have."""
    said = str(answer or "").translate(_TERMS if puzzle[KEY] == "terms in x" else _SUITS).upper()
    return re.sub(NOT_IN.get(puzzle[KEY], r"[^0-9]"), "", said)


def cut(puzzle, answer):
    """The value `answer` puts in each square: cut at its strokes, or where the values themselves end. With no stroke where the values
    do not say (`NEEDS_STROKES`), a character a square, the one cut an answer as long as its light can have."""
    if "/" in str(answer):
        return [held(puzzle, part) for part in str(answer).split("/")]
    if puzzle[KEY] in NEEDS_STROKES:
        return list(held(puzzle, answer))
    whole, value = held(puzzle, answer), VALUES[puzzle[KEY]]
    return re.findall(value, whole) if re.fullmatch(f"(?:{value})+", whole) else list(whole)


def faults(puzzle):
    """What is wrong with `squaresHold`: a puzzle that is not `numeric`, or says something else of its squares; and an answer that
    is not cut into one value a square."""
    if KEY not in puzzle:
        return []
    if puzzle[KEY] not in VALUES:
        return [f"{KEY} is {' or '.join(VALUES)}, never {puzzle[KEY]!r}"]
    way = NAMED_SQUARES if puzzle[KEY] in NAMED_KINDS else NUMBER_WAY
    out = [f"{KEY} beside {key}" for key in NOT_WITH if key in puzzle and not (key == "openGrid" and puzzle[key] == way)]
    if puzzle[KEY] == "0 to 11" and not duodecimal_stated(puzzle):
        out.append(f"{KEY} 0 to 11 needs the preamble's words: 10 and 11 are to be reckoned as digits in the duodecimal scale")
    if puzzle.get("numeric") is not True:
        out.append(f"{KEY} goes with numeric: its clues are sums")
    value = re.compile(VALUES[puzzle[KEY]])
    for name, light, squares in [(groups.entry_id(e), e, e["length"]) for e in puzzle["entries"]] + [
            (f"unclued light {n}", u, len(u["cells"])) for n, u in enumerate(puzzle.get("unclued") or [], 1)]:
        answer, parts = light.get("solution"), (light.get("split") or "").split("/")
        if not answer:
            continue
        if "".join(parts) != answer or len(parts) != squares:
            out.append(f"{name}: split {light.get('split')!r} is not {answer} cut into its {squares} squares")
        elif bad := [part for part in parts if not value.fullmatch(part)]:
            out.append(f"{name}: {bad[0] or 'nothing'} is no {NAMES.get(puzzle[KEY], 'number of two digits')}")
    return out
