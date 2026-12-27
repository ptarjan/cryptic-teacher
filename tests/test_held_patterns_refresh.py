#!/usr/bin/env python3
"""held_patterns.refresh keeps a series' patterns when the checkout holds none, or only some, of its puzzle files (a sparse
worktree)."""
import os
import subprocess
import tempfile
from pathlib import Path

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


    def kept():
        held_patterns.refresh("s")
        grids, _, age = held_patterns.read("s")
        assert grids == [(".#", "#.")], grids
        assert age > held_patterns.STALE, age

    repo = Path(home) / "repo"
    puzzle_paths.PUZZLE_DIR = repo / "puzzles"
    kept()  # no file of the series

    month = puzzle_paths.PUZZLE_DIR / "2020" / "01"
    month.mkdir(parents=True)
    for n in (1, 2):
        (month / f"s-{n}.json").write_text("{}")

    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

    git("init", "-q")
    git("add", ".")
    git("update-index", "--skip-worktree", "puzzles/2020/01/s-2.json")
    (month / "s-2.json").unlink()
    kept()  # one of its two tracked files is not checked out
print("ok")
