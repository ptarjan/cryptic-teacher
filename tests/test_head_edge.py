#!/usr/bin/env python3
# HEAD_EDGE: which ledger rows its reason makes due (the plain row check; no page is read), and that heading_sides opens
# the middle column's window at the ACROSS column's measured edge.
#
#     python3 tests/test_head_edge.py
import importlib.util
import os
import sys
import types
from unittest import mock

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa
from _check import want_got_parens as check, fails

fa.specific_fix_reason = lambda r: None  # an older reason may claim a row read this early; this checks the reason's own shape
spec = importlib.util.spec_from_file_location("head_edge", os.path.join(ROOT, "tools", "reasons", "20261224_2359_head_edge.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


why = "no ACROSS and DOWN lists under the grid"
row = {"edition": "GaleTelegraph2000UKEnglish/2000-12-23", "inputs": "x", "readAt": "2026-01-01T07:45:12+00:00",
       "verdicts": [{"number": 23310, "refused": "no reading parses", "unparsed": {"ch": why, "en5": why}}]}
check("a refused row with only the lists reason is due", True, bool(mod.due(row)))
check("a read after the cutoff is not", False, bool(mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))))
check("another unparsed reason is not", False, bool(mod.due(dict(row, verdicts=[dict(row["verdicts"][0], unparsed={"ch": "other"})]))))
check("a row that read is not", False, bool(mod.due(dict(row, verdicts=[{"number": 1, "complete": True}]))))


class Cut(Exception):
    """heading_sides looks for the grid: args[0] is the middle column it cut for it."""


def middle_from(column_end):
    """Where heading_sides starts the middle column's window, ACROSS at x 243 and DOWN at 1700, the ACROSS column's lines ending at `column_end`."""
    words = [(243, 200, 400, 230, "ACROSS"), (1700, 200, 1850, 230, "DOWN"), (245, 300, column_end, 330, "1 Words of the first clue")]

    def grid_in(band, **k):
        raise Cut(band)
    with mock.patch.multiple(fa, rapid_lines=lambda *a, **k: [[w] for w in words], grids_on=grid_in):
        try:
            fa.heading_sides(Image.new("L", (fa.SCAN_WIDTH, 1800)), (700, 1000, 1500, 1700), (300, 190, 900, 210), "k",
                             types.SimpleNamespace(clues_above=True, margin=0))
        except Cut as got:
            return int(1700 - 0.5 * fa.HEAD_PAD) - got.args[0].width


check("heading_sides starts the middle column at the ACROSS column's measured edge, or HEAD_GAP in where that is further",
      (686 + fa.HEAD_EDGE, 243 + fa.HEAD_GAP), (middle_from(686), middle_from(450)))
sys.exit(1 if fails else 0)
