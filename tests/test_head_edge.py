#!/usr/bin/env python3
# HEAD_EDGE: which ledger rows its reason makes due (the plain row check; no page is read), and that heading_sides opens
# the middle column's window at the ACROSS column's measured edge.
#
#     python3 tests/test_head_edge.py
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None  # an older reason may claim a row read this early; this checks the reason's own shape
spec = importlib.util.spec_from_file_location("head_edge", os.path.join(ROOT, "tools", "reasons", "20261224_2359_head_edge.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


why = "no ACROSS and DOWN lists under the grid"
row = {"edition": "GaleTelegraph2000UKEnglish/2000-12-23", "inputs": "x", "readAt": "2026-01-01T07:45:12+00:00",
       "verdicts": [{"number": 23310, "refused": "no reading parses", "unparsed": {"ch": why, "en5": why}}]}
check("a refused row with only the lists reason is due", True, bool(mod.due(row)))
check("a read after the cutoff is not", False, bool(mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))))
check("another unparsed reason is not", False, bool(mod.due(dict(row, verdicts=[dict(row["verdicts"][0], unparsed={"ch": "other"})]))))
check("a row that read is not", False, bool(mod.due(dict(row, verdicts=[{"number": 1, "complete": True}]))))
src = open(os.path.join(ROOT, "tools", "file_archive_org_puzzles.py")).read()
check("heading_sides keeps the column's measured edge", True, "HEAD_EDGE * k" in src and "w[2] for w in words" in src)
sys.exit(1 if fails else 0)
