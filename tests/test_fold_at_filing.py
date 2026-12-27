#!/usr/bin/env python3
# Filing a Guardian puzzle whose Canberra Times reprint is already held folds
# the reprint instead of refusing the Guardian as a copy of it; a file of its
# clues on another grid is still refused.
#
#     python3 tests/test_fold_at_filing.py
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import puzzle_integrity
import puzzle_paths
import puzzle_write
from _check import got_want_expected as check, fails


def word(k, w):
    return "".join(chr(97 + b % 26) for b in hashlib.md5(f"{k} {w}".encode()).digest()[:7])


def puzzle(pid, date, length=5):
    return {"id": pid, "number": int(pid.split("-")[1]), "date": date, "dimensions": {"cols": 15, "rows": 15},
            "source": {"url": "u"},
            "entries": [{"number": k + 1, "direction": "across", "position": {"x": 0, "y": k}, "length": length,
                         "clue": {"text": " ".join(word(k, w) for w in range(6)), "enumeration": str(length)}}
                        for k in range(14)]}


def filing(canberra):
    """check_not_copy's answer for Guardian 17145 with `canberra` already held."""
    with tempfile.TemporaryDirectory() as scratch:
        kept = puzzle_paths.PUZZLE_DIR, puzzle_write._CLUE_INDEX
        puzzle_paths.PUZZLE_DIR, puzzle_write._CLUE_INDEX = Path(scratch) / "puzzles", None
        try:
            path = puzzle_paths.PUZZLE_DIR / "canberra" / "1989" / "canberra-890424.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(canberra))
            try:
                return [i for i, _ in puzzle_write.check_not_copy(puzzle("cryptic-17145", "1985-01-28"), record=False)]
            except puzzle_integrity.RefusedWrite:
                return "refused"
        finally:
            puzzle_paths.PUZZLE_DIR, puzzle_write._CLUE_INDEX = kept


check("its reprint is to be folded", filing(puzzle("canberra-890424", "1989-04-24")), ["canberra-890424"])
check("another grid is still refused", filing(puzzle("canberra-890424", "1989-04-24", length=6)), "refused")
check("a print older than the original is still refused", filing(puzzle("canberra-890424", "1980-04-24")), "refused")
sys.exit(1 if fails else 0)
