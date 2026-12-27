#!/usr/bin/env python3
"""File the setter's instructions a puzzle was filed without.

    python3 tools/file_preambles.py [--dry-run] [ID ...]

tools/data/preambles.json holds, per puzzle id, the `preamble` (and/or the
`themeClue`, with the `preambleGrants` that quote it: tools/preamble_grants.py)
to put on its file, with the `source` it was read from, and
`cluesUnplaced` for a prize whose clues carry no grid numbers (fetch_puzzle.convert
reads it too). A themed
puzzle filed from a blog post or a page that left the paper's note off cannot
be explained by an annotator, which withdraws it (tools/failed_inputs.py
triage annotate). The note is in the blog's quotation of it
("The preamble told us that ..."), in the paper's printable copy, or in the
puzzle's own theme clue.

A puzzle still held as its clues alone (tools/clues_only.py) takes the same
rows: its record's `preamble` is what the grid puzzle built from it carries.

The wording is the setter's, as the source prints it: only the source's own
interpolations (a blogger's bracketed gloss, an overprint's doubled word) are
dropped, and `source` says where. A preamble already on the file is replaced
only by a different one here, since this table is the corrected reading.
Writing goes through write_puzzle_file, which drops `awaitsPreamble` once a
preamble is filed and clears the stale annotations of any changed clue text;
a `themeClue` ends the wait the same way (below).

tools/failed_inputs.py releases a withdrawn puzzle when its inputs change, and
`preamble` and `themeClue` are among them, so filing either releases it.
"""
import argparse
import json
import sys

import clues_only
import preamble_grants
import puzzle_paths
from puzzle_write import write_puzzle_file
from puzzle_io import read_puzzle_file

DATA = puzzle_paths.ROOT / "tools" / "data" / "preambles.json"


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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="*", help="only these puzzles (default: every row)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    changed, same, missing = [], [], []
    for pid in args.ids or rows:
        path = puzzle_paths.find(pid)
        held = path is None and clues_only.find(pid)
        if path is None and not held:
            missing.append(pid)
            continue
        record = read_puzzle_file(path) if path else clues_only.read(pid)
        if record is None:
            missing.append(pid)
            continue
        puzzle, moved = apply(record, rows[pid])
        if not moved:
            same.append(pid)
            continue
        if not args.dry_run:
            if path:
                write_puzzle_file(path, puzzle)
            else:
                clues_only.write(puzzle)
        changed.append(pid)
    print(f"{'would change' if args.dry_run else 'changed'} {len(changed)}: {' '.join(changed)}")
    if same:
        print(f"already as filed {len(same)}: {' '.join(same)}")
    if missing:
        print(f"no puzzle file here {len(missing)}: {' '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
