#!/usr/bin/env python3
# Does a lone small letter every reading sets between the same words stand as the print's (STRAY_HELD)?
#
#     python3 tests/test_held_strays.py
#
# held_strays() keeps a stray letter two readers print alike inside a clue; a letter at the clue's edge,
# or one only one reader has, still refuses it; unfit_held() passes it only when `printed` holds it.
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # noqa: F401  puts tools/ on sys.path
import file_archive_org_puzzles as fa

text = "Find the value of x in the sum"
same = ["Find the value of x in the sum", "Find the value of x in the sum"]
assert fa.held_strays(text, same) == ["x"], fa.held_strays(text, same)
assert fa.held_strays(text, same[:1] + ["Find the value of in the sum"]) == []
assert fa.held_strays(text, same[:1]) == []
assert fa.held_strays("x Find the value", ["x Find the value"] * 2) == []
assert fa.held_strays("Find the value x", ["Find the value x"] * 2) == []
assert fa.unfit_held(text, None, None, ()) is not None
assert fa.unfit_held(text, None, None, ["x"]) is None
print("ok")
