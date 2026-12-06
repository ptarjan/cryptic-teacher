"""FT_SOL_RUN_ON: ft_run_on_solutions reads a "Solution N" heading with the next column run on after it, and the reason's
rescan (plain script, no pytest)."""
import datetime
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa

assert _path.__file__


def row_of(words):
    return [(i * 100, 10, i * 100 + 90, 30, w) for i, w in enumerate(words)]


# 2006-06-29 (title 12,188): spaced, run on by the next column's words; glued by the ch reader; the prize a fortnight back
spaced = row_of("28 Sense of remoteness from author's Solution 12,187 Tel 020 7439 0747 disappointed".split())
assert [n for n, _ in fa.ft_run_on_solutions([spaced], [12188])] == [12187]
glued = row_of(["turn(4)", "SOLUTION12,187", "Mon-Sat"])
assert [n for n, _ in fa.ft_run_on_solutions([glued], [12188])] == [12187]
two = row_of("Solution 10,642 Solution 10,631 returns, South can ruff".split())
assert sorted(n for n, _ in fa.ft_run_on_solutions([two], [10643])) == [10631, 10642]  # the day before's and the fortnight's prize
# a number the page's titles do not imply, and the words "Solution on Saturday", are no heading
assert not fa.ft_run_on_solutions([row_of("Solution 12,345 Tel".split())], [12188])
assert not fa.ft_run_on_solutions([row_of("Solution on Saturday July 14.".split())], [12188])
assert not fa.ft_run_on_solutions([row_of("Solution 12,188 Tel".split())], [12188])  # the title's own number
assert fa.FT_RUN_ON_LAGS == (1, 4, 5, 6, 10, 11, 12)

spec = importlib.util.spec_from_file_location(
    "ft_sol_run_on", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261231_2359_ft_sol_run_on.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
key = sorted(fa.current_keys(fa.GALE_FT))[0]
mod.hosts = lambda: {datetime.date(2006, 6, 29)}
row = {"edition": "GaleFT2006UKEnglish/2006-06-29", "inputs": "x", "scanKey": key, "verdicts": [],
       "readAt": "2026-11-01T00:00:00+00:00",
       "scan": {"date": "2006-06-29", "item": "GaleFT2006UKEnglish", "puzzles": [{"number": 12188, "leaf": 0, "box": [0, 0, 9, 9]}],
                "solutions": []}}
assert mod.rescan(row)
assert not mod.rescan({**row, "readAt": "2999-01-01T00:00:00+00:00"})  # read after the push
assert not mod.rescan({**row, "scan": {**row["scan"], fa.FT_SOL_RUN_ON: True}})  # looked over
assert not mod.rescan({**row, "scan": {**row["scan"], "date": "2006-06-30"}})  # prints no unanswered puzzle's solution
assert not mod.rescan({**row, "scan": {**row["scan"], "puzzles": []}})  # no title
assert not mod.rescan({**row, "edition": "GaleTelegraph2006UKEnglish/2006-06-29"})
print("ok")
