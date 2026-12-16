"""SOL_OVER_NUMBER: solution_over_number reads a "Solution to Puzzle" heading's number line the print lays out under it, and the
reason's rescan (plain script, no pytest)."""
import datetime
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa

assert _path.__file__

here = os.path.dirname(os.path.abspath(__file__))


def reason(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(here, "..", "tools", "reasons", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# the heading is the fewest words that read as it: the line's next column words are not part of it
assert fa.solution_heading_words([(0, 0, 90, 30, "Solution TO PUZZLE"), (100, 0, 190, 30, "phone circuits.")], 0)[0][4] == "Solution TO PUZZLE"
assert len(fa.solution_heading_words([(0, 0, 90, 30, "Solution"), (100, 0, 190, 30, "TOPUZZLE"), (200, 0, 290, 30, "x y")], 0)) == 2
# the lone word "Solution" is a heading, "resolution" and a longer word are not
assert fa.solution_heading_words([(0, 0, 90, 30, "Solution")], 0) is not None
assert fa.solution_heading_words([(0, 0, 90, 30, "resolution")], 0) is None
assert fa.solution_heading_words([(0, 0, 90, 30, "Solution")], 1) is None
# 1969-07-04 (expected 1,004, 1,000): "No.1,004" under a heading that goes on with run-on words
lines = [[(622, 4396, 946, 4434, "SOLUTION TO PUZZLE"), (988, 4417, 1157, 4451, "phone circuits.")], [(727, 4422, 841, 4455, "No.1,004")]]
assert [n for n, _ in fa.solution_over_number(lines, {1004, 999})] == [1004]
# a number the title does not imply is none; so is a number line above the heading's middle
assert not fa.solution_over_number(lines, {1100, 1101})
above = [[(622, 4396, 946, 4434, "SOLUTION TO PUZZLE")], [(727, 4360, 841, 4400, "No.1,004")]]
assert not fa.solution_over_number(above, {1004, 999})

# the reason: a scan stamped SOL_OVER_NUMBER, a paper sol_after_title does not read, or one whose words give no heading is not due
mod = reason("20261231_2359_sol_over_number")
older = mod.older()
older.hosts = lambda series: {datetime.date(1969, 7, 4)}
key = sorted(fa.current_keys(fa.GALE_FT))[0]
row = {"edition": "GaleFT1969UKEnglish/1969-07-04", "inputs": "x", "scanKey": key, "verdicts": [], "readAt": "2026-11-01T00:00:00+00:00",
       "scan": {"date": "1969-07-04", "item": "GaleFT1969UKEnglish", "puzzles": [{"number": 1005, "leaf": 0, "box": [0, 0, 9, 9]}],
                "solutions": []}}
gains = fa.sol_after_title_gains
try:
    fa.sol_after_title_gains = lambda d, found: True
    assert mod.rescan(row)
    assert mod.rescan({**row, "scan": {**row["scan"], fa.SOL_AFTER_TITLE: True}})  # looked over by the narrower reading: due again
    assert not mod.rescan({**row, "scan": {**row["scan"], fa.SOL_OVER_NUMBER: True}})
    assert not mod.rescan({**row, "edition": "GaleTimes1969UKEnglish/1969-07-04"})
    assert not mod.rescan({**row, "scan": {**row["scan"], "date": "1969-07-05"}})  # no unanswered puzzle's solution prints that day
    assert not mod.rescan({**row, "readAt": "2999-01-01T00:00:00+00:00"})
    fa.sol_after_title_gains = lambda d, found: False
    assert not mod.rescan(row)
finally:
    fa.sol_after_title_gains = gains
print("ok")
