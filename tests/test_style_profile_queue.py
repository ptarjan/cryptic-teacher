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
    if not path or S.of(json.loads(Path(path).read_text(encoding="utf-8"))).allows_flag("wordplayOnly"):
        bad.append(r["id"])
check(f"every 'wordplayOnly outside era' row ({len(rows)}) is a puzzle whose profile refuses the flag", rows and not bad)


raise SystemExit(1 if fails else 0)
