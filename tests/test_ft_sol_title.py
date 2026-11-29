"""FT_SOL_TITLE: ft_sol_titled's solution heading read and the reason's rescan (plain script, no pytest)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa  # noqa: E402

for text, want in (("Solution to Puzzle No.6,498", 6498), ("Selutlen to Puzzle No.6,437", 6437),
                   ("Solution co Puzzle No.6.515", 6515), ("Solution to Puzzle No. 4,757", 4757)):
    m = fa.FT_SOL_HEAD.search(fa.mend_misreads(text))
    assert m and int(m.group(1) + m.group(2)) == want, text
assert not fa.FT_SOL_HEAD.search("Solution and Winners of Puzzle")
assert not fa.FT_SOL_HEAD.search("prize puzzle will be published")

import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location(
    "ft_sol_title", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261129_2359_ft_sol_title.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
key = sorted(fa.current_keys(fa.GALE_FT))[0]
row = {"edition": "GaleFT1987UKEnglish/1987-12-04", "inputs": "x", "scanKey": key, "verdicts": [], "readAt": "2999-01-01T00:00:00+00:00",
       "scan": {"date": "1987-12-04", "item": "GaleFT1987UKEnglish", "puzzles": [], "solutions": [], "wholeUntitled": True}}
# read after the push: not due (placeholder cutoff)
assert not mod.rescan(row)
row["readAt"] = "2026-11-01T00:00:00+00:00"
assert mod.rescan(row)
assert not mod.rescan({**row, "scan": {**row["scan"], fa.FT_SOL_LOOKED: True}})
assert not mod.rescan({**row, "scan": {**row["scan"], "date": "1987-12-05"}})  # a Saturday
print("ok")
