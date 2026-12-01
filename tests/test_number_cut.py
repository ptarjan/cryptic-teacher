#!/usr/bin/env python3
# Does clue_number_mended() mend a clue refused for a clue number inside it (NUMBER_CUT)?
#
#     python3 tests/test_number_cut.py
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # noqa: F401  puts tools/ on sys.path
import file_archive_org_puzzles as fa

# (a) the light's own number opens the text
assert fa.clue_number_mended("6 Bad-tempered Bill follows direction (4)", None, 4, "6-down") == ("Bad-tempered Bill follows direction", "4")
# (b) another clue's number inside, the head ends in a count that fills the light
got = fa.clue_number_mended("Sense diminished by half (5) 10 Neil replanned (6)", None, 5, "8-down")
assert got == ("Sense diminished by half", "5"), got
# (c) another number opens the text, the rest ends in a count that fills the light
assert fa.clue_number_mended("1 Sound of a conker dropping (7)", None, 7, "25-down") == ("Sound of a conker dropping", "7")
# a number inside whose head holds no count of the light's, and a foreign number with no count: refused still
assert fa.clue_number_mended("Sense diminished 10 Neil replanned (6)", None, 5, "8-down") is None
assert fa.clue_number_mended("1 Sound of a conker dropping", None, 7, "25-down") is None
print("ok")
sys.exit(0)
