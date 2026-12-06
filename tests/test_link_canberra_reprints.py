#!/usr/bin/env python3
# Does link_canberra_reprints name the original sharing most clue texts (not by
# number), refuse a weak share or a rival within MATCH_LEAD, and fold a re-run
# of one original in a later round?
#
#     python3 tests/test_link_canberra_reprints.py
import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import link_canberra_reprints as L

fails = 0


def check(what, have, want):
    global fails
    ok = have == want
    fails += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want!r}, got {have!r}"))


def puzzle(texts):
    return {"entries": [{"clue": {"text": t}} for t in texts]}


a = [f"Clue number {w} about something quite long" for w in "abcdefghij"]
b = [f"Other puzzle clue {w} about different matters" for w in "abcdefghij"]
index, counts = {}, {}
for oid, texts in (("times-1", a), ("times-2", b)):
    p = puzzle(texts)
    counts[oid] = len(L.clue_keys(p))
    for k in L.clue_keys(p):
        index.setdefault(k, set()).add(oid)

check("same clues, punctuation and case differ", L.best_original(puzzle([t.upper() + "." for t in a]), index, counts), "times-1")
# norm() keeps letters only, so the unseen clues differ by letters, not digits.
unseen = [f"Unseen clue {w} with enough text" for w in "klmnopqrst"]
check("half the clues, rest unknown", L.best_original(puzzle(a[:5] + unseen[:5]), index, counts), "times-1")
check("a fifth shared is refused", L.best_original(puzzle(a[:2] + unseen[:8]), index, counts), None)
check("no shared clue", L.best_original(puzzle(["Nothing in common with any held clue"]), index, counts), None)
check("an even split between two originals is refused", L.best_original(puzzle(a[:5] + b[:5]), index, counts), None)
check("rounds: a re-run folds in the next round",
      L.rounds({"canberra-1": "times-1", "canberra-2": "times-1", "canberra-3": "times-2"}),
      [["canberra-1", "canberra-3"], ["canberra-2"]])
sys.exit(1 if fails else 0)
