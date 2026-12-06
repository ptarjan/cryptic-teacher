#!/usr/bin/env python3
# Do the units of an edition that prints the solution of a filed puzzle lacking its answers lead the queue
# (tools/solution_serving.py, edition_queue.by_urgency), with no cap or share holding them back?
#
#     python3 tests/test_solution_serving.py
#
# Pure: dates and unit dicts, no files, no OCR, no network.
import datetime
import os
import shutil
import sys
import tempfile

import _path

assert _path.__file__

_home = tempfile.mkdtemp()
os.environ.update(HOME=_home, CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 192.0.2.180 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw",
                  DESKTOP_HOSTS_STATIC="1", CT_AUTO_RELOAD="0", CT_NEWEST_FIRST="gale")
import edition_queue as eq
import solution_serving as ss

failed = []


def check(name, got, want):
    if got != want:
        failed.append(name)
        print(f"FAIL {name}: got {got!r}, wanted {want!r}")


D = datetime.date
# A Monday-Friday puzzle's solution prints the next issue; a Saturday's later too; a Sunday's the next Sunday.
check("weekday", ss.host_dates("telegraph", D(1975, 1, 8)), {D(1975, 1, 9)})
check("ft saturday", sorted(ss.host_dates("ftcryptic", D(1975, 1, 11))), [D(1975, 1, 18), D(1975, 1, 25)])
check("ft monday", sorted(ss.host_dates("ftcryptic", D(1975, 1, 13))), [D(1975, 1, 14), D(1975, 1, 27)])
check("telegraph saturday", sorted(ss.host_dates("telegraph", D(1975, 1, 11))), [D(1975, 1, 13), D(1975, 1, 20)])
check("sunday", ss.host_dates("sundaytel", D(1975, 1, 12)), {D(1975, 1, 19)})
check("counts", ss.serving_counts("telegraph", [D(1975, 1, 8), D(1975, 1, 8)]), {D(1975, 1, 9): 2})


def unit(kind, paper, rel, day, rank=1, reason="never read", **more):
    return {"kind": kind, "paper": paper, "rel": rel, "date": day, "rank": rank, "reason": reason, **more}


scans = [(1, 0, 0, unit("scan", "galetelegraph", "a/1975-01-09", "1975-01-09")),
         (1, 0, 1, unit("scan", "galetelegraph", "a/1975-01-20", "1975-01-20"))]
reads = [(2, 0, 0, unit("read", "galeft", "b/2003-05-26", "2003-05-26", rank=2, reason="annotation asked")),
         (2, 1, 0, unit("read", "galeft", "b/2003-05-27", "2003-05-27", rank=2))]
counts = {"telegraph": {D(1975, 1, 9): 3}, "ftcryptic": {D(2003, 5, 27): 1}}
t_scans, t_reads = ss.tag(scans, reads, counts)
check("tagged scan", [u.get("serves") for *_, u in t_scans], [3, None])
check("tagged read", [u.get("serves") for *_, u in t_reads], [None, 1])
check("original units untouched", [u.get("serves") for *_, u in scans + reads], [None] * 4)

# The queue's gates and order.
served = t_reads[1][3]
other = t_reads[0][3]
check("solution_unit", (eq.solution_unit(served), eq.solution_unit(other)), (True, False))
check("no non-Times cap", (eq.non_times_unit(served, {"gale"}), eq.non_times_unit(other, {"gale"})), (False, True))
check("newest_first", eq.newest_first({**served, "rank": 2}), True)
check("order", [u["rel"] for u in eq.by_urgency([(2, 0, 0, other), (2, 1, 0, served)])], ["b/2003-05-27", "b/2003-05-26"])

shutil.rmtree(_home, ignore_errors=True)
if failed:
    sys.exit(1)
print("ok")
