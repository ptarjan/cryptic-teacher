"""LATTICE_TITLED: the reason is due for a no-puzzle Gale-paper row of any paper but the Times, once (plain script, no pytest)."""
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa

spec = importlib.util.spec_from_file_location(
    "lattice_titled", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261214_2359_lattice_titled.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
for paper, edition in ((fa.GALE_SUNDAY_TIMES, "GaleSundayTimes1983UKEnglish/1983-08-14"),
                       (fa.GALE_TELEGRAPH, "GaleTelegraph1975UKEnglish/1975-03-01"),
                       (fa.GALE_FT, "GaleFT1984UKEnglish/1984-09-08")):
    key = sorted(fa.current_keys(paper))[0]
    row = {"edition": edition, "inputs": "x", "scanKey": key, "verdicts": [], "readAt": "2999-01-01T00:00:00+00:00",
           "scan": {"puzzles": [], "solutions": []}}
    assert not mod.rescan(row)  # read after the push (placeholder cutoff)
    row["readAt"] = "2026-11-01T00:00:00+00:00"
    assert mod.rescan(row), edition
    assert not mod.rescan({**row, "scan": {**row["scan"], fa.LATTICE_READ: True}})
    assert not mod.rescan({**row, "scan": {**row["scan"], "puzzles": [{"number": 1}]}})
tim = {"edition": "GaleTimes1950UKEnglish/1950-01-02", "inputs": "x", "verdicts": [], "readAt": "2026-11-01T00:00:00+00:00", "scan": {"puzzles": []}}
assert not mod.rescan(tim)
print("ok")
