"""INDY_UNDER_LEFT: a Gale Independent refused row is due once for the under-grid window; the reason is ranked."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons
import edition_queue

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


reason = fix_reasons.registered()["20261206_2359_indy_under_left"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
row = {"edition": "GaleIndependent1994UKEnglish/1994-02-17", "readAt": "2026-11-17T15:36:45+00:00", "inputs": "x",
       "scan": {"date": "1994-02-17", "item": "GaleIndependent1994UKEnglish",
                "puzzles": [{"number": 2287, "leaf": 0, "box": [215, 3328, 2533, 3444]}], "solutions": []},
       "verdicts": [{"number": 2287, "leaf": 0, "refused": "no reading parses"}]}
check("a refused row is due", bool(reason.due(row)))
check("a row read after the push is not due", not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00")))
check("a filed row is not due", not reason.due(dict(row, verdicts=[{"number": 2287, "leaf": 0, "clues": 30}])))
check("a Sunday row is not due", not reason.due(dict(row, edition="GaleIndependentSunday1994UKEnglish/1994-02-20")))
check("all unfiled-first reasons are ranked", all(r in fa.RANKS for r in edition_queue.UNFILED_FIRST))
raise SystemExit(1 if fails else 0)
