#!/usr/bin/env python3
# FURNITURE_TIE: a window whose clues hold page furniture (the solution grid's spaced capitals, a running head) loses a tie in
# score to a window that holds none, and a read with such a clue is not settled while another window can be read.
#
#     python3 tests/test_furniture_tie.py
#
# ftcryptic-10816 (2002-01-23): the default window holds two clue columns and the solution grid beside them and reads
# "7 Wood piles round a corner U L C Y"; the three-column window (ft_three_columns) of the same cached words reads
# "7 Wood piles round a corner". Both fill every light. In memory, a fake HOME.
import _path  # puts tools/ on sys.path
import os
import tempfile

TMP = tempfile.mkdtemp(prefix="furniture_tie_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import file_archive_org_puzzles as fa

fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


def read(*texts):
    return {"entries": [{"number": n + 1, "direction": "down", "clue": {"text": t}} for n, t in enumerate(texts)]}


joined = read("Wood piles round a corner U L C Y", "Paste diamond that's lucky A A S T A M for some?", "Mud")
clean = read("Wood piles round a corner", "Paste diamond that's lucky for some?", "Mud")
check("spaced capitals count", fa.furniture_runs(joined) == 2, str(fa.furniture_runs(joined)))
check("a clean read counts none", fa.furniture_runs(clean) == 0)
check("a running head counts", fa.furniture_runs(read("Solution 10,815 Wood piles")) == 1)
check("one capital is an article, not furniture", fa.furniture_runs(read("Wood piles round a corner A")) == 0)
check("no puzzle, none", fa.furniture_runs(None) == 0)
# The tie: the same score, the cleaner window is the greater key.
tie = ((1, 32), True)
check("clean beats furnished on a tie", (*tie, -fa.furniture_runs(clean)) > (*tie, -fa.furniture_runs(joined)))
fa.FURNITURE_TIE = False
check("off, nothing counts", fa.furniture_runs(joined) == 0)
print("FAILED" if fails else "all ok")
raise SystemExit(1 if fails else 0)
