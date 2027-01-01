"""An open page whose solver adds the blocks (`openGrid` `plain` with `blocksToAdd`, no bars), filed from its printed solution.

The page prints an empty grid, so the blocks its solution prints cannot be the puzzle's own. They are the solved blocks, and are taken
only where everything the page says of them holds (`faults`):

- the pattern: "lie symmetrically about the vertical and horizontal axes", and how many there are, a number or letters that
  stand for one ("The ta blocked cells", Listener 2997);
- mines: "This digit counts the number of mines in the adjacent squares" (Listener 3710), for every digit printed;
- the clues: the runs of two squares or more that the blocks leave are the lights, one for each clue of the Across and of the Down list
  and none over, each as long as its clue counts. A list with numbers names its lights as any grid's are numbered (2997). One "clued in
  numerical order" has the lights from the least number up, and a clue that says "twice" has two alike (3710);
- the sums, where the note printed with the solution gives the letters' values: each clue whose letters it gives comes to its light.

A page that says none of this of its lights' order is refused: nothing tells which clue a light answers.

`blacks(puzzle, grids)` reads the blocks off the readers' grids, `answers(puzzle, held, notes)` gives each clue line its light.
"""
import re
from itertools import groupby

import fleet
import lettered_sums

AXES = re.compile(r"\bblocked (?:cells|squares) lie symmetrically about the vertical and horizontal axes\b", re.I)
#: "The ta blocked cells": how many, in figures or in letters that stand for numbers
MANY = re.compile(r"\bThe (\d+|[a-z]{1,3}) blocked (?:cells|squares)\b")
MINES = re.compile(r"\bmines will be represented by blocked squares\b.*?\bcounts the number of mines in the adjacent squares\b", re.I | re.S)
IN_ORDER = re.compile(r"\bentries across and down are clued in numerical order\b", re.I)
BASE = re.compile(r"\bintegers expressed (?:to|in) base (\d)\b", re.I)
NO_ZERO = re.compile(r"\bno (?:light|entry) begins with a (?:zero|0)\b", re.I)
#: The count after a clue, in figures or in a letter that stands for one, and how many lights share it: "def (m)", "CK (2; twice)"
COUNT = re.compile(r"\s*\((\d+|[a-z])(?:;\s*(twice|three times))?\)\s*$")
TIMES = {None: 1, "twice": 2, "three times": 3}
#: The values the note beside the solution gives: "a 7, b 11, f23," or "K=2, E=3;"
VALUE = re.compile(r"(?<![\w/])([A-Za-z]) ?=? ?(\d+)(?=[,.;\n]|$)")
#: A light named in a sum, its number in letters: "aA", "(n+p)A", "(tv)D"
LIGHT = re.compile(r"(?:([a-z])|\(([a-z](?:\s*(?:\+\s*)?[a-z])*)\))([AD])")


def stated(puzzle):
    """Whether `puzzle` is such a page."""
    return (puzzle.get("openGrid") or {}) == {"way": "plain"} and puzzle.get("blocksToAdd") is True and "bars" not in puzzle


def printed(puzzle):
    """Whether the blocks of `puzzle` are those its printed solution shows: a stated() page, or one of a fleet of ships."""
    return stated(puzzle) or fleet.stated(puzzle)


def blacks(puzzle, grids):
    """The (x, y) of the squares black in every one of `grids` (each a reader's rows, "#" a black), or an empty set where two differ."""
    dark = {frozenset((x, y) for y, row in enumerate(grid) for x, ch in enumerate(row) if ch == "#") for grid in grids}
    return set(dark.pop()) if printed(puzzle) and len(dark) == 1 else set()


def values(notes):
    """{letter: number} that every one of `notes` gives, each letter once."""
    out = [dict(found) if len(dict(found)) == len(set(found)) else {} for found in (VALUE.findall(note or "") for note in notes)]
    return {ch: int(n) for ch, n in out[0].items() if all(one.get(ch) == n for one in out)} if out else {}


