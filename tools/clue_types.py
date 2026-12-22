#!/usr/bin/env python3
"""The closed list of clue types, read from tools/data/clue_types.json.

An annotation's `type` is an array of these names, in the order the devices
are applied. app.js reads the same file (embedded in the index by
tools/fetch_puzzle.py --reindex), so the list exists once.

A `letter_selection` says which letters on the block that keeps them, as
`select`: one of SELECT_WORDS, or an int n for "the nth letter".
"""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parent / "data" / "clue_types.json"
DATA = json.loads(PATH.read_text(encoding="utf-8"))
TYPES = {t["name"]: t for t in DATA["types"]}
NAMES = tuple(TYPES)
FAMILIES = DATA["families"]
SELECT_WORDS = ("first", "last", "middle", "outer", "alternate", "regular", "prime")

# Shown when a type matches no family.
FALLBACK_FAMILY = {"name": None, "label": "Wordplay",
                   "blurb": "The clue has a definition at one end and wordplay at the other."}


def label(name):
    return TYPES[name]["label"]


def labels(types):
    """A type array as a reader would say it: "charade + letter selection"."""
    return " + ".join(label(t) for t in types or ())


def families_of(types):
    """Every family the types use, in FAMILIES' precedence order."""
    used = {TYPES[t]["family"] for t in types or () if t in TYPES}
    return [f for f in FAMILIES if f["name"] in used]


def family_of(types):
    """The dominant family: the first of families_of, or the fallback."""
    return (families_of(types) or [FALLBACK_FAMILY])[0]


def valid_select(v):
    return v in SELECT_WORDS or (isinstance(v, int) and not isinstance(v, bool) and 2 <= v <= 20)


def family_hits(puzzle):
    """{family name: annotated entries using it} for one puzzle view: per
    annotated entry, one hit for every family its types use. A puzzle that is
    not a cryptic (tools/puzzle_style.py) has none: its definitions are not a
    cryptic's. fetch_puzzle.index_row carries this on the row, and the index
    writer sums the rows into each family's `n` (with_counts): the file holds
    no count, so there is none to go stale."""
    import puzzle_style
    hits = {}
    if puzzle_style.is_straight(puzzle):
        return hits
    for e in puzzle.get("entries") or ():
        types = (e.get("annotation") or {}).get("type")
        if isinstance(types, list):
            # In the order named, not a set's: the index is compared byte for byte, and a set's order is each process's own.
            for fam in dict.fromkeys(TYPES[t]["family"] for t in types if t in TYPES):
                hits[fam] = hits.get(fam, 0) + 1
    return hits


def with_counts(rows):
    """The clue types as the index carries them: DATA with each family's `n`
    the sum of the rows' `famHits`."""
    seen = {f["name"]: 0 for f in FAMILIES}
    for row in rows:
        for fam, k in (row.get("famHits") or {}).items():
            seen[fam] += k
    return {**DATA, "families": [{**f, "n": seen[f["name"]]} for f in FAMILIES]}


if __name__ == "__main__":
    for f in FAMILIES:
        print(f"{f['label']}: {', '.join(t for t in NAMES if TYPES[t]['family'] == f['name'])}")
