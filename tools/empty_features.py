#!/usr/bin/env python3
"""Give the empty `features` block to every hinted clue that has none, which is what a features backfill's
"nothing to change" means.

    python3 tools/empty_features.py ID        # prints the clue ids written, exit 0

The `features` backfill (tools/prereset_backfill.sh, field `features`) asks the model to add misdirectedWord,
joke and aptDefinition to each hinted clue that lacks the block. A clue with nothing to flag has the block
`{"aptDefinition": false}` (annotation.FEATURE_DEFAULTS: a written clue with no flag set), and a run asked only
to add what is there writes nothing for it and answers "nothing to change": independent-12429 22-across
(NONPERSON) stayed on the list through five paid runs, the same answer each. The block is no judgement of
the model's, so it is written here, in code, as annotate_check.mend_flag_features does for a flagged clue: for
the clues the validator would still warn "no features" on, after the run. tools/puzzle_worker.sh calls this
for a features backfill before it checks the file, so the file validates and ships like any run's.
"""
import sys

import annotation
import puzzle_integrity
from fetch_puzzle import resolve_puzzle
from puzzle_write import write_puzzle_file
from puzzle_io import read_puzzle_file
from reopen_answers import hint_holders

EMPTY = annotation.FEATURE_DEFAULTS


def mend(puzzle):
    """The ids of the clues given the empty block, in place: a hint that is written (not withheld) with no
    `features` key at all. A clue whose block exists, however it reads, is the validator's to judge."""
    done = []
    for cid, item in hint_holders(puzzle):
        ann = item.get("annotation")
        if isinstance(ann, dict) and ann and "withheld" not in ann and "features" not in ann:
            ann["features"] = dict(EMPTY)
            done.append(cid)
    return done


def main(argv):
    if len(argv) != 1:
        print(__doc__.strip())
        return 2
    path = resolve_puzzle(argv[0])
    puzzle = read_puzzle_file(path)
    done = mend(puzzle)
    if not done:
        return 0
    try:
        write_puzzle_file(path, puzzle)
    except puzzle_integrity.RefusedWrite:
        return 1
    print(" ".join(done))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
