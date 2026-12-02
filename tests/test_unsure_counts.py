"""UNSURE_COUNTS: an empty search over the printed counts is tried with one direction's counts unknown; the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
import file_trove_puzzles as ftp


def clue(n, length):
    return {"tokens": [{n}], "enums": {str(length)}, "see": None}


parsed = {"across": [clue(1, 4)], "down": [clue(1, 4)]}
calls = []
real, real_match = ftp.rebuild, ftp.match


def fake(parsed, image=None, side=None, blank=()):
    calls.append((side, blank))
    return (["g"], None) if blank == ("across",) and side == ftp.SIDE else (None, "the search found no grid")


ftp.rebuild, ftp.match = fake, lambda p, g: ({"1-across": 1}, None)
try:
    assert ftp.rebuild_sides(parsed) == (["g"], None), calls
    assert calls[0] == (None, ()) and (ftp.SIDE, ("down",)) in calls
    ftp.match = lambda p, g: (None, "disagrees")
    assert ftp.rebuild_sides(parsed) == (None, "the search found no grid")
    ftp.match = lambda p, g: ({}, None)
    ftp.rebuild = lambda *a, **k: (None, "the search ran out of budget")
    assert ftp.rebuild_unsure(parsed, (None, "x")) == (None, "x")
finally:
    ftp.rebuild, ftp.match = real, real_match

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("unsure_counts", Path(__file__).resolve().parent.parent / "tools/reasons/20261223_2359_unsure_counts.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
v = {"number": 999999, "pending": "no grid: the search found no grid", "imageUnread": "only 9 white cells found"}
row = {"edition": "GaleSundayTimes2002UKEnglish/2002-07-07", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, pending="no grid: the search ran out of budget")]))
print("ok")
