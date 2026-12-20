#!/usr/bin/env python3
# A "last month" counted from the publication date says so (times-899 9A: NOV, 23 December 1932).
#
#     python3 tests/test_month_note.py
import _path  # puts tools/ on sys.path
import sys
import validate_annotations as V

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok


def found(date, words, gives, note, walkthrough=""):
    errs = []
    V.check_month_names_its_date("9A", {"blocks": [{"clueFragment": words, "gives": gives, "note": note}],
                                        "explanation": {"walkthrough": walkthrough}}, date, errs)
    return len(errs)


BARE = "Nov is the short form of November, near the year's end"
check("a wrong reason is refused", found("1932-12-23", "last month", "NOV", BARE) == 1)
check("naming the publication passes", found("1932-12-23", "last month", "NOV", "the puzzle appeared in December") == 0)
check("the walkthrough may say it", found("1932-12-23", "last month", "NOV", BARE, "It was printed in December.") == 0)
check("naming the month counted from passes", found("1959-11-05", "last month", "OCT", "last month in November") == 0)
check("the full name is a month too", found("1973-02-08", "next month", "MARCH", "one of the twelve months, March") == 1)
check("next month wraps the year", found("1950-12-07", "next month", "JAN", "January, shortened") == 1)
check("this month needs the publication", found("1978-10-25", "this month", "OCT", "October, shortened") == 1)
check("DEC is the last month of any year", found("2026-01-08", "Last month", "DEC", "the last month of the year") == 0)
check("a month the date does not explain is left alone", found("1939-01-26", "next month", "OCT", "October") == 0)
check("INST is no month", found("1999-02-20", "This month", "INST", "short for instant") == 0)
check("a puzzle with no date is left alone", found(None, "last month", "NOV", BARE) == 0)

sys.exit(1 if fails else 0)
