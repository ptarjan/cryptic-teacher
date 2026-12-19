#!/usr/bin/env python3
# Does the planner leave out a never-scanned page whose issue date already holds its series' one puzzle whole, and keep
# every page that could still add or mend something (ISSUE_HELD, file_archive_org_puzzles.issue_held)?
#
#     python3 tests/test_issue_held.py
#
# Pure functions on made-up held puzzles; filed_state is stubbed, nothing is read from disk.
import datetime
import os
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as f

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: wanted {want!r}, got {got!r}")


def day(n):
    return datetime.date(2003, 5, 2) + datetime.timedelta(days=7 * n)


def edition(n):
    return Path(f"GaleTLS2003UKEnglish/{day(n).isoformat()}")


STATES = {}
real_state = f.filed_state
f.filed_state = lambda series, number: STATES.get(number, (True, True))
try:
    paper = f.GALE_TLS
    # puzzles 500..506 filed weekly, whole
    held = f.Held({500 + k: day(k) for k in range(7)})
    check("the issue date holds its puzzle whole: skipped", True, f.issue_held(paper, edition(3), held, False))
    check("an issue date holding nothing is read", False, f.issue_held(paper, Path("GaleTLS2003UKEnglish/2003-05-03"), held, False))
    check("a page of no date is read", False, f.issue_held(paper, Path("GaleTLS2003UKEnglish/undated"), held, False))
    check("a scan that found two puzzles on one edition makes the series plural: read", False,
          f.issue_held(paper, edition(3), held, True))

    # a puzzle filed with every clue and not every answer: its own page may hold the answers' solution
    STATES[503] = (False, True)
    check("a puzzle held without every answer is read", False, f.issue_held(paper, edition(3), held, False))
    # ... and the page within the solution reach after it may print its solution
    check("a page right after a puzzle held without its answers is read", False, f.issue_held(paper, edition(4), held, False))
    check("... unless its solution is linked already", True, f.issue_held(paper, edition(4), held, False, {503}))
    check("a page further on than the solution reach is skipped", True, f.issue_held(paper, edition(5), held, False))
    STATES.clear()
    STATES[502] = (True, False)
    check("a puzzle held with a blank clue is read", False, f.issue_held(paper, edition(2), held, False))
    STATES.clear()

    # a mistaken date: 504 filed on 503's date, 503 two issues early
    wrong = f.Held({500: day(0), 501: day(1), 502: day(2), 504: day(3), 503: day(5), 505: day(5), 506: day(6)})
    check("a date held by two puzzles is read", False, f.issue_held(paper, edition(5), wrong, False))
    out_of_order = f.Held({500: day(0), 501: day(1), 504: day(2), 503: day(3), 505: day(4)})
    check("a number out of order with its dated neighbours is read", False, f.issue_held(paper, edition(2), out_of_order, False))
    check("... and so is the one it displaced", False, f.issue_held(paper, edition(3), out_of_order, False))
    check("a well-ordered neighbour of the mistake stays skipped", True, f.issue_held(paper, edition(0), out_of_order, False))

    # a series with two puzzles on one date is no one-puzzle-an-issue series, whatever the page
    twice = f.Held({500: day(0), 501: day(0), 502: day(1)})
    check("a series with a double date is read", False, f.issue_held(paper, edition(1), twice, False))
    check("scans_plural: one puzzle each", False, f.scans_plural({"a": {"puzzles": [{"number": 1}]}, "b": {"puzzles": []}}))
    check("scans_plural: two puzzles on one edition", True,
          f.scans_plural({"a": {"puzzles": [{"number": 1}, {"number": 2}]}}))
    check("scans_plural: the same number twice is one puzzle", False,
          f.scans_plural({"a": {"puzzles": [{"number": 1}, {"number": 1}]}}))
    check("only first reads are left out", ("never read", "never read (Gale fetch)"), f.ISSUE_FIRST_READS)
finally:
    f.filed_state = real_state

if fails:
    print(f"{fails} failed")
    sys.exit(1)
print("all ok")
