"""The rows of tools/data/preambles.json and how one goes on a puzzle, for the
filers that build a puzzle with its row and for tools/file_preambles.py, which
says what a row holds."""
import functools
import json

import preamble_grants
import puzzle_paths

DATA = puzzle_paths.ROOT / "tools" / "data" / "preambles.json"


@functools.cache
def held():
    """Every row, by puzzle id."""
    return json.loads(DATA.read_text(encoding="utf-8"))


def read_further(puzzle, row):
    """Whether `puzzle`'s own reading holds every grant of `row` for the same words, and so stands: the file is where a
    reading lives, and a later one (tools/read_preamble.py --missing) adds to it there and nowhere else. The row's grants are
    the least the file may hold; `[]` is none. To take a grant back, edit the file as well as the row."""
    held = puzzle.get("preambleGrants")
    return (held is not None and all(puzzle.get(k) == row[k] for k in ("preamble", "preambleReport") if row.get(k))
            and all(g in held for g in row.get("preambleGrants") or []))


def apply(puzzle, row):
    """`puzzle` with `row`'s preamble, themeClue, preambleGrants, noteNames and numberBases on it, and whether it changed."""
    out = dict(puzzle)
    for key in ("preamble", "preambleReport", "themeClue", "preambleGrants", "noteNames", "numberBases"):
        # [] is a preambleGrants too: read, and grants nothing.
        if (key in row and not read_further(puzzle, row)) if key == "preambleGrants" else row.get(key):
            out[key] = row[key]
    if row.get("cluesUnplaced"):
        out["cluesUnplaced"] = True
    if out.get("preamble"):
        out.pop("preambleReport", None)
    if preamble_grants.stated(out) or out.get("themeClue"):
        out.pop("awaitsPreamble", None)
    return out, out != puzzle
