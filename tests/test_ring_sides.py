"""RING_SIDES: window_cut sees a window edge through print; the reason's due() takes an incomplete unringed read only."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import crop_window
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("ring_sides", Path(__file__).resolve().parent.parent / "tools/reasons/20261229_2359_ring_sides.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

edge = 1000
cut = [[[(edge - 80 - 10 * k, 100 + 30 * k, edge - crop_window.EDGE, 120 + 30 * k, "w") for k in range(crop_window.CUT)]]]
assert fa.window_cut(cut, edge)
assert not fa.window_cut([[[(100, 100, 200, 120, "w")] * crop_window.CUT]], edge)

v = {"number": 1, "complete": False, "window": "lead", "blank": {"1-down": "no reading laid a clue on it"}}
row = {"edition": "GaleTelegraph1941UKEnglish/1941-03-12", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, window="ringed")]))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, refused="no reading parses")]))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, blank={})]))
print("ok")
