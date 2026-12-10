#!/usr/bin/env python3
# Which Gale editions print the answers to puzzles we hold unanswered (tools/gale_solutions.py)?
#
#     python3 tests/test_gale_solutions.py
import datetime

import _path  # puts tools/ on sys.path
import gale_solutions as gs

D = datetime.date
# The next day's issue; a Saturday's the week or fortnight on; the Sunday papers' a week on.
assert gs.lags("telegraph", D(1970, 6, 19)) == (1,)  # a Friday puzzle: Saturday's issue
assert gs.lags("telegraph", D(1970, 6, 20)) == (2, 9, 7)  # solution_serving.LAGS' three Saturday lags
assert gs.lags("ftcryptic", D(1980, 3, 8)) == (7, 14)
assert gs.lags("ftcryptic", D(2003, 5, 12)) == (1, 14)  # the 2000s prize puzzle: a fortnight on
assert gs.lags("ftcryptic", D(1980, 3, 10)) == (1,)
assert gs.lags("ftcryptic", D(1995, 5, 8)) == (1, 14) and gs.lags("ftcryptic", D(1999, 11, 1)) == (1, 14)  # 1990s Mondays too
assert gs.lags("ftcryptic", D(1994, 12, 12)) == (1,)
assert gs.lags("independent", D(1996, 1, 24)) == (1,) and gs.lags("independent", D(1996, 1, 27)) == (7,)
assert gs.lags("sundaytel", D(1966, 7, 3)) == (7,) and gs.lags("sundaytimes", D(1960, 4, 24)) == (7,)
# The Independent on Sunday's concise: its key is that paper's page the Sunday a week on.
assert gs.lags("iosconcise", D(2008, 2, 3)) == (7,) and gs.PRODUCT["iosconcise"] == "INDA"

unsolved = {"telegraph": ["1970-06-19"], "ftcryptic": ["2003-05-12"], "independent": [], "sundaytel": ["1966-07-03"],
            "sundaytimes": [], "times": ["1977-05-28"], "beelzebub": [], "indysunday": [], "iosconcise": ["2008-02-03"]}
gs.unsolved = lambda series: unsolved[series]
item = lambda prod, day: f"{prod}{day.year}"
years = lambda prod, day: range(1925, 2011) if prod != "TTDA" else range(1930, 2015)
laid = {"TTDA1977/1977-05-30"}  # the Times' Monday after the Saturday puzzle is on disk
got = gs.solution_days(laid, D(2026, 12, 6), item, years)
# The Saturday Telegraph is wanted though it is laid for no puzzle of its own; a laid Times Monday is not; the FT
# fortnight page and its next-day page both are; the Sunday paper's is the date a week on.
assert got == [("TGRH", D(1970, 6, 20)), ("FTHA", D(2003, 5, 13)), ("FTHA", D(2003, 5, 26)), ("TGRH", D(1966, 7, 10)),
               ("INDA", D(2008, 2, 10))], got
# A holiday's solution is in the next issue.
shut = {D(1970, 6, 20), D(1970, 6, 21)}
assert ("TGRH", D(1970, 6, 22)) in gs.solution_days(laid, D(2026, 12, 6), item, years, no_issue=lambda p, d: d in shut)
# Nothing in the future, nothing outside Gale's years.
assert [r for r in gs.solution_days(set(), D(1970, 6, 19), item, years) if r[1] > D(1970, 6, 19)] == []
assert gs.solution_days(set(), D(2026, 12, 6), item, lambda p, d: range(1980, 1990)) == []
print("ok")
