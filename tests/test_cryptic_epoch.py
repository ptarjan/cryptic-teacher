#!/usr/bin/env python3
"""The year before which no cryptic was printed (tools/cryptic_epoch.py): the queue leaves such editions out. Plain script.

    python3 tests/test_cryptic_epoch.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import cryptic_epoch as ce
import puzzle_integrity as pi

BAD = 0


def check(name, got, want):
    global BAD
    if got != want:
        BAD += 1
        print(f"FAIL {name}: got {got!r}, want {want!r}", file=sys.stderr)


check("one constant", pi.EARLIEST_YEAR, ce.EARLIEST_YEAR)
for rel, want in (("GaleTelegraph1926UKEnglish/1926-03-13", True), ("GaleTimes1929UKEnglish/1929-12-31", True),
                  ("GaleTelegraph1930UKEnglish/1930-01-01", False), ("GaleTelegraph1932UKEnglish/1932-10-24", False),
                  ("some-book-item", False), ("", False), (None, False), ("X/1926-13-45", False)):
    check(f"before_cryptics {rel!r}", ce.before_cryptics(rel), want)
units = [{"rel": "A/1925-10-05"}, {"rel": "A/1931-01-02"}, {"rel": "plain"}]
check("without_early", ce.without_early(units), units[1:])
sys.exit(1 if BAD else 0)
