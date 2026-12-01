"""CENTRED_WORDS: a word overhanging its clue window's edge by under a line height is cut to the window; the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("centred_words", Path(__file__).resolve().parent.parent / "tools/reasons/20261210_2359_centred_words.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

wins = [(0, 906, 906, 100), (906, 1300, 1300, 100)]
rows = [[(903, 4457, 927, 4482, "6")], [(950, 4455, 1251, 4484, "Judge a French female in")], [(300, 4455, 904, 4484, "a left line")]]
out = fa.centred_lines(rows, wins)
assert out[0] == [(906, 4457, 927, 4482, "6")], out
assert out[1] == rows[1] and out[2] == rows[2]
# A head line's box ending past its window's right edge is cut to it.
over = [[(910, 100, 1310, 125, "16 One getting up in")], [(910, 130, 1200, 155, "x")]]
assert fa.centred_lines(over, wins)[0] == [(910, 100, 1300, 125, "16 One getting up in")]
# Nothing overhanging: the very list.
still = [rows[1]]
assert fa.centred_lines(still, wins) is still
# A word further out than a line height is not moved.
far = [[(850, 0, 960, 20, "wide")]]
assert fa.centred_lines(far, wins) is far

blank = {"6-down": "starts mid-clue"}
row = {"edition": "GaleIndependent1999UKEnglish/1999-12-07", "inputs": "x", "readAt": "2020-01-01T00:00:00+00:00",
       "verdicts": [{"unfiled": 1, "blank": blank}]}
assert mod.due(row)
assert not mod.due(dict(row, verdicts=[{"unfiled": 1, "blank": {"6-down": "no count read"}}]))
assert not mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
print("ok")
