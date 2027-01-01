#!/usr/bin/env python3
# Does the shim's `annotated` stamp equal the index row's `annotated`?
#
#     python3 tests/test_shim_annotated_stamp.py
#
# The browser draws a puzzle from its own file before the index has its row
# (boot.js fastOpen) and reads this stamp instead of working the verdict out
# again, so the two must come from the one rule, puzzle_io.puzzle_is_annotated.
# Two slices (tests/_slices.py), each with every other puzzle of the sample.
import _slices; _slices.start(__file__, globals(), slices=2)
import json
import os
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import annotation
import _swept
import index_build
import puzzle_io
import shims
import shape_queue

STRIDE = 25
view_puzzle = annotation.view_puzzle


def loose_number_puzzle():
    """A number puzzle with no clue at any light: no hint is waited for, and it is still not annotated. The stamp, the
    count row and the index row must each say so (Listeners 2411 and 3169, which the sample may miss)."""
    puzzle = {"id": "listener-1", "number": 1, "date": "1999-01-01", "numeric": True,
              "dimensions": {"cols": 3, "rows": 1}, "solutions": {"origin": "official"},
              "entries": [{"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0},
                           "clue": {"lines": []}, "solution": "123"}]}
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "listener-1.json"
        f.write_text(json.dumps(puzzle), encoding="utf-8")
        said = {"shim": shims.browser_puzzle(puzzle)["annotated"], "count row": index_build.corpus_row(f)[1],
                "index row": index_build.index_row(f)["annotated"]}
    waiting = puzzle_io.unannotated_clues(puzzle)
    if waiting or any(v is not False for v in said.values()):
        sys.exit(f"a number puzzle with no clue to hint should be annotated nowhere: {said}, waiting on {len(waiting)}")


def main():
    loose_number_puzzle()
    # The re-annotation list stands still while this runs: its ~185 files are not statted again for every puzzle (16 s of 25).
    held = shape_queue.stamp()
    shape_queue.stamp = lambda: held
    mine, of = (int(x) for x in os.environ["CI_SLICE"].split("/"))
    files = sorted(index_build.puzzle_files())[::STRIDE][mine::of]
    bad = []
    seen = {True: 0, False: 0}
    # In CI a puzzle both were found to agree on is asked again when it, what they read of it or their code moves.
    kept = _swept.Kept(f"shim_annotated_stamp-{mine}", {"index_build": {"corpus_row"}, "shims": {"browser_puzzle"}, "puzzle_io": {"read_puzzle_file"}}, __file__)
    before = 0
    for f in files:
        key = kept.key(f, *index_build.index_row_deps(f, {"id": f.stem})) if kept.at else None
        if key in kept:
            seen[kept.get(key)] += 1
            before += 1
            continue
        # One read and one view of each file, handed to both.
        puzzle = puzzle_io.read_puzzle_file(f)
        view = view_puzzle(puzzle)
        puzzle_io.read_puzzle_view = index_build.read_puzzle_view = lambda path, view=view: view
        annotation.view_puzzle = lambda p, view=view: view
        row = index_build.corpus_row(f)[1]
        stamp = shims.browser_puzzle(puzzle).get("annotated")
        seen[row] += 1
        if stamp is not row:
            bad.append(f"{Path(f).name}: shim says {stamp!r}, index row says {row!r}")
        else:
            kept.put(key, row)
    if bad:
        sys.exit("shim annotated stamp disagrees with the index:\n" + "\n".join(bad))
    kept.save()
    print(f"ok: {len(files)} puzzles, {seen[True]} annotated, {seen[False]} not; {before} found so before, as they and the code are now")


if __name__ == "__main__":
    main()
