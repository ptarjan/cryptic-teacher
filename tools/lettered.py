"""The lights of a plain across-and-down grid that the page names by a letter printed in their first square.

`squareLabels` holds each square's print: a number, a letter ("a", "Q", or "aa" once an alphabet runs out), or a capital and a
small letter with a space between ("A a") where the page has letters of their own for its across lights and its down ones. On
such a page (`cased`) a capital names an across light and a small letter a down one, wherever it stands. A Greek letter there is
one of whichever alphabet had run out: it names the light no other letter of its square does (Listener 3237). On any other the one
letter names each light that starts in its square, as a number does, and the clue's list says which. A number with a half,
"3½", is a name of that last kind, on a page whose other squares print whole numbers: it stands between 3 and 4 in the lists
(place).

A light named so has the letter as its entry's `label`. Its `number` is ours and is never shown: after the last number
printed, the lettered squares in reading order. puzzle_integrity holds a puzzle to this (faults), and
file_typed_pages.py files by it.
"""
import re

import enumeration

#: A printed number with a half.
HALF = re.compile(r"\d{1,2}½")
#: A square named by where it stands, "A1": a letter for its row, A on the top one and no I, and its column's number (Listener
#: 3542). A name only on a puzzle that says `coordinateNames`.
COORDINATE = re.compile(r"[A-HJ-Z]\d{1,2}")
#: The letters of the rows of such a grid.
ROW_LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"


def coordinate(y, x):
    """The name of the square (y, x) on a page that names each by where it stands."""
    return f"{ROW_LETTERS[y]}{x + 1}"


