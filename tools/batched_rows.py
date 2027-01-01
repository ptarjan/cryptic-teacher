"""A magic square whose clues come in batches, one to a row (`openGrid` way `batches`, Listener 1219, "Magic Square"). Each square takes a
whole number, some of them printed (`marked`), and each clue line under "Row A" leads to one of the other numbers of that row. Which square of the
row it goes in no clue says ("some gentle juggling"): the sums do.

The preamble says all of it, so `lay` gives the puzzle its form whoever files it, and `faults` holds a page to it: the numbers 1 to
the count of the squares, each once; every row, column and diagonal of one sum; the printed numbers where they stand; and the
answers of a row's clues just the numbers of the row that are not printed."""
import re

import groups
import numbered_places
import square_values

WAY = "batches"
#: The square as the preamble has it, and the numbers it takes.
MAGIC = re.compile(r"\bsquare, when correctly supplied with the numbers 1 to (\d+)\b[^.]*\bis a magic one\b", re.I)
#: The rows its clues come in.
BATCHES = re.compile(r"\bclues are given in batches for each of the rows ((?:[A-Z], )+[A-Z])\b", re.I)


def stated(puzzle):
    """The names of the rows, in order, of an open grid whose preamble says this of it, else None: as many numbers as squares, a name for
    each row, and a kind of `squaresHold` for those numbers."""
    said = puzzle.get("preamble") or ""
    said = said if isinstance(said, str) else " ".join(map(str, said))
    magic, rows, size = MAGIC.search(said), BATCHES.search(said), puzzle.get("dimensions") or {}
    if "openGrid" not in puzzle or not magic or not rows:
        return None
    names = rows[1].split(", ")
    n = len(names)
    return names if (size.get("cols"), size.get("rows"), int(magic[1])) == (n, n, n * n) and f"1 to {n * n}" in square_values.VALUES else None


def lay(puzzle):
    """Give a puzzle whose preamble says so this form: changed in place."""
    if names := stated(puzzle):
        puzzle["numeric"] = True
        puzzle[square_values.KEY] = f"1 to {len(names) ** 2}"
        puzzle["openGrid"] = {"way": WAY}


def batches(puzzle):
    """{heading: the ids of the clue lines under it}, in order; a line before the first heading is under ""."""
    out, under = {}, ""
    for cid, item in groups.off_grid(puzzle):
        under = item.get("heading") or under
        out.setdefault(under, []).append(cid)
    return out


def faults(puzzle):
    """What is wrong with a page of this way, or with its answers."""
    names = stated(puzzle)
    if not names:
        return [f"openGrid {WAY}: the preamble does not say a magic square with its clues in batches, a row each"]
    n = len(names)
    if puzzle.get(square_values.KEY) != f"1 to {n * n}":
        return [f"openGrid {WAY}: its squares hold the numbers 1 to {n * n}"]
    lines, out, given = batches(puzzle), [], {}
    for mark in puzzle.get("marked") or ():
        given[mark["x"], mark["y"]] = str(mark["text"])
    if list(lines) != [f"Row {name}" for name in names]:
        return [f"openGrid {WAY}: its clues are not under Row {names[0]} to Row {names[-1]}, in order"]
    for y, (name, ids) in enumerate(lines.items()):
        if len(ids) != (free := sum((x, y) not in given for x in range(n))):
            out.append(f"openGrid {WAY}: {name} has {len(ids)} clues for its {free} squares with no number printed")
    if [(groups.cells(e)) for e in puzzle["entries"]] != [[(x, y) for x in range(n)] for y in range(n)]:
        out.append(f"openGrid {WAY}: its lights are not its {n} rows")
    if out:
        return out
    held = {at: part for e in puzzle["entries"] if e.get("solution") for at, part in zip(groups.cells(e), (e.get("split") or "").split("/"))}
    out += [f"openGrid {WAY}: row {y + 1} column {x + 1} holds {held[x, y]}, and {text} is printed there"
            for (x, y), text in given.items() if held.get((x, y), text) != text]
    if len(held) == n * n and all(part.isdecimal() for part in held.values()):
        if why := numbered_places.magic_fault([int(held[x, y]) for y in range(n) for x in range(n)], False, "the grid"):
            out.append(f"openGrid {WAY}: {why}")
    items = dict(groups.off_grid(puzzle))
    for y, (name, ids) in enumerate(lines.items()):
        words = [items[cid].get("solution") or "" for cid in ids]
        row = [held[x, y] for x in range(n) if (x, y) in held and (x, y) not in given]
        if row and all(words) and sorted(words) != sorted(row):
            out.append(f"openGrid {WAY}: {name}'s clues are answered {', '.join(words)}, and its other squares hold {', '.join(row)}")
    return out
