"""LOST_LINE: a light no reading laid a clue on is read in the band where its line stands; the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None  # an older reason may claim a row read before the placeholder cutoff
spec = importlib.util.spec_from_file_location("lost_line", Path(__file__).resolve().parent.parent / "tools/reasons/20261209_2359_lost_line.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# One DOWN column: 8 down ends on a count, 13 down's line is lost whole, 14 down follows after a gap of two line pitches.
col = [(100, 120, 600, 900, "DOWN"), (130, 150, 600, 900, "8 Starts to suggest nobbling a"), (152, 172, 620, 860, "racehorse? Beat it! (5,4)."),
       (210, 230, 600, 900, "14 Fizzy drink was rated nothing"), (232, 252, 620, 760, "special (4,5).")]
lengths = {"8-down": 9, "13-down": 11, "14-down": 9}
band = fa.lost_line_band({"ch": [col]}, "13-down", lengths)
assert band == (172, 210, 600, 900), band
# A gap under a line's height is no lost line.
tight = col[:3] + [(174, 194, 600, 900, "14 Fizzy drink was rated nothing")]
assert fa.lost_line_band({"ch": [tight]}, "13-down", lengths) is None
# A light whose own line holds words is not a lost line.
whole = col[:3] + [(172, 192, 600, 900, "13 Wordy clue about nothing (6,5)."), (210, 230, 600, 900, "14 Fizzy drink was rated nothing")]
assert fa.lost_line_band({"ch": [whole]}, "13-down", lengths) is None
# A number and a count alone: its own line.
bare = col[:3] + [(180, 200, 616, 700, "13 (6,5)."), col[3]]
assert fa.lost_line_band({"ch": [bare]}, "13-down", lengths) == (180, 200, 600, 900)

fa.ocr_retry.read_line = lambda img, band: {f"v{i}": "13 Cheat some Soho customers (6,5)." for i in range(3)}
laid = {"13-down": ("", None, None)}
blank = {"13-down": "no reading laid a clue on it"}
l2, b2, got = fa.lost_lines(object(), {"ch": [col]}, laid, blank, lengths)
assert got == {"13-down"} and not b2 and l2["13-down"][1] == "6,5" and l2["13-down"][0].startswith("Cheat some"), (l2, b2)
# A count that fills no light leaves it blank.
fa.ocr_retry.read_line = lambda img, band: {f"v{i}": "13 Cheat some Soho customers (5)." for i in range(3)}
l3, b3, got = fa.lost_lines(object(), {"ch": [col]}, laid, blank, lengths)
assert not got and b3 == blank

v = {"id": "times-1", "number": 1, "unfiled": 1, "blank": {"13-down": "no reading laid a clue on it"}}
row = {"edition": "GaleTimes1995UKEnglish/1995-07-22", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, blank={"13-down": "starts mid-clue"})]))
print("ok")
