#!/usr/bin/env python3
# A solution page is dated after its puzzle by the page's true date (fa.fits_lag exact, solution_page_day), and a held
# file whose clues' page prints another day is given no answers (fa.clues_misdated).
#
#     python3 tests/test_solution_after_puzzle.py
import datetime
import os
import sys
from pathlib import Path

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


# ftcryptic-7578 (1991-06-26) took its answers off a Gale page of 06-22, four days before it: inside the week's slack
# an item's title may move a page by, but a Gale page is dated by its own directory.
held = {7577: D("1991-06-25"), 7578: D("1991-06-26"), 7580: D("1991-06-27")}
days = {7579: [D("1991-06-27")]}
check("slack still lets an item-dated page four days early fit", True, fa.fits_lag(7578, D("1991-06-22"), days, held))
check("a page printed before the puzzle is not its solution's", False, fa.fits_lag(7578, D("1991-06-22"), days, held, exact=True))
check("nor one printed the same day", False, fa.fits_lag(7578, D("1991-06-26"), days, held, exact=True))
check("the next day's page fits", True, fa.fits_lag(7578, D("1991-06-27"), days, held, exact=True))
check("a fortnight on fits (prize)", True, fa.fits_lag(7578, D("1991-07-10"), days, held, exact=True))
check("a year on is far", False, fa.fits_lag(7578, D("1992-06-27"), days, held, exact=True))
check("no puzzle date known fits", True, fa.fits_lag(9999, D("1991-06-22"), days, held, exact=True))
# The page of the puzzle a lag after it prints the solution, however the puzzle's own date lies.
check("a page dated before the later puzzle's is no solution page of it", False,
      fa.fits_lag(7578, D("1991-06-22"), {7579: [D("1991-06-27")]}, {7578: D("1991-06-30")}, exact=True))
check("a page of the puzzle after it fits", True,
      fa.fits_lag(7578, D("1991-06-27"), {7579: [D("1991-06-27")]}, {7578: D("1991-06-26")}, exact=True))

# A Gale page is dated by its directory; an archive.org page by the dateline it prints, else not at all.
check("a Gale page's own date", D("1991-06-22"), fa.solution_page_day(Path("/m/GaleFT1991UKEnglish/1991-06-22"), 0))
printed = fa.printed_dateline
try:
    fa.printed_dateline = lambda d, leaf: D("1979-06-26")
    shown = fa.solution_page_day(Path("/m/FinancialTimes1979UKEnglish/1979-06-25_27899"), 15)
    check("an item-titled page is dated as it prints", D("1979-06-26"), shown)
    check("its solution of the day before fits", True, fa.fits_lag(4004, shown, {4005: [D("1979-06-25")]}, {4004: D("1979-06-25")}, exact=True))
    fa.printed_dateline = lambda d, leaf: None
    check("no dateline read: no date for sure", None, fa.solution_page_day(Path("/m/FinancialTimes1979UKEnglish/1979-06-25_27899"), 15))

    # solution_fits reads a page's print only where its item's date does not settle it.
    asked = []
    kept = fa.kept_page_day
    fa.kept_page_day = lambda d, leaf: asked.append(leaf) or D("1979-06-26")
    try:
        item = Path("/m/FinancialTimes1979UKEnglish/1979-06-25_27899")
        fit = lambda n, day: fa.solution_fits({"number": n, "leaf": 15}, item, {}, {n: D(day)})
        check("an item dated after the puzzle fits, its text unread", (True, []), (fit(4003, "1979-06-23"), asked))
        check("an item years off does not, its text unread", (False, []), (fit(1, "1966-01-01"), asked))
        check("an item of the puzzle's own day is dated by its print", (True, [15]), (fit(4004, "1979-06-25"), asked))
        check("printed on the puzzle's day: not its solution", False, fit(4005, "1979-06-26"))
    finally:
        fa.kept_page_day = kept

    # ftcryptic-4004: dated the 25th, holding the clues of the page that prints Tuesday June 26 (No 4,005).
    old = {"id": "ftcryptic-4004", "date": "1979-06-25"}
    fa.printed_dateline = lambda d, leaf: D("1979-06-26")
    check("a file holding another day's clues is given no answers", True,
          bool(fa.clues_misdated(old, Path("/m/FinancialTimes1979UKEnglish/1979-06-25_27899"), 15)))
    fa.printed_dateline = lambda d, leaf: D("1979-06-25")
    check("clues of its own day are", None, fa.clues_misdated(old, Path("/m/FinancialTimes1979UKEnglish/1979-06-25_27898"), 11))
    fa.printed_dateline = lambda d, leaf: None
    check("a page that prints no dateline says nothing", None, fa.clues_misdated(old, Path("/m/FinancialTimes1979UKEnglish/1979-06-25_27898"), 11))
    check("a Gale page's directory date is no print", None, fa.clues_misdated(old, Path("/m/GaleFT1979UKEnglish/1979-06-26"), 0))

    # A full read files its answers beside held clues only when those clues are not this page's under another day.
    held_file, page_url = fa.held_file, fa.page_url
    try:
        page = Path("/m/FinancialTimes1979UKEnglish/1979-06-25_27899")
        fa.page_url = lambda d, found, leaf: "https://archive.org/p27899/n15"
        fa.printed_dateline = lambda d, leaf: D("1979-06-26")
        fa.held_file = lambda series, n: {**old, "source": {"url": "https://archive.org/p27899/n15"}}
        check("a full read of the page the held clues came from, printing another day: no answers", True,
              bool(fa.held_clues_misdated("ftcryptic", 4004, page, {}, 15)))
        fa.held_file = lambda series, n: {**old, "source": {"url": "https://archive.org/p27898/n11"}}
        check("a full read of another page than the held clues' files its answers", None,
              fa.held_clues_misdated("ftcryptic", 4004, page, {}, 15))
        fa.held_file = lambda series, n: None
        check("no held file: a fresh filing keeps its answers", None, fa.held_clues_misdated("ftcryptic", 4004, page, {}, 15))
        fa.held_file = lambda series, n: {**old, "date": "1979-06-26", "source": {"url": "https://archive.org/p27899/n15"}}
        check("held clues dated as their page prints: answers stay", None, fa.held_clues_misdated("ftcryptic", 4005, page, {}, 15))
    finally:
        fa.held_file, fa.page_url = held_file, page_url
finally:
    fa.printed_dateline = printed
sys.exit(1 if fails else 0)
