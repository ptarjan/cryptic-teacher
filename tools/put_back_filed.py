#!/usr/bin/env python3
"""Put back what an annotator may never change (validate_committed.HAND_FILED): each such field has one right value,
the filed one, so a puzzle whose file differs there is mended, not discarded with all its hints.

    python3 tools/put_back_filed.py ID|PATH ...

tools/annotate_check.py runs put_back() before it applies, and tools/puzzle_worker.sh runs this before it validates
what a run left. Clue and answer changes are not mended: the validator refuses those.
"""
import sys
from pathlib import Path

import puzzle_paths
import puzzle_schema
import validate_committed
from json_merge import puzzle_text, write_atomic
from puzzle_io import read_puzzle_file


def put_back(path):
    """The fields of the puzzle file at `path` set back to their filed values, the file rewritten when any was."""
    was = validate_committed.committed_top(path)
    if was is None:
        return []
    puzzle = read_puzzle_file(path)
    put = []
    for key in validate_committed.HAND_FILED:
        kept, filed = validate_committed.filed_value(key, was, puzzle)
        if kept:
            continue
        if filed is None:
            puzzle.pop(key, None)
        else:
            puzzle[key] = filed
        put.append(key)
    if put:
        # As it is, not through write_puzzle_file: its mends are not wanted here, and against the run's file it would
        # take a restored preambleGrants for one read from another preamble (keep_reading).
        write_atomic(path, puzzle_text(puzzle_schema.order(puzzle)))
    return put


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if argv else 2
    for name in argv:
        path = Path(name) if name.endswith(".json") else puzzle_paths.find(name)
        if path and path.exists() and (put := put_back(path)):
            print(f"put back as filed in {path.name}: {', '.join(put)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
