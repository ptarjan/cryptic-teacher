#!/usr/bin/env python3
"""Take back just the clues whose annotations fail validation, so the rest ship.

    python3 tools/drop_failed_clues.py ID

The burn used to throw out a whole puzzle's hints when one clue still failed
after its fix run (tools/puzzle_worker.sh _worker_finish). Here every error
that leads with its clues ("15A: ...", "3D,5A: ...", see
reopen_answers.named_clues) costs those clues the failing annotation and nothing
else: a clue that already had a committed hint gets that hint back (the redo
that failed must not eat good work), and a never-hinted one is blanked; the file is then checked again, up to three rounds, since a hint can fail
only once its neighbour is gone. A clue left without a hint is due again
(annotate_check.to_write), so the planner sends it later as a scoped tail.

Writes the file only when what is left holds a hint and every remaining error
is a clue left blank (the deploy's rules queue those, worker_verdict.only_blanks); on
any other failure (an error that names no clue, a puzzle-level one) the file
is untouched and the exit is 1. Prints the ids dropped; exit 0.
"""
import copy
import sys

import await_preamble
import provenance
import puzzle_integrity
import validate_annotations
from fetch_puzzle import resolve_puzzle
from puzzle_write import committed_copy, write_puzzle_file
from puzzle_io import read_puzzle_file
from reopen_answers import hint_holders, named_clues
import puzzle_schema

BLANK = await_preamble.BLANK
ROUNDS = 3


def drop(puzzle, named, committed=None, restored=None):
    """Take the failing annotation off each clue in `named` (a light's group and
    its alsoLeads and off-grid clues go with it), in place. A clue whose last
    committed hint exists gets that hint back, once (`restored` remembers which
    have been); only a never-hinted clue, or one whose committed hint fails as
    well, is left blank. Good work is never discarded."""
    old = dict(hint_holders(committed)) if committed else {}
    restored = restored if restored is not None else set()
    for cid, item in hint_holders(puzzle):
        if cid.split("/")[0] not in named:
            continue
        ann = (old.get(cid) or {}).get("annotation")
        if ann is not None and cid not in restored:
            item["annotation"] = copy.deepcopy(ann)
            restored.add(cid)
        else:
            item.pop("annotation", None)


def dropped_clues(path, puzzle, committed=False):
    """(puzzle, ids) with the failing clues put back to their last committed
    hint, or blanked when they had none (or it fails too); None when the errors
    are not all clues' own or nothing would be left to ship. `committed` is that
    earlier puzzle (None: there is none); by default it is HEAD's copy."""
    if committed is False:
        committed = committed_copy(puzzle)
    out, gone, restored = puzzle_schema.order(puzzle), set(), set()
    for _ in range(ROUNDS):
        errors = validate_annotations.run_errors(path, out)
        failing = [e for e in errors if not BLANK.match(e)]
        if not failing:
            return (out, gone) if gone and provenance.has_hints(out) else None
        named = named_clues(failing, out)
        if not named or not provenance.has_hints(out):
            return None
        drop(out, named, committed, restored)
        gone |= named
    return None


def main(argv):
    if len(argv) != 1:
        print(__doc__.strip())
        return 2
    path = resolve_puzzle(argv[0])
    got = dropped_clues(path, read_puzzle_file(path))
    if got is None:
        return 1
    puzzle, gone = got
    try:
        write_puzzle_file(path, puzzle)
    except puzzle_integrity.RefusedWrite:
        return 1
    print(" ".join(sorted(gone)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
