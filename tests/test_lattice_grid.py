#!/usr/bin/env python3
# LATTICE_GRID: which ledger rows its reason makes due (the plain row check; no page is read), and that the read-time window exists.
#
#     python3 tests/test_lattice_grid.py
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None  # an older reason may claim a row read this early; this checks the reason's own shape
spec = importlib.util.spec_from_file_location("lattice_grid", os.path.join(ROOT, "tools", "reasons", "20261225_2359_lattice_grid.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


row = {"edition": "GaleTimes2006UKEnglish/2006-07-01", "inputs": "x", "readAt": "2026-01-01T07:45:12+00:00",
       "verdicts": [{"number": 23330, "refused": "no reading parses", "imageUnread": "only 15 white cells found"}]}
check("a refused row with an unread lattice is due", True, bool(mod.due(row)))
check("a read after the cutoff is not", False, bool(mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))))
check("a grid that read is not", False, bool(mod.due(dict(row, verdicts=[{"number": 1, "refused": "no reading parses"}]))))
check("a complete row is not", False, bool(mod.due(dict(row, verdicts=[{"number": 1, "complete": True}]))))
src = open(os.path.join(ROOT, "tools", "file_archive_org_puzzles.py")).read()
check("the latticegrid window is offered and read", True, 'alts.append(("latticegrid", None))' in src and 'kind == "latticegrid"' in src)
sys.exit(1 if fails else 0)
