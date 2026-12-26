#!/usr/bin/env python3
# Does tools/ft_puzzles.py's budget count its parse?
#
#     python3 tests/test_fifteensquared_index.py
#
# Everything here is a temp cache; nothing touches the network or the corpus.
import collections
import os
import shutil
import sys
import tempfile
import time

TMP = tempfile.mkdtemp()
os.environ["CT_DOWNLOADS"] = TMP
import _path  # puts tools/ on sys.path
from _check import want_got_expected_brackets as check, fails


try:
    import ft_puzzles as F
    F.parse = lambda: (time.sleep(1.2), ([], []))[1]
    seen = []
    F.grids = lambda limit, nodes, budget: seen.append(budget)
    F.file = lambda write, limit: ([], collections.Counter())
    F.main(["--budget-seconds", "10", "--dry-run"])
    check("ft_puzzles spends its parse out of --budget-seconds", "BUDGET 9", f"BUDGET {round(seen[0])}")
finally:
    shutil.rmtree(TMP, ignore_errors=True)

if fails:
    print(f"{len(fails)} failure(s)")
    sys.exit(1)
print("all ok")
