"""COLUMN_BREAK: a clue set across a column break is read from the head band under the clue before it plus the orphan tail above the next."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("column_break", Path(__file__).resolve().parent.parent / "tools/reasons/20261217_2359_column_break.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# ACROSS: 19 ends a column on a count (22's head, lost, would stand under it), 22's tail opens the next column, 23 follows.
left = [(100, 120, 100, 400, "ACROSS"), (130, 150, 100, 400, "19 He is brought to account,"), (152, 172, 120, 300, "hence the pain (4).")]
right = [(130, 150, 500, 800, "nephew's nest (6)."), (152, 172, 500, 800, "23 Princely counsel in his"), (174, 194, 520, 700, "face (8).")]
lengths = {"19-across": 4, "22-across": 6, "23-across": 8}
split = fa.lost_line_split({"ch": [left, right]}, "22-across", lengths)
assert split and split[1] == "nephew's nest (6)." and split[0][0] == 172 and split[0][2:] == (100, 400), split
# one column holding both neighbours is LOST_LINE's, not a break
assert fa.lost_line_split({"ch": [left + right]}, "22-across", lengths) is None
# a tail that closes on no count is no tail
bad = [(130, 150, 500, 800, "nephew's nest"), right[1], right[2]]
assert fa.lost_line_split({"ch": [left, bad]}, "22-across", lengths) is None

fa.ocr_retry.read_line = lambda img, band: {f"v{i}": "22 Uncle Paul and the" for i in range(3)}
laid = {"22-across": ("", None, None)}
blank = {"22-across": "no reading laid a clue on it"}
fa.lost_line_band = lambda cols, lid, lengths: None
l2, b2, got = fa.lost_lines(object(), {"ch": [left, right]}, laid, blank, lengths)
assert got == {"22-across"} and not b2 and l2["22-across"][1] == "6", (l2, b2)

v = {"id": "times-1", "number": 1, "unfiled": 1, "blank": {"22-across": "no reading laid a clue on it"}}
row = {"edition": "GaleTimes1942UKEnglish/1942-09-19", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
print("ok")
