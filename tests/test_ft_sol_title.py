"""FT_SOL_TITLE: ft_sol_titled's solution heading read and the reason's rescan (plain script, no pytest)."""
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa

for text, want in (("Solution to Puzzle No.6,498", 6498), ("Selutlen to Puzzle No.6,437", 6437),
                   ("Solution co Puzzle No.6.515", 6515), ("Solution to Puzzle No. 4,757", 4757)):
    m = fa.FT_SOL_HEAD.search(fa.mend_misreads(text))
    assert m and int(m.group(1) + m.group(2)) == want, text
assert not fa.FT_SOL_HEAD.search("Solution and Winners of Puzzle")
assert not fa.FT_SOL_HEAD.search("prize puzzle will be published")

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

# FT_SOL_LOOSE: the heading read by shape (r351), and its reason
for text, want in (("Selution to Pusle No.6,221", 6221), ("Salutien ta Pule Ne 6.314", 6314), ("Solution to Perzie No. 6,388", 6388),
                   ("Soiution to puze No.6,455", 6455), ("Solution to Puizle No 6,447", 6447), ("Selutiea ta Pule Ne.6.319 INITIAL", 6319)):
    m = fa.FT_SOL_HEAD.search(fa.mend_misreads(text))
    assert m and int(m.group(1) + m.group(2)) == want, text
assert not fa.FT_SOL_HEAD.search("The solution to last Saturday's")
spec2 = importlib.util.spec_from_file_location(
    "ft_sol_loose", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261218_2359_ft_sol_loose.py"))
loose = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(loose)
lrow = {**row, "readAt": "2026-11-21T00:00:00+00:00", "scan": {**row["scan"], "date": "1987-04-23", fa.FT_SOL_LOOKED: True}}
assert loose.rescan(lrow)
assert not loose.rescan({**lrow, "readAt": "2999-01-01T00:00:00+00:00"})
assert not loose.rescan({**lrow, "scan": {**lrow["scan"], fa.FT_SOL_LOOSE: True}})
assert not loose.rescan({**lrow, "scan": {**lrow["scan"], "date": "1987-04-06"}})  # a Monday
print("ok loose")
