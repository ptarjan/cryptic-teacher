"""TELE_PRIZE_LINE: a "SOLUTION COMPETITION OF <date>-NO. N" line titles the page N + issues since that Saturday; the reason is registered."""
import datetime
import os
import sys
os.environ.setdefault("HOME", "/tmp")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa


def word(x, y, text):
    return (x, y, x + 100, y + 40, text)


day = datetime.date(1968, 10, 14)
lines = [[word(3634, 4688, "SOLUTION COMPETITION")], [word(3622, 4717, "OF OCT. 5-NO. 13,328")]]
assert fa.tele_prize_line_numbers(lines, day) == {13335}
# glued, the two readers' variants
lines = [[word(3634, 4688, "SOLUTION"), word(3734, 4688, "COMPETITION")], [word(3622, 4717, "OFOCT.5-N0.13,328")]]
assert fa.tele_prize_line_numbers(lines, day) == {13335}
# a date that is not a Saturday before the page, or no date: nothing
assert fa.tele_prize_line_numbers([[word(3634, 4688, "SOLUTION COMPETITION")], [word(3622, 4717, "OF OCT. 6-NO. 13,328")]], day) == set()
assert fa.tele_prize_line_numbers([[word(3634, 4688, "SOLUTION COMPETITION")], [word(3622, 4717, "OF MAR.Z3-NO. 13,161")]], day) == set()
# no competition caption: nothing
assert fa.tele_prize_line_numbers([[word(3634, 4688, "SOLUTION NO. 13,328")], [word(3622, 4717, "OF OCT. 5-NO. 13,328")]], day) == set()
# a January page printing December's Saturday
assert fa.tele_prize_line_numbers([[word(10, 10, "SOLUTION COMPETITION")], [word(10, 40, "OF DEC. 30-NO. 13,400")]],
                                  datetime.date(1968, 1, 8)) == {13407}
# a day of no issue between the Saturday and the page: the count would be too high, so the line stands for nothing
for page, saturday in ((datetime.date(1967, 12, 27), "DEC. 16-NO. 13,079"), (datetime.date(1966, 4, 11), "MAR. 26-NO. 12,543")):
    assert fa.tele_prize_line_numbers([[word(10, 10, "SOLUTION COMPETITION")], [word(10, 40, "OF " + saturday)]], page) == set()
import fix_reasons
reason = fix_reasons.registered()["20261228_2359_tele_prize_line"]
assert not reason.due({"edition": "GaleTimes1971UKEnglish/1971-10-27", "inputs": "x"})
reason = fix_reasons.registered()["20261231_2359_zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz_prize_line_holiday"]
row = {"edition": "GaleTelegraph1967UKEnglish/1967-12-27",
       "scan": {"date": "1967-12-27", "item": "GaleTelegraph1967UKEnglish", "puzzles": [{"number": 13088, "titleReadBy": ["prizeline"]}]}}
assert reason.rescan(row)
assert not reason.rescan({**row, "edition": "GaleTelegraph1967UKEnglish/1967-11-27"})
print("ok")
