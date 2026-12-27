#!/usr/bin/env python3
"""A typed clue ending "(12, 2 words)" fills a light of 12: the Beelzebubs 490 504 576 578 980 failed on it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_held_copies as held

clue = {"1-across": ("Standard of reliability (12, 2 words)", None)}
assert held.misfit({"1-across": 12}, clue) is None
assert "count does not fit" in held.misfit({"1-across": 14}, clue)
assert "count does not fit" in held.misfit({"1-across": 12}, {"1-across": ("No count here", None)})
assert held.misfit({"1-across": 10}, {"1-across": ("Joined up (10, hyphen)", None)}) is None
assert [held.worded_total(t) for t in ("x (12, three words, one hyphen)", "x (8, two words)", "x (9)")] == [12, 8, None]
print("ok")
