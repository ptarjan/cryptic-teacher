"""IOS_UNDER: an Independent on Sunday page of 2000 and before is read once more from the columns under its grid (the
"iosunder" window, never the left crop); its refused row is due once."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons
import edition_queue

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


d = fa.Path("GaleIndependentSunday2000UKEnglish/2000-10-01")
paper = fa.paper_of(d)
grid = (992, 1785, 1714, 2503)
check("the layout's read takes the left crop", fa.indy_sunday_beside(paper, d, grid))
check("the iosunder window does not", not fa.indy_sunday_beside(paper, d, grid, "iosunder"))
reason = fix_reasons.registered()["20261128_2359_ios_under"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
row = {"edition": str(d), "readAt": "2026-11-18T15:36:45+00:00", "inputs": "x",
       "scan": {"date": "2000-10-01", "item": "GaleIndependentSunday2000UKEnglish",
                "puzzles": [{"number": 556, "leaf": 0, "box": [990, 1652, 1671, 1685]}], "solutions": []},
       "verdicts": [{"number": 556, "leaf": 0, "refused": "no reading parses",
                     "unparsed": {"ch": "no ACROSS and DOWN lists under the grid"}}]}
fa.specific_fix_reason = lambda r: None  # an older reason may claim a row read before the placeholder cutoff
check("a refused row is due", bool(reason.due(row)))
check("a row read after the push is not due", not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00")))  # any time after the push stamps REREAD
check("a 2001 row is not due", not reason.due(dict(row, edition="GaleIndependentSunday2001UKEnglish/2001-10-01")))
check("all unfiled-first reasons are ranked", all(r in fa.RANKS for r in edition_queue.UNFILED_FIRST))
raise SystemExit(1 if fails else 0)
