"""MISFIT_ALONE: a clue whose number names no light its count fills takes the one free light its count fills; the reason's due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None  # an older reason may claim a row read before the placeholder cutoff
spec = importlib.util.spec_from_file_location("misfit_alone", Path(__file__).resolve().parent.parent / "tools/reasons/20261208_2359_misfit_alone.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Lights: 14-across 10 cells, 24-across 8 cells. The first "14" clue (count 10) fits 14; the second (count 8, its number misread
# for 24) names the taken 14 and was left unlaid until now.
fa.rg.light_cells = lambda grid: {(14, "across"): [(0, i) for i in range(10)], (24, "across"): [(5, i) for i in range(8)]}


def clue(n, text, enum):
    return {"tokens": [{n}], "text": text, "enums": {enum}, "see": None}


# The misfit prints first, so no laid neighbours leave the free light between them (the numberless pass would take it).
parsed = {"across": [clue(14, "Greek letters mixed", "8"), clue(14, "Old stone circle", "10")], "down": []}
out, _ = fa.lay_loose(parsed, None, taken=set(), fits_alone=True)
assert out["14-across"][0] == "Old stone circle" and out["24-across"][0] == "Greek letters mixed", out
out, _ = fa.lay_loose(parsed, None, taken=set(), fits_alone=False)
assert "24-across" not in out, out

v = {"id": "times-1", "number": 1, "unfiled": 2, "imageDisagrees": "14-across: the enumeration reads as ['8'], the grid holds 10 letters",
     "blank": {"24-across": "no reading laid a clue on it"}}
row = {"edition": "GaleTimes1944UKEnglish/1944-06-10", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, refused="no reading parses")]))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, imageDisagrees=None)]))
print("ok")
