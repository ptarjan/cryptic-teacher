"""TELE_SOL_RUN_ON: tele_run_on_solutions reads a Gale Telegraph "SOLUTION No. N" heading with the next column run on after it
(the shared run_on_solutions, also the Gale FT's), and the reason's rescan (plain script, no pytest)."""
import datetime
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa
import code_facts; code_facts.seed()  # what tools/ code reaches is read from the facts kept by each file's bytes, not parsed again here

assert _path.__file__


def row_of(words):
    return [(i * 100, 10, i * 100 + 90, 30, w) for i, w in enumerate(words)]


# 1987-07-30 (title 19,135): glued to its number and run on; spaced "No."; the number's own word
glued = row_of(["m.(29ft)", "SOLUTIONNo.19,134", "subecttbotrddmsndciinn"])
assert [n for n, _ in fa.tele_run_on_solutions([glued], [19135])] == [19134]
spaced = row_of("ive 16 To SOLUTION No. 15,301 DHOPTHECASE Gross".split())
assert [n for n, _ in fa.tele_run_on_solutions([spaced], [15302])] == [15301]
# a Quick Solution, a prize heading ("of" after the word), the title's own number and a number the title does not imply are none
assert not fa.tele_run_on_solutions([row_of("y's Quick Solution 21.51 p.m.".split())], [15302])
assert not fa.tele_run_on_solutions([row_of("PRIZE SOLUTION of MARCH 24-No.19,960 High".split())], [19967])
assert not fa.tele_run_on_solutions([row_of("SOLUTION No. 15,302 Gross".split())], [15302])
assert not fa.tele_run_on_solutions([row_of("SOLUTION No. 12,345 Gross".split())], [15302])
# the box is the Telegraph's solution span wide
box = fa.tele_run_on_solutions([glued], [19135])[0][1]
assert box[2] - box[0] == fa.TELEGRAPH_SOLUTION_SPAN
# the FT's reader is the same function with its lags and span
ft = row_of("Sense of Solution 12,187 Tel 020".split())
assert [n for n, _ in fa.ft_run_on_solutions([ft], [12188])] == [12187]
assert fa.ft_run_on_solutions([ft], [12188])[0][1][2] - fa.ft_run_on_solutions([ft], [12188])[0][1][0] == fa.FT_SOLUTION_SPAN

spec = importlib.util.spec_from_file_location(
    "tele_sol_run_on", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261231_2359_tele_sol_run_on.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
key = sorted(fa.current_keys(fa.GALE_TELEGRAPH))[0]
mod.hosts = lambda: {datetime.date(1987, 7, 30)}
row = {"edition": "GaleTelegraph1987UKEnglish/1987-07-30", "inputs": "x", "scanKey": key, "verdicts": [],
       "readAt": "2026-11-01T00:00:00+00:00",
       "scan": {"date": "1987-07-30", "item": "GaleTelegraph1987UKEnglish", "puzzles": [{"number": 19135, "leaf": 0, "box": [0, 0, 9, 9]}],
                "solutions": []}}
assert mod.rescan(row)
assert not mod.rescan({**row, "readAt": "2999-01-01T00:00:00+00:00"})  # read after the push
assert not mod.rescan({**row, "scan": {**row["scan"], fa.TELE_SOL_RUN_ON: True}})  # looked over
assert not mod.rescan({**row, "scan": {**row["scan"], "date": "1987-07-31"}})  # prints no unanswered puzzle's solution
assert not mod.rescan({**row, "scan": {**row["scan"], "puzzles": []}})  # no title
assert not mod.rescan({**row, "edition": "GaleFT1987UKEnglish/1987-07-30"})
print("ok")
