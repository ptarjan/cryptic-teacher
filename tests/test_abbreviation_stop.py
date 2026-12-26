#!/usr/bin/env python3
# ocr_clues.clean keeps an abbreviation's stop before a lower-case word
# ("etc. pickled", Cyclops 329), and still reads any other stop there as a comma.
#
#     python3 tests/test_abbreviation_stop.py
import _path  # puts tools/ on sys.path
import sys

from _check import indented as check, fails
import ocr_clues

for kept in ("Arsehole, etc. pickled", "Etc. and so on", "About approx. ten",
             "Fifty, incl. tips", "Spurs vs. rivals", "See anag. of this"):
    check(f"stop kept: {kept}", ocr_clues.clean(kept) == kept)
check("a low-ink comma is still put back", ocr_clues.clean("Very kind. and good") == "Very kind, and good")
sys.exit(1 if fails else 0)
