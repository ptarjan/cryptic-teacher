"""FT_SOL_DJVU: ft_djvu_solutions reads an archive.org FT leaf's solution heading with "Puzzle" misspelt or a digit torn, as the
one number the page's titles imply, and the reason's rescan (plain script, no pytest)."""
import datetime
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa

assert _path.__file__


def row_of(text):
    return [(i * 100 + 5, 10, i * 100 + 90, 30, w) for i, w in enumerate(text.split())]


def numbers(text, title, weekday=2):
    return [n for n, _ in fa.ft_djvu_solutions([row_of(text)], [title], weekday)]


# Wednesday pages: the day before's number, from the misspelt or torn headings of the 12-06 audit
assert numbers("Solution to Puz/lc No. 5,039", 5040) == [5039]
assert numbers("Solution to Punk No. 5,957", 5958) == [5957]
assert numbers("SOLUTION TO PUZZLE No. 2^05", 2806) == [2805]
assert numbers("Solution to Puzzle No. &176", 5177) == [5176]
assert numbers("Solution to Puzzle No. 3,254", 5255) == [5254]  # a digit read for another: the one number the title implies
assert numbers("Solution to Puzzle No. 8,104", 6105) == [6104]
assert numbers("Solution to .Puzzle No. 5,747", 5748) == [5747]
# a clean number that is not the day before's, the title's own number and a heading with no number are none
assert not numbers("Solution to Puzzle No. 6,598", 6600)
assert not numbers("Solution to Puzzle No. 5,748", 5748)
assert not numbers("Sola lion I a Puzzle No.", 3801)
# Wednesday reads the day before's only; Saturday also a prize a week or a fortnight back
assert not numbers("Solution to Puzzle No. 5,042", 5048)
assert numbers("Solution to Puzzle No. 5,042", 5048, weekday=5) == [5042]
box = fa.ft_djvu_solutions([row_of("Solution to Puzzle No. 5,039")], [5040], 2)[0][1]
assert box[2] - box[0] == fa.FT_SOLUTION_SPAN

spec = importlib.util.spec_from_file_location(
    "ft_sol_djvu", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261231_2359_ft_sol_djvu.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
key = sorted(fa.current_keys(fa.FT))[0]
mod.hosts = lambda: {datetime.date(1982, 12, 2)}
mod.winners_due = lambda row: False
row = {"edition": "FinancialTimes1982UKEnglish/1982-12-02_28941", "inputs": "x", "scanKey": key, "verdicts": [],
       "readAt": "2026-11-01T00:00:00+00:00",
       "scan": {"date": "1982-12-02", "item": "FinancialTimes1982UKEnglish", "puzzles": [{"number": 5040, "leaf": 10, "box": [0, 0, 9, 9]}],
                "solutions": []}}
assert mod.rescan(row)
assert not mod.rescan({**row, "readAt": "2999-01-01T00:00:00+00:00"})  # read after the push
assert not mod.rescan({**row, "scan": {**row["scan"], fa.FT_SOL_DJVU: True}})  # looked over
assert not mod.rescan({**row, "scan": {**row["scan"], "date": "1982-12-03"}})  # prints no unanswered puzzle's solution
assert not mod.rescan({**row, "scan": {**row["scan"], "puzzles": []}})  # no title
assert not mod.rescan({**row, "edition": "GaleFT1982UKEnglish/1982-12-02"})
print("ok")
