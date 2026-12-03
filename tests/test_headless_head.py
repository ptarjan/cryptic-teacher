"""HEADLESS_HEAD: a first light with no heading over its column takes the lines above the first numbered clue as its band; due()."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

fa.specific_fix_reason = lambda r: None
spec = importlib.util.spec_from_file_location("headless_head", Path(__file__).resolve().parent.parent / "tools/reasons/20261227_2359_headless_head.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# The column opens on its first clue's two lines (number lost), then 9 across.
col = [(100, 120, 238, 456, "Thequalityof Van"), (122, 142, 236, 407, "Tromp ? (5, 7)."),
       (160, 180, 198, 458, "9 They have an eye"), (182, 202, 235, 457, "for a needle (9).")]
lengths = {"1-across": 12, "9-across": 9}
band = fa.lost_line_band({"ch": [col]}, "1-across", lengths)
assert band is not None and band[0] == 100 and band[1] == 160, band
# Nothing above the first numbered clue: no band.
assert fa.lost_line_band({"ch": [col[2:]]}, "1-across", lengths) is None

v = {"id": "times-1", "number": 1, "unfiled": 1, "blank": {"1-across": "no reading laid a clue on it"}}
row = {"edition": "GaleTimes1960UKEnglish/1960-01-14", "inputs": "x", "readAt": "2026-11-01T00:00:00+00:00", "verdicts": [v]}
assert mod.REASON.due(row)
assert not mod.REASON.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))
assert not mod.REASON.due(dict(row, verdicts=[dict(v, blank={"5-down": "no reading laid a clue on it"})]))
print("ok")
