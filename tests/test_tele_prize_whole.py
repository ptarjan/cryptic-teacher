"""TELE_PRIZE_WHOLE: tele_prize_whole_headings reads a Gale Telegraph Saturday prize heading whose second line starts above the
first line's foot (1993-05-03: "PRIZESolution Of" 3558-3590 over "APRIL24-No.20,920" from 3578), which telegraph_prize_headings
refuses, and the reason's rescan (plain script, no pytest)."""
import datetime
import importlib.util
import os

import _path
import file_archive_org_puzzles as fa

assert _path.__file__


def word(x, y, text, w=200, h=32):
    return (x, y, x + w, y + h, text)


# the cached words of the 1993-05-03 page: the heading's two rows, 20 px apart, their boxes overlapping by 12 px
head = [word(1017, 3558, "PRIZESolution"), word(1217, 3558, "Of", 21)]
rest = [word(1009, 3578, "APRIL24-No.20,920", 240)]
lines = [head, rest]
# title 20,927 (the Monday's): the Saturday's is seven back
assert [n for n, _ in fa.tele_prize_whole_headings(lines, [20927])] == [20920]
assert fa.telegraph_prize_headings(lines, [20927]) == []  # the old reader's flat 10 px allowance refuses it
# a second line clear under the first is read by both
clear = [word(1009, 3600, "APRIL24-No.20,920", 240)]
assert [n for n, _ in fa.tele_prize_whole_headings([head, clear], [20927])] == [20920]
assert [n for n, _ in fa.telegraph_prize_headings([head, clear], [20927])] == [20920]
# a number the title does not imply, a line above the heading, and a line far under it are none
assert not fa.tele_prize_whole_headings(lines, [20999])
assert not fa.tele_prize_whole_headings([[word(1009, 3500, "APRIL24-No.20,920", 240)], head], [20927])
assert not fa.tele_prize_whole_headings([head, [word(1009, 3800, "APRIL24-No.20,920", 240)]], [20927])
# the box is the Telegraph's solution span wide
box = fa.tele_prize_whole_headings(lines, [20927])[0][1]
assert box[2] - box[0] == fa.TELEGRAPH_SOLUTION_SPAN

spec = importlib.util.spec_from_file_location(
    "tele_prize_whole", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261231_2359_tele_prize_whole.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
key = sorted(fa.current_keys(fa.GALE_TELEGRAPH))[0]
mod.hosts = lambda: {datetime.date(1993, 5, 3)}
row = {"edition": "GaleTelegraph1993UKEnglish/1993-05-03", "inputs": "x", "scanKey": key, "verdicts": [],
       "readAt": "2026-11-01T00:00:00+00:00",
       "scan": {"date": "1993-05-03", "item": "GaleTelegraph1993UKEnglish", "puzzles": [{"number": 20927, "leaf": 0, "box": [0, 0, 9, 9]}],
                "solutions": []}}
assert mod.rescan(row)
assert not mod.rescan({**row, "readAt": "2999-01-01T00:00:00+00:00"})  # read after the push
assert not mod.rescan({**row, "scan": {**row["scan"], fa.TELE_PRIZE_WHOLE: True}})  # looked over
assert not mod.rescan({**row, "scan": {**row["scan"], "date": "1993-05-04"}})  # prints no unanswered Saturday's solution
assert not mod.rescan({**row, "scan": {**row["scan"], "puzzles": []}})  # no title
assert not mod.rescan({**row, "edition": "GaleFT1993UKEnglish/1993-05-03"})
print("ok")
