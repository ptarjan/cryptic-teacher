#!/usr/bin/env python3
# Does tools/mtime_cache.py read a file again only when it changed, keep the results of puzzles this tree does not have
# (another tree shares the cache), forget a file outside the repo that is gone, and save while a long read goes on?
#
#     python3 tests/test_mtime_cache.py
import _path  # puts tools/ on sys.path
import json
import os
import sys
import tempfile
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ["CT_MTIME_CACHE_DIR"] = str(tmp / "cache")
import mtime_cache
import puzzle_integrity
import puzzle_paths
from _check import want_got_expected as check, fails

root = puzzle_paths.PUZZLE_DIR.parent
one, two = (root / "puzzles" / "zz" / f"zz-{n}.json" for n in (1, 2))
names = {f"puzzles/zz/zz-{n}.json": f"sha{n}" for n in (1, 2)}
puzzle_integrity.listing = lambda: names
read = []


def fn(p):
    read.append(p.name)
    return len(read)


def kept():
    return json.loads((tmp / "cache" / "t.json").read_text())


check("each file is read once", ({one: 1, two: 2}, ["zz-1.json", "zz-2.json"]), (mtime_cache.scan("t", [one, two], fn), read))
check("a tree with none of them empties nothing", ({}, 2), (mtime_cache.scan("t", [], fn), len(kept())))
check("so the next whole tree reads nothing again", ({one: 1, two: 2}, 2), (mtime_cache.scan("t", [one, two], fn), len(read)))
names["puzzles/zz/zz-2.json"] = "new"
check("a changed file is read again, alone", ({one: 1, two: 3}, 3), (mtime_cache.scan("t", [one, two], fn), len(read)))
other = tmp / "x.json"
other.write_text("{}")
mtime_cache.scan("t", [other], fn)
other.unlink()
mtime_cache.scan("t", [one], fn)
check("a file outside the repo that is gone is forgotten", set(names), set(kept()))
mtime_cache.SAVE_EVERY = -1


def killed(p):
    if p == two:
        raise KeyboardInterrupt
    return "a"


try:
    mtime_cache.scan("u", [one, two], killed)
except KeyboardInterrupt:
    pass
check("a read cut short keeps what it had", ["puzzles/zz/zz-1.json"], list(json.loads((tmp / "cache" / "u.json").read_text())))
sys.exit(1 if fails else 0)
