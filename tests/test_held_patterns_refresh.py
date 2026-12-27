#!/usr/bin/env python3
"""held_patterns.refresh keeps a series' patterns when the checkout holds none of its puzzle files (a sparse worktree)."""
import os
import tempfile

import _path  # puts tools/ on sys.path
import held_patterns
import puzzle_paths

with tempfile.TemporaryDirectory() as home:
    os.environ["HOME"] = home
    conn = held_patterns._open(create=True)
    with conn:
        conn.execute("INSERT INTO held VALUES('s', '.#\n#.', '[]')")
        conn.execute("INSERT INTO meta VALUES('s', 0)")
    conn.close()
    puzzle_paths.puzzle_files = lambda series: []
    held_patterns.refresh("s")
    grids, _, age = held_patterns.read("s")
    assert grids == [(".#", "#.")], grids
    assert age > held_patterns.STALE, age
print("ok")
