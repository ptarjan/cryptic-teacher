"""COLUMN_TOP: a clue whose head stands above the next column's first read line gets that room as its band; due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("column_top", Path(__file__).resolve().parent.parent / "tools/reasons/20261228_2359_column_top.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Column one ends on 23's count; column two opens on a stray fragment, then 25 (24's number and first line cut off).
one = [(970, 990, 100, 400, "ACROSS"), (1000, 1022, 100, 400, "22 Dalliance (6)."), (1030, 1052, 100, 400, "23 Sudden end (3, 5).")]
two = [(1000, 1020, 500, 800, "that"), (1022, 1044, 500, 800, "posited in the nest ? (6)."), (1050, 1072, 500, 800, "25 Musical response (8).")]
lengths = {"22-across": 6, "23-across": 8, "24-across": 6, "25-across": 8}
band = fa.lost_line_top({"ch": [one, two]}, "24-across", lengths)
assert band is not None and band[1] == 1050 and band[0] < 1000 and band[2:] == (500, 800), (
    f"lost_line_top gave {band} for the column-top fixture above. A change to lost_line_top (or the ACROSS-heading / column "
    "detection it uses) moved it: if the new rule is intended, edit the fixture lines `one`/`two` here to what the "
    "rule now needs (the 12-03 change added the ACROSS heading line to `one`); else restore the old behaviour")
# A numbered line over the clue after it: not a column top.
assert fa.lost_line_top({"ch": [one, [(1000, 1020, 500, 800, "24 x (6)."), two[2]]]}, "24-across", lengths) is None
# Both clues in one column: LOST_LINE's own band, not this one.
assert fa.lost_line_top({"ch": [one + two[2:]]}, "24-across", lengths) is None

v = {"id": "times-1", "number": 1, "unfiled": 1, "blank": {"24-across": "no reading laid a clue on it"}}
row = {"edition": "GaleTimes1944UKEnglish/1944-06-10", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, blank={"1-across": "no reading laid a clue on it"})]))
print("ok")