def lights(puzzle, black):
    """{"across", "down": {number: its squares}}: the runs of two squares or more between `black`, numbered as any grid's."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lines = {"across": [[(x, y) for x in range(cols)] for y in range(rows)], "down": [[(x, y) for y in range(rows)] for x in range(cols)]}
    runs = {way: [run for line in some for dark, part in groupby(line, key=black.__contains__) if not dark and len(run := list(part)) > 1]
            for way, some in lines.items()}
    number = {at: n for n, at in enumerate(sorted({run[0] for some in runs.values() for run in some}, key=lambda c: c[::-1]), 1)}
    return {way: {number[run[0]]: run for run in some} for way, some in runs.items()}


def pattern_faults(puzzle, held, known):
    """What the preamble says of the blocks and `held` ({(x, y): figure, "" a block}) does not do."""
    said, black = puzzle.get("preamble") or "", {at for at, ch in held.items() if not ch}
    cols, rows, out = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"], []
    if AXES.search(said) and not {(cols - 1 - x, y) for x, y in black} == black == {(x, rows - 1 - y) for x, y in black}:
        out.append("the blocks are not symmetrical about both axes, and the preamble says they are")
    if many := MANY.search(said):
        want = worked(many[1], known)
        if want != len(black):
            out.append(f"{len(black)} blocks, and the preamble has {many[1]} ({'no value for it in the note' if want is None else want})")
    if MINES.search(said):
        out += [f"the {ch} at row {y + 1} column {x + 1} has {near} mines around it" for (x, y), ch in held.items() if ch and ch != str(
            near := sum((x + dx, y + dy) in black for dx in (-1, 0, 1) for dy in (-1, 0, 1)))]
    return out


def worked(text, known, run=None):
    """The number the sum `text` comes to, or None where it is no sum of what is `known`. `run`, {way: {number: light's value}}, is for a light
    it names."""
    def light(m):
        number = worked(m[1] or m[2], known)
        value = ((run or {}).get("across" if m[3] == "A" else "down") or {}).get(number)
        if value is None:
            raise lettered_sums.NoSum(text)
        return f"({value})"
    try:
        text = LIGHT.sub(light, text) if run else text
        return lettered_sums.work(text, known)
    except (lettered_sums.NoSum, KeyError, IndexError):
        return None


def said_of(item):
    """(its sum, its count as printed, how many lights share it) of a clue line."""
    clue = item.get("clue") or {}
    text, count = clue.get("text") or "", clue.get("enumeration")
    m = None if count else COUNT.search(text)
    return (text[:m.start()], m[1], TIMES[m[2]]) if m else (text, count, 1)


def answers(puzzle, held, notes, lines):
    """({line id: its light's figures}, None), or (None, why), of a stated() page whose printed solution holds `held` ({(x, y): figure, "" a
    block}) with `notes` printed by it, one a reader. `lines`: [(line id, item, "across" or "down")], the clues in order."""
    known, preamble = values(notes), puzzle.get("preamble") or ""
    if why := pattern_faults(puzzle, held, known):
        return None, why[0]
    laid = {way: {n: "".join(held[at] for at in run) for n, run in some.items()}
            for way, some in lights(puzzle, {at for at, ch in held.items() if not ch}).items()}
    if NO_ZERO.search(preamble) and (bad := [word for some in laid.values() for word in some.values() if word[0] == "0"]):
        return None, f"{bad[0]} begins with a 0, and the preamble says none does"
    base = int(m[1]) if (m := BASE.search(preamble)) else 10
    if any(int(ch) >= base for ch in held.values() if ch):
        return None, f"a figure of base {base} is out of it"
    out, order = {}, IN_ORDER.search(preamble)
    for way, some in laid.items():
        mine = [(cid, item, *said_of(item)) for cid, item, at in lines if at == way]
        if order:
            words = [(word, len(list(alike))) for word, alike in groupby(sorted(some.values(), key=lambda word: int(word, base)))]
            if len(words) != len(mine):
                return None, f"the blocks leave {len(words)} numbers {way}, and {len(mine)} clues ask for one"
            given = words
        else:
            if [item.get("label") for _, item, *_ in mine] != [str(n) for n in sorted(some)]:
                return None, f"the blocks leave lights {', '.join(map(str, sorted(some)))} {way}, and the clues are not numbered so"
            given = [(some[n], 1) for n in sorted(some)]
        for (cid, item, _, count, times), (word, many) in zip(mine, given, strict=True):
            size = worked(count, known) if count else None
            if size != len(word) or many != times:
                return None, f"{cid} has {word} {many} times, and its clue counts {count or 'nothing'}{f' ({size})' if size is not None else ''} {times} times"
            out[cid] = word
    run = {way: {n: int(word, base) for n, word in some.items()} for way, some in laid.items()}
    for cid, item, _ in lines:
        total = worked(said_of(item)[0], known, run)
        if total is not None and total != int(out[cid], base):
            return None, f"{cid}: {said_of(item)[0]} is {total}, and its light is {out[cid]}"
    return out, None
