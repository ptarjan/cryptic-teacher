"""NUMBERLESS_ANY: fits_alone serves every Gale cryptic paper; the reason is due for a read-before row with a numberless clue."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None  # an older reason may claim a row read before the placeholder cutoff
spec = importlib.util.spec_from_file_location("numberless_any", Path(__file__).resolve().parent.parent / "tools/reasons/20261207_2359_numberless_any.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

for rel in ("GaleTimes1945UKEnglish/1945-03-01", "GaleTelegraph1990UKEnglish/1990-03-01", "GaleFT1988UKEnglish/1988-03-01"):
    assert fa.numberless_fit_on(fa.paper_of(Path(rel)), None), rel
v = {"id": "times-1", "number": 1, "unfiled": 2, "imageDisagrees": "across clue [] names no light the grid numbers after 19",
     "blank": {"20-across": "no reading laid a clue on it"}}
row = {"edition": "GaleTimes1945UKEnglish/1945-03-01", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, refused="no reading parses")]))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, imageDisagrees=None)]))
print("ok")
