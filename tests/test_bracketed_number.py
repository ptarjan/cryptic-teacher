"""BRACKETED_NUMBER: a title read as no number near its date's is the one number the filed neighbours leave the day, else refused."""
import datetime

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


D = datetime.date
paper = fa.GALE_INDEPENDENT
held = fa.Held({1960: D(1993, 1, 30), 1961: D(1993, 2, 1), 1963: D(1993, 2, 3), 1964: D(1993, 2, 4)})
day = D(1993, 2, 2)
check("the one number between neighbours that run unbroken", fa.bracketed_number(2, day, held, paper) == 1962)
check("a heading that names the day before's agrees", fa.bracketed_number(2, day, held, paper, [1961]) == 1962)
check("a heading read near the count that names another puzzle refuses", fa.bracketed_number(2, day, held, paper, [1990]) is None)
check("a garbled heading far from the count is ignored", fa.bracketed_number(2, day, held, paper, [5]) == 1962)
check("neighbours that skip a number refuse", fa.bracketed_number(2, day, fa.Held({1961: D(1993, 2, 1), 1964: D(1993, 2, 3)}), paper) is None)
check("a number filed for another day refuses", fa.bracketed_number(
    2, day, fa.Held({1961: D(1993, 2, 1), 1962: D(1993, 3, 9), 1963: D(1993, 2, 3)}), paper) is None)
check("a day held under another number refuses", fa.bracketed_number(
    2, day, fa.Held({1961: D(1993, 2, 1), 1999: D(1993, 2, 2), 1963: D(1993, 2, 3)}), paper) is None)
check("one neighbour only refuses", fa.bracketed_number(2, day, fa.Held({1961: D(1993, 2, 1)}), paper) is None)
check("a doubled figure is the number", fa.bracketed_number(11962, day, held, paper) == 1962)
check("another series' number refuses", fa.bracketed_number(422, day, held, paper) is None)

reason = fix_reasons.registered()["20261231_2359_bracketed_number"]
check("reason ranked", reason.text in fa.RANKS and reason.rank == 2)
row = {"edition": "GaleIndependent1993UKEnglish/1993-02-02", "readAt": "2026-12-10T15:00:00+00:00", "inputs": "x",
       "scan": {"date": "1993-02-02", "item": "GaleIndependent1993UKEnglish", "puzzles": [], "solutions": []},
       "verdicts": [{"number": 2, "leaf": 0, "cause": "number-date-mismatch",
                     "refused": "No 2 is not near the 1972 the date 1993-02-02 implies: the item's date is wrong"}]}
real_held, real_defer = fa.held_dates, fa.deferring_reason
fa.held_dates, fa.deferring_reason = lambda series: held, lambda r: None
try:
    check("a refused row the neighbours bracket is due", bool(reason.due(row)))
    check("a row read after the push is not due", not reason.due(dict(row, readAt="2999-01-01T00:00:00+00:00")))
    check("a filed row is not due", not reason.due(dict(row, verdicts=[{"number": 1962, "id": "independent-1962", "refused": None}])))
    fa.held_dates = lambda series: fa.Held({1961: D(1993, 2, 1)})
    check("a row the neighbours do not bracket is not due", not reason.due(row))
finally:
    fa.held_dates, fa.deferring_reason = real_held, real_defer
raise SystemExit(1 if fails else 0)
