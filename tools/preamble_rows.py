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


def apply(puzzle, row):
    """`puzzle` with `row`'s preamble, themeClue and preambleGrants on it, and whether it changed."""
    out = dict(puzzle)
    for key in ("preamble", "preambleReport", "themeClue", "preambleGrants"):
        # [] is a preambleGrants too: read, and grants nothing.
        if row.get(key) or (key == "preambleGrants" and key in row):
            out[key] = row[key]
    if row.get("cluesUnplaced"):
        out["cluesUnplaced"] = True
    if out.get("preamble"):
        out.pop("preambleReport", None)
    if preamble_grants.stated(out) or out.get("themeClue"):
        out.pop("awaitsPreamble", None)
    return out, out != puzzle
