#!/usr/bin/env python3
# The corpus half of test_style_profile.py, split out because it reads puzzle files and the
# fast tier's checkout has no puzzles/: every row of the era gate's queue names a puzzle whose
# profile refuses the flag now.
#
#     python3 tests/test_style_profile_queue.py
import json
from pathlib import Path

import _path  # puts tools/ on sys.path
import puzzle_paths
import style_profile as S

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


# The queue: every row of the era gate names a puzzle whose profile refuses the flag now.
import shape_queue as _Q
rows = [r for r in _Q.rows() if str(r.get("reason", "")).startswith("wordplayOnly outside era")]
bad = []
for r in rows:
    pid = r["id"].partition("#")[0]
    path = puzzle_paths.find(pid)
    if not path:
        bad.append(r["id"])
        continue
    puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
    if S.of(puzzle).allows_flag("wordplayOnly"):
        # A band widened after the row was queued (Times 1949-1959, 12-04): the row is stale, and
        # shape_queue.settled must say so, or the redo list would buy it again.
        entry = next((e for e in puzzle["entries"] if _Q.clue_key(e) == r["id"].partition("#")[2]), None)
        # A clue with no hint now is still to be hinted, so its row stands whatever the profile says.
        if entry is None or (entry.get("annotation") and not _Q.settled(entry, r.get("reason"), puzzle)):
            bad.append(r["id"])
# No rows at all is the redo finished, not a failure.
check(f"every 'wordplayOnly outside era' row ({len(rows)}) is a puzzle whose profile refuses the flag, or is settled"
      + (f": {bad}" if bad else ""), not bad)


raise SystemExit(1 if fails else 0)
