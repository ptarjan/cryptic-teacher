#!/usr/bin/env python3
# Does tools/view_spool.py give each puzzle's view once to the maps that read it, and change nothing else?
#
#     python3 tests/test_view_spool.py
#
# A stand-in view maker counts its calls: off, every call makes; on, the second call reads the first's
# answer (equal, and a fresh object); a file that changed size or time, or a damaged spool file, is made again;
# and the spool is not part of any row key (code_reach.TRANSPORT).
import os
import sys
import tempfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent)
import _path  # puts tools/ on sys.path
import code_reach
import view_spool

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += 0 if ok else 1


tmp = Path(tempfile.mkdtemp())
puzzle = tmp / "a.json"
puzzle.write_text("{}", encoding="utf-8")
calls = []


def make(path):
    calls.append(path)
    return {"id": "a", "entries": [(1, "across")], "n": len(calls)}


os.environ.pop(view_spool.ENV, None)
first = view_spool.view(puzzle, make)
view_spool.view(puzzle, make)
check("off: every call makes the view", len(calls) == 2)
check("off: nothing is written", not (tmp / "view-spool").exists())

del calls[:]
os.environ[view_spool.ENV] = str(tmp / "spool")
one = view_spool.view(puzzle, make)
two = view_spool.view(puzzle, make)
check("on: the second call does not make it", len(calls) == 1)
check("on: the answer is the one made", two == one)
check("on: it is a fresh object", two is not one and two["entries"] is not one["entries"])
two["entries"].append("edited")
check("on: an edit to one answer does not reach the next", view_spool.view(puzzle, make) == one)

puzzle.write_text('{"x": 1}', encoding="utf-8")
view_spool.view(puzzle, make)
check("a file whose size moved is viewed again", len(calls) == 2)

files = [f for f in (tmp / "spool").rglob("*") if f.is_file()]
for f in files:
    f.write_bytes(b"not a spool file")
view_spool.view(puzzle, make)
check("a damaged spool file is viewed again", len(calls) == 3)
check("and rewritten", view_spool.view(puzzle, make)["n"] == 3 and len(calls) == 3)

os.environ[view_spool.ENV] = "1"
os.environ["RUNNER_TEMP"] = str(tmp / "runner")
check("1 means a folder under RUNNER_TEMP", view_spool.folder() == tmp / "runner" / "view-spool")

check("the spool is no part of a row key", "view_spool" in code_reach.TRANSPORT)
sys.exit(1 if fails else 0)
