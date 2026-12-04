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
import _path  # puts tools/ on sys.path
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
# AGREED_TOKEN: a lone letter the readings that hold its neighbours print alike stands (three readers, or two with the VLM's);
# a reading holding neither neighbour (another clue's text) does not vote.
w = "as you know, w Caesar's"
assert fa.agreed_tokens(w, {"ch": [w], "en5": [w], "tess": [w], "times": ["J Cues!"]}) == ["w"], (
    "agreed_tokens no longer lets three readers' agreement stand: if the vote needs more readers now, add the missing reader "
    "key to this fixture (as the 12-03 change added `tess`) and to the comment above")
assert fa.agreed_tokens(w, {"ch": [w], "vlm": [w]}) == ["w"]
assert fa.agreed_tokens(w, {"ch": [w], "en5": [w]}) == []
assert fa.agreed_tokens(w, {"ch": [w], "vlm": [w], "en5": ["as you know, Caesar's"]}) == []
print("ok")
