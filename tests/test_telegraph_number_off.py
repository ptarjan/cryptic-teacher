"""Plain script: filed_number's one Telegraph check (file_archive_org_puzzles.telegraph_number_off) refuses a title
that is a misread of its date's number (18237 on 1984-09-26, the page's 18257) and files one in range.
Run: python tests/test_telegraph_number_off.py"""
import datetime

import _path
import file_archive_org_puzzles as fa

day = datetime.date(1984, 9, 26)
held = {}
for i in range(-30, 31):
    d = day + datetime.timedelta(days=i)
    if d.weekday() != 6 and d != day:
        held[18257 + (fa.issues_between(day, d) if d > day else -fa.issues_between(d, day))] = d
assert 18256 in held and held[18256] == datetime.date(1984, 9, 25), held.get(18256)

why = fa.telegraph_number_off(18237, day, fa.Held(held))
# with neighbours filed on both sides it is out of date order (below 18238 of 09-04) before any count is taken
assert why and "18237" in why and "1984-09-26" in why and "telegraph-18238" in why, why
assert fa.telegraph_number_off(18257, day, fa.Held(held)) is None
# the same stray with its neighbours filed above it only, in date order, is still refused for the count
above = {n: d for n, d in held.items() if d > day}
assert fa.telegraph_number_off(18237, day, fa.Held(above)), "the count refuses it without a neighbour below"
# nothing filed near: only the slack applies, and an in-range number stands
assert fa.telegraph_number_off(18254, day, fa.Held({})) is None
assert fa.telegraph_number_off(18254 + fa.TELEGRAPH.slack + 1, day, fa.Held({}))
print("OK")
