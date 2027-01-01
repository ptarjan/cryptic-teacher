"""Squares the preamble names for the solver to complete "symbolically", where the printed solution draws a sign for the letter.

Listener 3596: the letters that clues leave out partly spell PLAT(H) and (H)UGHES, and "Their two names should be completed
symbolically at H6H7": the solution prints two hearts there, and each is the H of the answers that cross in it. A reader types a sign
`*`. `settled` gives the square its letter only where the crossing answers leave one, and refuses a sign anywhere else."""
import re
import string
from collections import defaultdict

import clash_symbols
import preamble_grants
from groups import cells

SIGN = "*"
STATED = re.compile(r"\bnames\s+should\s+be\s+completed\s+symbolically\s+at\s+((?:[A-Z]\d{1,2})+)\b")


def squares(puzzle):
    """The squares (x, y) the preamble names, by the letters and numbers on the grid's edges; none on any other page."""
    edges = puzzle.get("edgeLabels") or {}
    if "left" not in edges or "top" not in edges or not (said := STATED.search(preamble_grants.stated(puzzle))):
        return []
    left, top = edges["left"]["labels"], edges["top"]["labels"]
    named = re.findall(r"([A-Z])(\d+)", said[1])
    return [(top.index(x), left.index(y)) for y, x in named] if all(x in top and y in left for y, x in named) else []


def letter(puzzle, rows, at):
    """(the letter of the sign at `at` in a reader's `rows`, None), or (None, why). One letter alone makes a listed word of any light
    through the square, and each other light has the answer of that letter listed, or worked out from its clue in the file."""
    lights = [(e, cells(e)) for e in puzzle["entries"] if at in cells(e)]
    if len(lights) < 2:
        return None, "fewer than two answers cross there"
    words, solved, fits = clash_symbols.lexicon(), puzzle["solutions"].get("origin") == "model", defaultdict(int)
    for ch in string.ascii_uppercase:
        for entry, run in lights:
            word = "".join(ch if sq == at else rows[sq[1]][sq[0]] for sq in run)
            fits[ch] += word in words
    one = [ch for ch, many in fits.items() if many]
    if len(one) != 1:
        return None, f"{len(one)} letters there make a listed word of an answer that crosses it"
    for entry, run in lights:
        word = "".join(one[0] if sq == at else rows[sq[1]][sq[0]] for sq in run)
        if word not in words and not (solved and entry.get("solution") == word):
            return None, f"{word} is no listed word, and not the answer its clue was solved to"
    return one[0], None


def settled(puzzle, readings):
    """({reader: its grids, each sign typed `*` in a square the preamble names now its letter}, None), or (None, why)."""
    named, out, blank = squares(puzzle), {}, puzzle.get("blank")
    if not named:
        return readings, None
    for reader, grids in readings.items():
        out[reader] = []
        for grid in grids:
            rows = [list(row) for row in grid.get("grid") or ()]
            if not any(SIGN in row for row in rows):
                out[reader].append(grid)
                continue
            signs = {(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == SIGN}
            # a square the puzzle draws blank, which no light runs through, is as good as a block
            bare = {(x, y) for x, y in signs if blank and blank[y][x] != "."}
            signs -= bare
            for x, y in bare:
                rows[y][x] = "#"
            if signs != set(named):
                return None, f"{reader}: signs are typed at {sorted(signs)}, and the preamble names {sorted(named)}"
            found = {}
            for at in signs:
                found[at], why = letter(puzzle, [[str(ch).upper() for ch in row] for row in rows], at)
                if why:
                    return None, f"{reader}: the sign at row {at[1] + 1} column {at[0] + 1}: {why}"
            for (x, y), ch in found.items():
                rows[y][x] = ch
            out[reader].append({**grid, "grid": ["".join(row) for row in rows] if isinstance((grid.get("grid") or [""])[0], str) else rows})
    return out, None