#: One name. A doubled letter goes on from z ("aa"); two that differ are no name. So does a letter with a figure under it, "A₁"
#: (Listener 1010), one with a line under it, "a\u0332" (Listener 2181), and a Greek one (Listener 1248).
NAME = re.compile(r"([A-Za-z])\1?|[A-Za-z][\u2080-\u2089\u0332]|[\u0391-\u03a9\u03b1-\u03c9]|\d{1,2}½|" + COORDINATE.pattern)
#: I to XXXIX.
ROMANS = [t + u for t in ("", "X", "XX", "XXX") for u in ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")][1:]
#: A Greek letter, one that names a light.
GREEK = re.compile(r"[\u0391-\u03a9\u03b1-\u03c9]")


#: A down light's letter and then the number of the across light that starts in the same square (Listener 705, tools/quoted_lights.py).
NUMBERED = re.compile(r"[A-Z] \d{1,2}")


def numbered(rows):
    """Whether some square of `rows` prints a letter and a number (NUMBERED): the letters are then the down lights' and the numbers the across ones'."""
    return any(NUMBERED.fullmatch(text or "") for row in rows or () for text in row)


def figures(text):
    """The number a square prints, alone or after a letter, or ""."""
    return text if text.isdigit() else text[2:] if NUMBERED.fullmatch(text) else ""


def names(text):
    """The names printed in a square, [] for one that prints none or is no such print: one, or a capital and then a small
    letter."""
    if NUMBERED.fullmatch(text or ""):
        return [text[0]]
    said = (text or "").split(" ")
    if not all(map(NAME.fullmatch, said)) or len(said) > 2 or len(said) == 2 and not (
            (said[0].isupper() or GREEK.fullmatch(said[0])) and (said[1].islower() or GREEK.fullmatch(said[1]))):
        return []
    return said


def order(name):
    """How the two names of a square are put, across and then down: a number, a capital, a Greek letter, a small one (GREEK: it is
    for whichever way the Latin letter beside it is not)."""
    return (3 if name.islower() and not GREEK.fullmatch(name) else 2 if GREEK.fullmatch(name) else 1 if name[0].isalpha() else 0), name


def counted(lines):
    """The labels that number a list of sums I, II, III ... or i, ii, iii ... in Roman, and so are no letter of the grid (Listener
    1173): the runs of them from I on, of three lines or more with no answer of their own, that stand first, a page with two lists
    beginning again at I (Listener 3237's two sets); an empty set for a list numbered otherwise."""
    said = [line.get("label") for line in lines if line.get("noAnswer")]
    out, at = set(), 0
    while at < len(said) and said[at] in ("I", "i"):
        low, n = said[at] == "i", 0
        while at + n < len(said) and n < len(ROMANS) and said[at + n] == (ROMANS[n].lower() if low else ROMANS[n]):
            n += 1
        if n < 3:
            break
        out.update(said[at:at + n])
        at += n
    return out


def print_labels(rows, numbers):
    """The `squareLabels` of a typed grid and its printed numbers."""
    return [[str(numbers.get((y, x), "")) for x in range(len(rows[0]))] for y in range(len(rows))]


def printed(rows):
    """Whether some square of `rows`, a puzzle's `squareLabels`, prints a name: a letter, or a number with a half."""
    return any(names(text) for row in rows or () for text in row)


def by_letter(rows):
    """Whether some square of `rows` prints a letter that names a light, and not only numbers with a half."""
    return any(not HALF.fullmatch(name) for row in rows or () for text in row for name in names(text))


#: A light's name on a page that names it by the letter in its first square and how many squares it has, "B2".
MEASURED = re.compile(r"([A-Za-z])(\d{1,2})")


#: The preamble that says so.
SAYS_LENGTH = re.compile(r"\bXn\b.{0,80}?\bdenotes\s+an\s+n-digit\s+number\b.{0,160}?\bxn\b", re.DOTALL)


def measured(puzzle):
    """Whether the page names each light by the letter of its first square and its length (Listener 4114: "Xn ... denotes an n-digit number
    reading across starting in the cell labelled X, and xn ... downwards"). One letter then names lights of several lengths, one over
    the other, and no bar says where any ends."""
    return puzzle.get("lightPaths") == "line" and "board" not in puzzle and "openGrid" not in puzzle and by_letter(puzzle.get("squareLabels")) \
        and all(MEASURED.fullmatch(e.get("label") or "") for e in puzzle["entries"])


def length_faults(puzzle):
    """What is wrong with the lights of a `measured` page: one of another length than its name says, one whose letter is not in its
    first square, or a capital for a light down, a small letter for one across."""
    out = []
    for e in puzzle["entries"] if measured(puzzle) else ():
        letter, long = MEASURED.fullmatch(e["label"]).groups()
        rows, x, y = puzzle["squareLabels"], e["position"]["x"], e["position"]["y"]
        if int(long) != e["length"]:
            out.append(f"{e['label']}: it has {e['length']} squares")
        if not (y < len(rows) and x < len(rows[y]) and letter in names(rows[y][x])):
            out.append(f"{e['label']}: {letter} is not printed in its first square")
        if e.get("cells") or (e["direction"] == "across") != letter.isupper():
            out.append(f"{e['label']}: a capital is for a light across, a small letter for one down")
    return out


def half(entry):
    """The number with a half that names the light, "3½", or None."""
    label = entry.get("label") or ""
    return label if HALF.fullmatch(label) else None


def value(printed):
    """A printed number, "3" or "3½", as one to sort and compare by: 3 or 3.5."""
    return int(printed[:-1]) + 0.5 if HALF.fullmatch(printed) else int(printed)


def written(number):
    """`value` undone: "3½" of 3.5."""
    return f"{int(number)}½" if number != int(number) else str(number)


def place(entry):
    """Where the light stands in its list: its number, or as printed where that has a half, 3.5 for "3½"."""
    return value(half(entry) or str(entry["number"]))


def cased(rows):
    """Whether capitals are across lights' and small letters down ones': some square prints one of each, or one letter
    stands as a capital in one square and small in another (Listener 2421)."""
    every = {name for row in rows for text in row for name in names(text)}
    return any(len(names(text)) == 2 for row in rows for text in row) or any(
        name.swapcase() != name and name.swapcase() in every and not GREEK.fullmatch(name) for name in every)


#: A preamble that counts the lights of two squares the page prints no letter or clue for (Listener 1982, "There are eight unclued
#: lights of 2 digits").
TOLD_PAIRS = re.compile(r"\b(\d{1,2}|%s)\s+unclued\s+lights\s+of\s+(?:2|two)\s+(?:digits|figures|letters)\b"
                        % "|".join(enumeration.NUMBER_WORDS), re.IGNORECASE)


def told_pairs(preamble):
    """How many lights of two squares with no clue the `preamble` counts (TOLD_PAIRS), 0 where it counts none."""
    m = TOLD_PAIRS.search(preamble or "")
    return 0 if m is None else int(m[1]) if m[1].isdigit() else enumeration.NUMBER_WORDS[m[1].lower()]


def name_of(rows, y, x, way):
    """The name `rows` prints for the light that runs `way` from the square (y, x), or None."""
    said = names(rows[y][x])
    if numbered(rows):
        return said[0] if said and way == "down" else None
    if cased(rows) and len(said) == 2:
        said = said[:1] if way == "across" else said[1:]
    elif cased(rows):
        said = [name for name in said if HALF.fullmatch(name) or GREEK.fullmatch(name) or name.isupper() == (way == "across")]
    return said[0] if said else None


def numbers(rows):
    """{(y, x): the `number` of a light that starts there}: the one printed, or ours for a lettered square."""
    at = [(y, x, text) for y, row in enumerate(rows) for x, text in enumerate(row) if text]
    out = {(y, x): int(figures(text)) for y, x, text in at if figures(text)}
    last = max(out.values(), default=0)
    out.update({(y, x): last + k for k, (y, x, _) in enumerate(((y, x, t) for y, x, t in at if names(t) and not figures(t)), 1)})
    return out


#: A page whose every letter is of a light across and one down, which its one clue defines in either order (Listener 4260).
EACH_WAY = re.compile(r"\bEach\s+clue\s+is\s+actually\s+an\s+across\s+clue\s+and\s+a\s+down\s+clue\s+side\s+by\s+side\b", re.IGNORECASE)


def repeat_faults(puzzle, twice, lights):
    """What is wrong with the letters `twice` that stand in more squares than one. The paper prints one so where two lights are the
    same number, and a clue that cites it is of both (Listener 995, whose two lights d are each 35): `repeatedLetters` lists them, and
    the lights of one go the same way, are as long, and have the same solution. Where the preamble makes each clue one across
    and one down (EACH_WAY), they are one each way, as long, with solutions of their own."""
    said, out = puzzle.get("repeatedLetters") or [], []
    if odd := sorted(set(twice) - set(said)):
        out.append(f"squareLabels prints {odd[0]!r} in two squares")
    if odd := sorted(set(said) - set(twice)):
        out.append(f"`repeatedLetters` has {odd[0]!r}, which squareLabels does not print twice")
    if EACH_WAY.search(puzzle.get("preamble") or ""):
        for name in sorted(set(said) & set(twice)):
            ways = sorted((way, len(cells)) for way, cells in lights if name_of(puzzle["squareLabels"], *cells[0], way) == name)
            if [way for way, _ in ways] != ["across", "down"] or ways[0][1] != ways[1][1]:
                out.append(f"the lights {name!r} are not one across and one down, as long as each other")
        return out
    for name in sorted(set(said) & set(twice)):
        if len({(way, len(cells)) for way, cells in lights if name_of(puzzle["squareLabels"], *cells[0], way) == name}) > 1:
            out.append(f"the lights {name!r} are not alike in way and length, so they are not one number")
        if len({e["solution"] for e in puzzle["entries"] if e.get("label") == name and e.get("solution")}) > 1:
            out.append(f"the lights {name!r} have different solutions")
    return out


def faults(puzzle, lights):
    """What is wrong with the letters printed in a puzzle's squares and the labels taken from them. `lights`: [(way, [(y, x)])]
    of its grid's lights, those of one square (`oneSquareLights`) too, but for those listed as unnumbered or unclued. An entry that
    is `unnumbered` is a light of three squares or more that the page prints neither a number nor a letter for (Listener 1707), and
    no other may be without."""
    rows, out = puzzle["squareLabels"], []
    if odd := [text for row in rows for text in row if text and not text.isdigit() and not names(text)]:
        return [f"squareLabels has {odd[0]!r}, which is neither a number nor the letters of a light"]
    stray = [(y, x, text) for y, row in enumerate(rows) for x, text in enumerate(row)
             if text and (text != coordinate(y, x) if puzzle.get("coordinateNames") else COORDINATE.fullmatch(text))]
    if stray:
        y, x, text = stray[0]
        return [f"squareLabels has {text!r} at {coordinate(y, x)}: a square is named by where it stands only on a `coordinateNames` page"]
    if other := [key for key in ("numberedParts", "numbersInside") if key in puzzle]:
        return [f"letters in squareLabels go with no {other[0]}"]
    said = [int(figures(text)) for row in rows for text in row if figures(text)]
    if said != list(range(1, len(said) + 1)):
        out.append("the numbers of squareLabels do not run 1, 2, 3 ... in reading order")
    every = [name for row in rows for text in row for name in names(text)]
    if stray := [name for name in every if HALF.fullmatch(name) and int(name[:-1]) > len(said)]:
        out.append(f"squareLabels prints {stray[0]!r}, and no number {stray[0][:-1]}")
    out += repeat_faults(puzzle, sorted({name for name in every if every.count(name) > 1}), lights)
    starts = [cells[0] for _, cells in lights]
    if both := [names(rows[y][x])[0] for y, x in starts if starts.count((y, x)) == 2 and cased(rows)
                and len(names(rows[y][x])) == 1 and GREEK.fullmatch(names(rows[y][x])[0])]:
        out.append(f"{both[0]!r} stands alone where a light starts each way, and does not say which it names")
    used = {name_of(rows, *cells[0], way) for way, cells in lights}
    if idle := [name for name in every if name not in used]:
        out.append(f"no light starts at the letter {idle[0]!r}")
    nameless = {(e["direction"], e["position"]["y"], e["position"]["x"]) for e in puzzle["entries"] if "unnumbered" in e}
    pairs, told = sum(len(cells) == 2 and (way, *cells[0]) in nameless for way, cells in lights), told_pairs(puzzle.get("preamble"))
    if pairs and told and pairs != told:
        out.append(f"the preamble counts {told} unclued lights of two squares, and {pairs} are `unnumbered`")
    for way, cells in lights:
        if (way, *cells[0]) in nameless:
            if name_of(rows, *cells[0], way) or rows[cells[0][0]][cells[0][1]].isdigit() or len(cells) < (2 if told else 3):
                out.append(f"the {way} light at row {cells[0][0] + 1}, column {cells[0][1] + 1} is `unnumbered`, and has a name or is a run of two")
        elif not (figures(rows[cells[0][0]][cells[0][1]]) and not (way == "down" and numbered(rows))) and not name_of(rows, *cells[0], way):
            out.append(f"the {way} light at row {cells[0][0] + 1}, column {cells[0][1] + 1} has neither a number nor a letter")
    for e in puzzle["entries"]:
        name = name_of(rows, e["position"]["y"], e["position"]["x"], e["direction"])
        if name and e.get("label") != name:
            out.append(f"{e['number']}-{e['direction']}: label {e.get('label')!r}, where its first square prints {name!r}")
    return out
