#!/usr/bin/env python3
# A solution heading serves a puzzle only within a plausible lag of its date (fa.fits_lag).
#
#     python3 tests/test_solution_far_lag.py
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa

D = datetime.date.fromisoformat
fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


held = {8388: D("1994-02-24"), 8389: D("1994-02-25")}
days = {7000: [D("1990-05-01")], 7001: [D("1990-06-05")]}
check("the misread 1996 heading is far", False, fa.fits_lag(8388, D("1996-02-09"), days, held))
check("the next day's edition fits", True, fa.fits_lag(8388, D("1994-02-25"), days, held))
check("a fortnight on fits (prize)", True, fa.fits_lag(8388, D("1994-03-10"), days, held))
check("a month on is far for a daily", False, fa.fits_lag(8388, D("1994-04-10"), days, held))
check("a month on fits as the next issue's (monthly)", True, fa.fits_lag(7000, D("1990-06-05"), days, held))
check("a year before is far", False, fa.fits_lag(8388, D("1993-02-24"), days, held))
check("no date known fits", True, fa.fits_lag(9999, D("1996-02-09"), days, held))
check("an undated edition fits", True, fa.fits_lag(8388, None, days, held))
sys.exit(1 if fails else 0)
