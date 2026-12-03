#!/usr/bin/env python3
# TELE_HEAD_GRID_BAND: which Gale Telegraph ledger rows its reason makes due.
#
#     python3 tests/test_tele_head_grid_band.py
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
spec = importlib.util.spec_from_file_location("tele_head_grid_band", os.path.join(ROOT, "tools", "reasons", "20261227_2359_tele_head_grid_band.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


blank = {f"{n}-down": "no reading laid a clue on it" for n in range(2, 8)}
row = {"edition": "GaleTelegraph1968UKEnglish/1968-10-18", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00",
       "verdicts": [{"lights": 32, "complete": False, "blank": blank}]}
check("1968 row with six unlaid lights is due", True, bool(mod.due(row)))
check("a read after the cutoff is not", False, bool(mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))))
check("a 1990 row is not", False, bool(mod.due(dict(row, edition="GaleTelegraph1990UKEnglish/1990-02-23"))))
check("a complete verdict is not", False, bool(mod.due(dict(row, verdicts=[{"lights": 32, "complete": True, "blank": blank}]))))
check("three unlaid lights are not", False, bool(mod.due(dict(row, verdicts=[{"lights": 32, "blank": dict(list(blank.items())[:3])}]))))
sys.exit(1 if fails else 0)
