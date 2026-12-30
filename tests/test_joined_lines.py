#!/usr/bin/env python3
"""A light whose clue names several lines takes their answers joined in that order."""
import sys
from pathlib import Path

from _check import fails, want_got_expected as check

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import groups


def held(*parts):
    return {"offGrid": [{"solution": p} for p in parts], "entries": [{"clue": {"lines": [1, 2]}, "solution": "ABETAAR"}]}


def joined(puzzle):
    return groups.joined_lines(puzzle, lambda e: e["solution"])



check("parts joined in line order are taken", {1, 2}, joined(held("ABET", "AAR")))
check("the wrong order is refused", set(), joined(held("AAR", "ABET")))
check("a short join is refused", set(), joined(held("ABET", "AA")))
sys.exit(1 if fails else 0)
