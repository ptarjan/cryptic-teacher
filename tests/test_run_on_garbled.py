"""RUN_ON_GARBLED: the run-on "Solution N" readers take the heading as the readers tear it, and the reason's rescan (plain script, no pytest)."""
import datetime
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa

assert _path.__file__


def row_of(words):
    return [(i * 100, 10, i * 100 + 90, 30, w) for i, w in enumerate(words)]


# the torn word and the garbled "No." the Telegraph's reader takes (title 10,936: the day before's number is 10,935)
for text in ("SOLUTION-NO.10.935", "SOLUTIO\u3001 10.935", "SOLUTION WO\u3001 10.935", "SolutionND.10.935", "SOLUTION No. 10,935"):
    assert [n for n, _ in fa.tele_run_on_solutions([row_of(["x", *text.split(" ", 1)])], [10936])] == [10935], text
# the heading's word and its number apart: "SOLUTIO" then "WO、 10.935" in the next words
assert [n for n, _ in fa.tele_run_on_solutions([row_of(["SOLUTIO", "WO\u3001", "10.935", "rest"])], [10936])] == [10935]
# a number the titles do not imply, the title's own number, and words that are no "Solution", are no heading
assert not fa.tele_run_on_solutions([row_of(["SOLUTION", "WO\u3001", "10.940"])], [10936])
assert not fa.tele_run_on_solutions([row_of(["SOLUTION", "No.", "10,936"])], [10936])
assert not fa.tele_run_on_solutions([row_of(["Solitude", "No.", "10,935"])], [10936])
# the FT's reader takes the torn word too, and the old shapes still stand
assert [n for n, _ in fa.ft_run_on_solutions([row_of(["28", "SOLUTIO", "12,187", "Tel"])], [12188])] == [12187]
assert [n for n, _ in fa.ft_run_on_solutions([row_of(["turn(4)", "SOLUTION12,187", "Mon-Sat"])], [12188])] == [12187]
assert not fa.ft_run_on_solutions([row_of(["Solution", "12,345", "Tel"])], [12188])

spec = importlib.util.spec_from_file_location(
    "run_on_garbled", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261231_2359_run_on_garbled.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mod.older().hosts = lambda paper: {datetime.date(1962, 3, 16)}
key = sorted(fa.current_keys(fa.GALE_TELEGRAPH))[0]
row = {"edition": "GaleTelegraph1962UKEnglish/1962-03-16", "inputs": "x", "scanKey": key, "verdicts": [], "readAt": "2026-11-01T00:00:00+00:00",
       "scan": {"date": "1962-03-16", "item": "GaleTelegraph1962UKEnglish", "puzzles": [{"number": 11298, "leaf": 0, "box": [0, 0, 9, 9]}],
                "solutions": []}}
gains = fa.run_on_garbled_gains
try:
    fa.run_on_garbled_gains = lambda d, found: True
    assert mod.rescan(row)
    assert mod.rescan({**row, "scan": {**row["scan"], fa.TELE_SOL_RUN_ON: True}})  # looked over by the narrower shapes: due again
    assert not mod.rescan({**row, "scan": {**row["scan"], fa.RUN_ON_GARBLED: True}})
    assert not mod.rescan({**row, "edition": "GaleSundayTimes1962UKEnglish/1962-03-16"})
    assert not mod.rescan({**row, "scan": {**row["scan"], "date": "1962-03-17"}})
    fa.run_on_garbled_gains = lambda d, found: False
    assert not mod.rescan(row)
finally:
    fa.run_on_garbled_gains = gains
assert not fa.run_on_garbled_gains(fa.Path("GaleTimes1962UKEnglish/1962-03-16"), row["scan"])  # a paper with no run-on reader
print("ok")
