"""SIDE_LADDER: a clue list no 15x15 holds is backsolved at the other odd sides; the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
import file_trove_puzzles as ftp


def clue(n, length):
    return {"tokens": [{n}], "enums": {str(length)}, "see": None}


# Lights too long for a 9 or 11 side are not tried there.
# A symmetric grid's across lights mirror (clue_spec), so the long light has its twin.
parsed = {"across": [clue(1, 13), clue(5, 4), clue(9, 13)], "down": [clue(1, 4), clue(2, 3)]}
sides = ftp.ladder_sides(parsed)
assert sides[0] == 13 and 9 not in sides and 11 not in sides, sides
# An empty 15x15 goes on down the ladder to the first side that finds a grid; a scan's grid ends it.
calls = []


def fake(parsed, image=None, side=None, blank=()):
    calls.append(side)
    return (None, "the search found no grid") if side != 13 else (["grid13"], None)


real = ftp.rebuild
ftp.rebuild = fake
try:
    assert ftp.rebuild_sides(parsed) == (["grid13"], None) and calls == [None, 13], calls
    calls.clear()
    assert ftp.rebuild_sides(parsed, [["x"]]) == (None, "the search found no grid") and calls == [None]
finally:
    ftp.rebuild = real

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("side_ladder", Path(__file__).resolve().parent.parent / "tools/reasons/20261212_2359_side_ladder.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
v = {"number": 999999, "pending": "no grid: the search found no grid", "imageUnread": "too few neighbouring white cells to measure the lattice"}
row = {"edition": "GaleIndependentSunday2002UKEnglish/2002-12-29", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, pending="no grid: the search ran out of budget")]))
assert not mod.REASON.due(dict(row, verdicts=[{k: x for k, x in v.items() if k != "imageUnread"}]))
print("ok")
