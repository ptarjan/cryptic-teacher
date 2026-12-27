#!/usr/bin/env python3
# Does link_canberra_reprints name the original sharing most clue texts (not by
# number), refuse a weak share or a rival within MATCH_LEAD, and fold a re-run
# of one original in a later round?
#
#     python3 tests/test_link_canberra_reprints.py
import json
import os
import shutil
import sys
import tempfile
import types
from pathlib import Path
from unittest import mock

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import link_canberra_reprints as L
import reprints
from _check import got_want_expected as check, fails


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

# Under a unit's deadline no fold starts with less time left than the slowest so far took, what was folded
# stays folded, the rest are not stamped, and a fold under way sees no deadline to stop it half written.
tmp = Path(tempfile.mkdtemp())
clock, seen, stamped = [1000.0], [], []
pending = tmp / "pending.json"
pending.write_text(json.dumps({"ids": []}))


def fold(ids):
    seen.append(os.environ.get("CT_DEADLINE"))
    clock[0] += 300
    pending.write_text(json.dumps({"ids": [i for i in json.loads(pending.read_text())["ids"] if i not in ids]}))


fakes = {"puzzle_paths": types.SimpleNamespace(find=lambda cid: cid),
         "puzzle_io": types.SimpleNamespace(read_puzzle_file=lambda path: {"source": {}}),
         "puzzle_write": types.SimpleNamespace(write_puzzle_file=lambda path, c: stamped.append(path)),
         "fold_reprints": types.SimpleNamespace(main=fold)}
real_pending, reprints.PENDING_PATH = reprints.PENDING_PATH, pending
os.environ["CT_DEADLINE"], os.environ["UNIT_MORE"] = "1700", str(tmp / "more")
try:
    with mock.patch.dict(sys.modules, fakes), mock.patch("time.time", lambda: clock[0]), \
            mock.patch("time.monotonic", lambda: clock[0]):
        check("two folds of 300s fit in 700s, a third does not",
              L.link({f"canberra-{n}": f"times-{n}" for n in range(1, 6)}), 2)
    check("the rest are not stamped", stamped, ["canberra-1", "canberra-2"])
    check("nor left pending", json.loads(pending.read_text())["ids"], [])
    check("a fold sees no deadline, the caller keeps it", (seen, os.environ.get("CT_DEADLINE")), ([None, None], "1700"))
    check("the unit is told of the backlog", (tmp / "more").exists(), True)
finally:
    reprints.PENDING_PATH = real_pending
    del os.environ["CT_DEADLINE"], os.environ["UNIT_MORE"]
    shutil.rmtree(tmp)
sys.exit(1 if fails else 0)
