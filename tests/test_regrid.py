#!/usr/bin/env python3
# Which held clue lists does tools/regrid.py try again on answers already kept?
#
#     python3 tests/test_regrid.py
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import clues_only
import regrid
from _check import got_want_expected as check, fails

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    regrid.KEPT, clues_only.DIR = root / "fills", root / "clues_only"
    (root / "clues_only" / "book").mkdir(parents=True)
    regrid.KEPT.mkdir()
    for n in (1, 2, 3, 4):
        (root / "clues_only" / "book" / f"book-{n}.json").write_text("{}")
    for n in (1, 2, 3, 5):   # book-4 has no answers kept; book-5 is filed since
        (regrid.KEPT / f"book-{n}.json").write_text("{}")
    rows = {"book-1": {"reason": "no single grid holds these answers: the search ran out of budget"},
            "book-2": {"reason": "clue 5 of down holds a clue number"},
            "book-4": {"reason": "no single grid holds these answers: the search found no grid"}}
    check("the refused for a grid, and the kept with no row", regrid.refused({"solve": rows}), ["book-1", "book-3"])

sys.exit(1 if fails else 0)
