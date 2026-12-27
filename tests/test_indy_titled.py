"""INDY_TITLED: a Gale Independent sports page scanned with no title is due once (indy_titled_due), and indy_titled
leaves a page that has a title alone."""
import sys
from datetime import datetime, timedelta

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
from _check import plain as check, fails


row = {"edition": "GaleIndependent2012UKEnglish/2012-03-13", "readAt": "2026-11-07T05:44:23+00:00", "inputs": "x",
       "scan": {"date": "2012-03-13", "item": "GaleIndependent2012UKEnglish", "puzzles": [], "solutions": [],
                "wholeUntitled": True}, "verdicts": []}
check("an untitled read-whole Independent row read before the fix is due", fa.indy_titled_due(row))
check("fix_reason names it", fa.fix_reason(row) == fa.INDY_TITLED)
check("a row read after the fix is not due", not fa.indy_titled_due(dict(row, readAt=(datetime.fromisoformat(fa.REREAD_INDY_TITLED) + timedelta(hours=1)).isoformat())))
looked = dict(row, scan=dict(row["scan"], **{fa.INDY_LOOKED: True}))
check("a scan indy_titled looked over before REREAD_INDY_DOT is due once more", fa.indy_titled_due(looked))
check("a scan indy_titled has looked over since is not due", not fa.indy_titled_due(
    dict(looked, readAt=(datetime.fromisoformat(fa.REREAD_INDY_DOT) + timedelta(hours=1)).isoformat())))
check("a 1997 'No. 3446. Monday 3 November' line is read", fa.indy_day_number(
    "THE INDEPENDENT CROSSWORD No. 3446. Monday 3 November By Portia", datetime(1997, 11, 3).date(), 3452) == 3446)
check("a row that is due is not a current scan", not fa.scan_current(dict(row, filesHash="h", scanKey="x"), "h"))
check("a run-together heading is read", fa.INDY_RUN_HEADING.search("CRYPTICCROSSWORD7759BYM0RPH")[1] == "7759")
check("a row with a verdict is not due", not fa.indy_titled_due(dict(row, verdicts=[{"number": 1}])))
check("a titled scan is not due", not fa.indy_titled_due(
    dict(row, scan=dict(row["scan"], puzzles=[{"number": 7928, "leaf": 0, "box": [0, 0, 1, 1]}]))))
check("an Independent on Sunday row is not due", not fa.indy_titled_due(
    dict(row, edition="GaleIndependentSunday2012UKEnglish/2012-03-11")))
check("a Times row is not due", not fa.indy_titled_due(dict(row, edition="GaleTimes2012UKEnglish/2012-03-13")))
check("INDY_TITLED ranked", fa.INDY_TITLED in fa.RANKS)
found = {"date": "2012-03-13", "puzzles": [{"number": 7928, "leaf": 0, "box": [0, 0, 1, 1]}], "solutions": []}
check("a titled scan is left alone", fa.indy_titled(fa.Path("/nonexistent"), found) is found)
# A title far from the date's ("1" beside a solution heading read as "0") is no title: the row is scanned and read once.
refused = {"number": 1, "cause": "number-date-mismatch", "refused": "No 1 is not near the 1961 the date 1993-01-20 implies"}
far = {"edition": "GaleIndependent1993UKEnglish/1993-01-20", "inputs": "x", "readAt": "2026-12-01T00:00:00+00:00",
       "scan": {"date": "1993-01-20", "item": "GaleIndependent1993UKEnglish", "solutions": [],
                "puzzles": [{"number": 1, "leaf": 0, "box": [0, 0, 1, 1]}]}, "verdicts": [refused]}
check("a far-titled refused row is due, its scan stale", fa.indy_titled_due(far) and not fa.scan_current(dict(far, filesHash="h", scanKey="x"), "h"))
near = dict(far, scan=dict(far["scan"], **{fa.INDY_FAR_LOOKED: True, "puzzles": [{"number": 1951, "leaf": 0, "box": [0, 0, 1, 1]}]}))
check("its rescan's near title is due to be read, past the blanket reason",
      fa.blanket_or_fix(near, "titles changed") == fa.INDY_TITLED)
check("once read it is not due", not fa.indy_titled_due(dict(near, verdicts=[{"number": 1951, "refused": "no reading parses"}])))
check("a rescan that found no near title is not due again",
      not fa.indy_titled_due(dict(far, scan=dict(far["scan"], **{fa.INDY_FAR_LOOKED: True}))))
check("another refusal of a far number is left alone",
      not fa.indy_titled_due(dict(far, verdicts=[dict(refused, refused="No 1 is already filed for another date")])))
day = fa.datetime.date(2004, 4, 12)
check("a 2004 'No. 5455 Monday 12 April' line is read", fa.indy_day_number("No. 5455 Monday 12 April", day, 5459) == 5455)
check("the glued line is read", fa.indy_day_number("5455Monday12April", day, 5459) == 5455)
check("another day's date is refused", fa.indy_day_number("No. 5455 Monday 19 April", day, 5459) is None)
check("another weekday is refused", fa.indy_day_number("No. 5455 Tuesday 12 April", day, 5459) is None)
check("a number far from the date's is refused", fa.indy_day_number("No. 9455 Monday 12 April", day, 5459) is None)

if fails:
    print("test_indy_titled: failed")
    sys.exit(1)
print("test_indy_titled: all passed")
