#!/usr/bin/env python3
# fa.split_glued_line / split_glued: a reader's run-together words parted at another reader's word breaks.
#
#     python3 tests/test_split_glued.py
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


check("glued run parted", "in Northern Ireland(7)", fa.split_glued_line("inNorthernIreland(7)", "in Northern Ireland (7)"))
check("glued run with a misread letter parted", "A young sow lost in Camobejhown(3)",
      fa.split_glued_line("AyoungsowlostinCamobejhown(3)", "A young sow lost in Campbeltown (3)"))
check("spaced line left alone", "in Northern Ireland (7)", fa.split_glued_line("in Northern Ireland (7)", "in Northern Ireland (7)"))
check("unlike line left alone", "Baskimmoiseless on(he snow(3)",
      fa.split_glued_line("Baskimmoiseless on(he snow(3)", "Something quite unrelated to it (9)"))
texts, n = fa.split_glued({"ch": "inNorthernIreland(7)\nsupports (8)", "en5": "in Northern Ireland (7)\nsupports (8)"})
check("lines split counted", 1, n)
check("other reader untouched", "in Northern Ireland (7)\nsupports (8)", texts["en5"])
sys.exit(1 if fails else 0)
