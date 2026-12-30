"""The `openGrid` puzzles (docs/PUZZLE_FORMAT.md): the page prints where an answer starts, or less, and leaves the way it
runs to the solver, so no light can be filed. The entries are the rows of squares, which hold the letters and carry no
clue, and every clue is a line of `offGrid` that no entry names. `way`, where the page says it or a solve proves it, is how a line reads from
the square its label is printed in (a letter after the number only tells its clues apart), and a solved line is held to
it. A `plain` one (an Azed "Carte Blanche") prints an empty diagram, no bar, block or number, for answers that run across
or down as their list's heading says; an `either` one is as empty, and its list does not say which way (Listener 3482). On a `value` one
an answer goes in as the one letter its numbers work out to (value_letter)."""
import re

from full_squares import parts
from groups import cells, off_grid

#: The step (x, y) to each touching square.
STEPS = [(dx, dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy]
WAYS = ("straight", "stairs", "touching", "plain", "either", "value")
#: The ways a solve may prove on a page that says none: each lays an answer from its number in a set shape. `touching`
#: bends wherever the fill's own letters suit it, so a fill reading that way proves nothing.
PROVABLE = ("straight", "stairs")
#: The ways of a page whose diagram is empty.
EMPTY = ("plain", "either")


def way_of(puzzle):
    """How the page says an answer runs from its number: one of WAYS, or None where it says neither."""
    said = puzzle.get("openGrid")
    return said.get("way") if isinstance(said, dict) else None


def row_entries(rows):
    """The entries of a grid typed as `rows`: each run of open squares along a row, cut at blocks and at printed bars."""
    entries = []
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            if row[x] == "#":
                x += 1
                continue
            start = x
            while row[x] not in "r+" and x + 1 < len(row) and row[x + 1] != "#":
                x += 1
            x += 1
            entries.append({"number": len(entries) + 1, "direction": "across", "position": {"x": start, "y": y},
                            "length": x - start, "clue": {"lines": []}, "solution": None})
    return entries


def reads(letters, size, start, answer, way):
    """Whether `answer` reads from the square `start` of `letters` {(x, y): letter}: in one straight line, on at the
    opposite edge of the `size` (cols, rows) grid, right one square and down one in turn (`stairs`, which stops at an
    edge), or from square to touching square, none used twice."""
    cols, rows = size

    def step(at, by):
        return (at[0] + by[0]) % cols, (at[1] + by[1]) % rows
    if letters.get(start) != answer[0]:
        return False
    if way == "straight":
        for by in STEPS:
            at = start
            for ch in answer[1:]:
                at = step(at, by)
                if letters.get(at) != ch:
                    break
            else:
                return True
        return False
    if way == "stairs":
        x, y = start   # right first: k // 2 squares down and the rest of k to the right after k steps
        return all(letters.get((x + k - k // 2, y + k // 2)) == ch for k, ch in enumerate(answer))

    def go(at, i, used):
        return i == len(answer) or any(
            letters.get(to) == answer[i] and to not in used and go(to, i + 1, used | {to})
            for to in ((at[0] + dx, at[1] + dy) for dx, dy in STEPS))
    return go(start, 1, {start})


def value_letter(answer):
    """The letter a `value` line is entered as, or None. Listener 3473: its answer is one of eight letters and then one of
    four; with A=1, B=2 ... the sums of the longer one's two halves are multiplied, divided by the shorter one's sum, and
    the result is a letter again (A=1, 27, 53 ...)."""
    if len(answer) != 12 or not answer.isalpha():
        return None
    first, second, by = (sum(ord(ch) - ord("A") + 1 for ch in answer[i:i + 4]) for i in (0, 4, 8))
    whole, rest = divmod(first * second, by)
    return None if rest else chr(ord("A") + (whole - 1) % 26)


def along(letters, answer):
    """Whether `answer` reads along the chain of `letters`, on from its end to its start, forwards or backwards, in
    squares next to one another or in every other one."""
    n = len(letters)
    return len(answer) <= n and any(
        all(letters[(at + by * i) % n] == ch for i, ch in enumerate(answer)) for by in (1, 2, -1, -2) for at in range(n))


def headings(puzzle):
    """[(line, "across", "down" or None)]: each line of `offGrid` with the list it is printed in."""
    out, at = [], None
    for item in puzzle.get("offGrid") or []:
        at = item.get("heading") or at
        out.append((item, at.lower() if at and at.lower() in ("across", "down") else None))
    return out


def plain_faults(puzzle):
    """What is wrong with an `openGrid` whose way is `plain` or `either`: the page prints nothing in the grid, each line is
    in the Across or the Down list (`plain`) or under neither heading, and in a solved puzzle it reads along a row or down a
    column, past any square the setter leaves empty (`fullSquares`)."""
    out, way = [], way_of(puzzle)
    names = [name for row in puzzle["squareLabels"] for name in row]
    # The clues of an `either` page may call the squares by number: then each has its own, in reading order.
    counted = way == "either" and names == [str(n) for n in range(1, len(names) + 1)]
    if "bars" in puzzle or any(names) and not counted:
        out.append(f"openGrid {way}: the page prints an empty grid, so no bars and no squareLabels")
    lines, entries = headings(puzzle), puzzle["entries"]
    if way == "either":
        if any(at for _, at in lines):
            out.append("openGrid either: a list headed Across or Down says which way its answers run")
    elif lost := [k for k, (_, at) in enumerate(lines, 1) if not at]:
        out.append(f"openGrid plain: lines in neither an Across nor a Down list: {lost[:5]}")
    if out or not all(e.get("solution") for e in entries):
        return out
    letters = {sq: ch for e in entries for sq, ch in zip(cells(e), parts(e))}
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    runs = {"across": ["".join(letters.get((x, y), " ") for x in range(cols)) for y in range(rows)],
            "down": ["".join(letters.get((x, y), " ") for y in range(rows)) for x in range(cols)]}
    runs[None] = runs["across"] + runs["down"]
    return [f"openGrid: line {k}: {item['solution']} does not read {at or 'across or down'} in the grid"
            for k, (item, at) in enumerate(lines, 1)
            if item.get("solution") and not any(item["solution"] in run for run in runs[at])]


def starts(puzzle):
    """{label: the squares it is printed in} of each line of `offGrid`."""
    at = {}
    for y, row in enumerate(puzzle["squareLabels"]):
        for x, name in enumerate(row):
            if name:
                at.setdefault(name, []).append((x, y))
    # "6a" and "6b" are two clues of the one printed 6: a lettered label reads from its number's square.
    return {item.get("label"): at.get(item.get("label")) or at.get(re.sub(r"(?<=\d)[a-z]$", "", item.get("label") or ""), [])
            for _, item in off_grid(puzzle)}


def proved_way(puzzle):
    """The way of a solved `openGrid` that says none: the one of PROVABLE by which every line reads from its number, where
    the lines cross as much as once each. None where no way fits, both do, a letter or an answer is missing, or the lines
    cross too little to check one another."""
    lines = [item.get("solution") for _, item in off_grid(puzzle)]
    if way_of(puzzle) or not lines or not all(lines) \
            or any(len(e.get("solution") or "") != e["length"] for e in puzzle["entries"]) \
            or sum(map(len, lines)) - sum(e["length"] for e in puzzle["entries"]) < len(lines):
        return None
    fits = [way for way in PROVABLE if not faults({**puzzle, "openGrid": {"way": way}})]
    return fits[0] if len(fits) == 1 else None


def faults(puzzle):
    """What is wrong with an `openGrid` puzzle: its entries are the runs of its rows and name no line, its numbered lines
    are printed in the grid, and a solved line reads from its number the `way` the page says."""
    if "openGrid" not in puzzle:
        return []
    names = puzzle.get("squareLabels")
    if puzzle.get("lightPaths") != "line" or puzzle.get("looseClues") is not True or not names:
        return ["openGrid goes with lightPaths line, looseClues and squareLabels"]
    entries, out = puzzle["entries"], []
    if any((e.get("clue") or {}) != {"lines": []} or e["direction"] != "across" or "cells" in e for e in entries):
        out.append("openGrid: an entry is a row of squares, with no clue and no line")
    runs = {}
    for e in entries:
        runs.setdefault(e["position"]["y"], []).append((e["position"]["x"], e["length"]))
    if [e["number"] for e in entries] != list(range(1, len(entries) + 1)) or list(runs) != sorted(runs) \
            or any(x + n > u for row in runs.values() for (x, n), (u, _) in zip(row, row[1:])):
        out.append("openGrid: its rows are not numbered in reading order, each once")
    if way_of(puzzle) in EMPTY:
        return out + plain_faults(puzzle)
    way, start = way_of(puzzle), starts(puzzle)
    if way and (lost := [label for label, squares in start.items() if len(squares) != 1]):
        out.append(f"openGrid: lines that read from their number, and none or two such numbers printed: {lost[:5]}")
    if out or not way or not all(e.get("solution") for e in entries):
        return out
    letters = {sq: ch for e in entries for sq, ch in zip(cells(e), e["solution"])}
    if way == "value":
        return [f"openGrid: {item['label']}: {item['solution']} works out to {value_letter(item['solution'])}, and its "
                f"square holds {letters.get(start[item['label']][0])}" for _, item in off_grid(puzzle)
                if item.get("solution") and value_letter(item["solution"]) != letters.get(start[item["label"]][0])]
    size = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    return [f"openGrid: {item['label']}: {item['solution']} does not read from its number in the grid"
            for _, item in off_grid(puzzle)
            if item.get("solution") and not reads(letters, size, start[item["label"]][0], item["solution"], way)]
