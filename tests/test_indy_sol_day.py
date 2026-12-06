"""INDY_SOL_DAY: indy_day_solutions reads a Gale Independent page's number-less "Yesterday's solution" / "Last Saturday's solution"
captions off whole-page words (run on by the next column), and the reason's rescan (plain script, no pytest)."""
import datetime
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa

assert _path.__file__


def row_of(words):
    return [(i * 100, 10, i * 100 + 90, 30, w) for i, w in enumerate(words)]


# 1993-06-19 (title 2080): yesterday's is the day before's, last Saturday's six back
yesterday = row_of(["Yesterday's", "solution", "Villeneuve", "dismissed"])
assert [n for n, _ in fa.indy_day_solutions([yesterday], [2080])] == [2079]
saturday = row_of("Last Saturday's solution 13 KINGCUP".split())
assert [n for n, _ in fa.indy_day_solutions([saturday], [2080])] == [2074]
weekday = row_of("Tuesday's Solution reports from Bridgetown".split())
assert [n for n, _ in fa.indy_day_solutions([weekday], [2927])] == [2926]
# "solutions" (the Concise's) and no title or too many titles are none
assert not fa.indy_day_solutions([row_of("Send solutions to the Saturday".split())], [2080])
assert not fa.indy_day_solutions([yesterday], [])
assert not fa.indy_day_solutions([yesterday], [1, 2, 3, 4])

spec = importlib.util.spec_from_file_location(
    "indy_sol_day", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261231_2359_indy_sol_day.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
key = sorted(fa.current_keys(fa.GALE_INDEPENDENT))[0]
mod.hosts = lambda: {datetime.date(1993, 6, 19)}
row = {"edition": "GaleIndependent1993UKEnglish/1993-06-19", "inputs": "x", "scanKey": key, "verdicts": [],
       "readAt": "2026-11-01T00:00:00+00:00",
       "scan": {"date": "1993-06-19", "item": "GaleIndependent1993UKEnglish", "puzzles": [{"number": 2080, "leaf": 0, "box": [0, 0, 9, 9]}],
                "solutions": []}}
assert mod.rescan(row)
assert not mod.rescan({**row, "readAt": "2999-01-01T00:00:00+00:00"})  # read after the push
assert not mod.rescan({**row, "scan": {**row["scan"], fa.INDY_SOL_DAY: True}})  # looked over
assert not mod.rescan({**row, "scan": {**row["scan"], "date": "1993-06-20"}})  # prints no unanswered puzzle's solution
assert not mod.rescan({**row, "scan": {**row["scan"], "puzzles": []}})  # no title
assert not mod.rescan({**row, "edition": "GaleTelegraph1993UKEnglish/1993-06-19"})
print("ok")
