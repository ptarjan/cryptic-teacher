#!/usr/bin/env python3
# held_files keeps what it reads of a puzzle file by the file's git blob (row_cache): a second tree with the
# same blobs opens no puzzle file, and an edited file is parsed again.
#
#     python3 tests/test_held_rows.py
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as f
import puzzle_paths
import row_cache
from _check import want_got_expected as check, fails

tmp = Path(tempfile.mkdtemp()).resolve()
row_cache.STORE = tmp / "rows.sqlite"
f.HELD_SERIES_CACHE, f.HELD_STORE_MIN = str(tmp / "cache"), 0

opened = []
for name in ("read_text", "read_bytes"):
    def watched(path, *a, real=getattr(Path, name), **k):
        if path.name.startswith("zz-"):
            opened.append(path.name)
        return real(path, *a, **k)
    setattr(Path, name, watched)


def tree(name):
    """A checkout of two puzzles, its index newer than its files."""
    root = tmp / name
    (root / "puzzles" / "zz" / "2000").mkdir(parents=True)
    for n in (1, 2):
        p = root / "puzzles" / "zz" / "2000" / f"zz-{n}.json"
        p.write_text(json.dumps({"id": f"zz-{n}", "date": f"2000-01-0{n}"}))
        os.utime(p, ns=(10 ** 18, 10 ** 18))
    for args in (("init", "-q"), ("add", "puzzles")):
        subprocess.run(["git", "-C", str(root), *args], check=True)
    return root


def listed(root):
    """({number: date text} of a new process's listing in `root`, the files it opened)."""
    f.ROOT = puzzle_paths.ROOT = root
    puzzle_paths.PUZZLE_DIR = root / "puzzles"
    f._HELD.clear(), f._HELD_LISTED.clear()
    opened.clear()
    return {n: entry[2] for n, entry in f.held_files("zz")}, sorted(set(opened))


both = {1: "2000-01-01", 2: "2000-01-02"}
one, two = tree("one"), tree("two")
check("a first tree parses every file", (both, ["zz-1.json", "zz-2.json"]), listed(one))
check("a second tree with the same blobs opens none", (both, []), listed(two))
(two / "puzzles" / "zz" / "2000" / "zz-2.json").write_text(json.dumps({"id": "zz-2", "date": "2000-02-02"}))
check("an edited file alone is parsed again", ({**both, 2: "2000-02-02"}, ["zz-2.json"]), listed(two))
check("the first tree's rows still stand", (both, []), listed(one))

sys.exit(1 if fails else 0)
