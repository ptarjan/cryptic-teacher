#!/usr/bin/env python3
# LISTS_OVER_ANY: which ledger rows its reason makes due (row check only), and that the "above" window is no longer Gale-gated.
#
#     python3 tests/test_lists_over_any.py
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("lists_over_any", os.path.join(ROOT, "tools", "reasons", "20261224_2359_lists_over_any.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


none = "no reading laid a clue on it"
blank = {f"{n}-across": none for n in range(1, 7)}
row = {"edition": "TheDailyTelegraph1985UKEnglish/1985-01-19_40305", "inputs": "x", "readAt": "2026-01-01T07:45:12+00:00",
       "verdicts": [{"number": 18353, "complete": False, "blank": blank}]}
check("an archive.org Telegraph row with 6 such blanks is due", True, bool(mod.due(row)))
check("a Gale Telegraph row is TELE_LISTS_OVER's", False, bool(mod.due(dict(row, edition="GaleTelegraph1985UKEnglish/1985-01-19"))))
check("a read after the cutoff is not", False, bool(mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))))
check("4 blanks are not", False, bool(mod.due(dict(row, verdicts=[{"complete": False, "blank": dict(list(blank.items())[:4])}]))))
check("a Gale Times row (clues under the grid) is not", False, bool(mod.due(dict(row, edition="GaleTimes1985UKEnglish/1985-01-19"))))
src = open(os.path.join(ROOT, "tools", "file_archive_org_puzzles.py")).read()
check("the above window is not gated to one paper", True, 'kind is None and paper.clues_above and not sunday:  # LISTS_OVER_ANY' in src)
sys.exit(1 if fails else 0)
