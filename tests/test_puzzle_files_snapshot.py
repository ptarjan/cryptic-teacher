#!/usr/bin/env python3
# puzzle_paths.puzzle_files(series) gives the same files from one held listing as from a walk of the tree for it.
#
#     python3 tests/test_puzzle_files_snapshot.py
import _path  # puts tools/ on sys.path
import tempfile
from pathlib import Path

import puzzle_paths

with tempfile.TemporaryDirectory() as d:
    puzzle_paths.PUZZLE_DIR = Path(d)
    for name in ("times/1950/times-1", "times/1950/times-20", "times/1951/times-3", "timesjumbo/2000/timesjumbo-1",
                 "sundaytel/1961/sundaytel-7", "times/1951/times-index"):
        f = Path(d) / f"{name}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("{}")
    asked = (("times",), ("timesjumbo",), ("sundaytel", "times"), ("none",))
    walked = [puzzle_paths.puzzle_files(*s) for s in asked]
    with puzzle_paths.holding():
        assert [puzzle_paths.puzzle_files(*s) for s in asked] == walked
    assert [len(w) for w in walked] == [3, 1, 4, 0], walked
print("ok")
