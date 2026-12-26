#!/usr/bin/env python3
"""Every bucket of the coverage ledger has a plan (tools/coverage_plans.py), and /progress/'s piles add up:
the target and what is left out of it are every missing puzzle, per paper and in total.
"""
import re

import _path  # puts tools/ on sys.path
import coverage
import coverage_plans as cp
import page_progress as page
import progress as P

assert _path
for bucket in coverage.CAUSES:
    assert cp.plan_key(*bucket) in cp.PLANS, f"{bucket} has no plan"
# Out of the target: no free copy known. In it: anything with one, however hard to read.
out = {b for b in coverage.CAUSES if cp.outside(*b)}
assert {("none", "no-source"), ("book", "not-lendable"), ("book", "loan-only"), ("book", "no-credentials"),
        ("timesforthetimes", "answers-only")} <= out
assert not {s for s, _ in out} & {"gale", "archive.org", "trove", "discovered"}, out
assert not out & {("guardian", "post-held"), ("andlit", "form"), ("andlit", "ocr-blank"),
                ("book", "not-split"), ("book", "reread-due"), ("timesforthetimes", "no-grid")}
# A measured book is as long as it was measured, whatever a read numbered; an unmeasured one as long as proven.
assert coverage.book_length(240, 300, 215, {292: {}, None: {}}, {214}) == 240
assert coverage.book_length(None, 100, 90, {104: {}, None: {}}, {7}) == 104 and coverage.book_length(None, None, 0, {}, set()) == 0
for plan in (*cp.PLANS.values(), *cp.PAPER.values()):
    assert plan.owner in cp.OWNERS and plan.owner not in plan.text, plan
    assert plan.stage in page.STAGES and plan.state in cp.STATES and plan.text.endswith("."), plan
    # Every pile in the target has a kind to be counted under; only those out of it have none.
    assert plan.kind in cp.KINDS if plan.state != "none" else plan.kind is None, plan
# A kind is dated as one row, so its piles share a stage, a paper's own plan included.
dated_by = {}
for plan in (*cp.PLANS.values(), *cp.PAPER.values()):
    assert dated_by.setdefault(plan.kind, plan.stage) == plan.stage, plan
assert set(cp.KINDS) == set(dated_by) - {None} and len(cp.KINDS) <= 9
for text in [p.text for p in (*cp.PLANS.values(), *cp.PAPER.values())] + [w for k in cp.KINDS.values() for w in k]:
    assert not re.search(r"\.py|\.sh|\bGale\b|OCR|ledger|Paul|desktop|subscri|paid", text), text

# The nightly ledger names a pile with no plan, so the room hears of it.
led = {"at": "x", "series": {"times": {"filed": 1, "buckets": [
    {"source": "newthing", "cause": "odd", "puzzles": 3, "actionable": False, "unknown": False},
    {"source": "none", "cause": "no-source", "puzzles": 5, "actionable": False, "unknown": False},
    {"source": "gale", "cause": "crashed", "puzzles": 2, "actionable": False, "unknown": False}]}}}
assert coverage.unplanned(led) == ["times: 3 puzzles in newthing odd have no plan in tools/coverage_plans.py"]
assert "newthing odd" in coverage.note(led, None)

# known 100, acquired 42, 40 files (2 held as clues only), 35 solved, 30 hinted; 58 missing.
row = [100, 42, 40, 35, 30, None, None, None]
buckets = {"none/no-source": 20, "gale/blank-clues": 25, "gale/downloaded": 10, "timesforthetimes/answers-only": 3}
got = P.split(row, buckets)
assert got.outside == 23 and got.absent == {"no-source": 20, "no-clues": 3} and got.hinted == 30
assert got.piles == {"hints": 5, "answers": 5, "grid": 2, "reread": 25, "read": 10}, got.piles
assert got.target == got.hinted + sum(got.piles.values()) == 77 and got.target + got.outside == 100
missing = sum(n for k, n in got.piles.items() if k not in ("hints", "answers", "grid"))
assert missing + got.outside == 100 - 42
# A source is found: the puzzle crosses into the target, and nothing is lost.
moved = P.split(row, {**buckets, "none/no-source": 19, "discovered/fan-blog": 1})
assert (moved.outside, moved.target, moved.piles["found"]) == (22, 78, 1)
# Files filed since the count come off the piles being worked, never off one with no copy.
later = P.split([100, 42, 52, 35, 30, None, None, None], buckets)
assert later.target == 77 and later.piles["reread"] == 25 and later.outside == 23, later
new = P.split([10, 9, 10, 10, 10, None, None, None], {"times-feed/not-in-feed": 1})
assert new.target == 10 and new.outside == 1 and not new.piles, new   # a new issue the count has not seen
# With no buckets recorded, the unexplained ones stay in the target.
assert P.split(row, {}).piles["unsorted"] == 58 and P.split(row, {}).outside == 0
assert P.split([None, None, 3, 2, 1, None, None, None], {}).target == 3
# The unread pages are dated by their own nightly fall, new downloads taken off.
assert P.read_pace([("2026-12-01", 100), ("2026-12-02", 80), ("2026-12-03", 60), ("2026-12-04", 70)]) == 20
assert P.read_pace([("2026-12-01", 10), ("2026-12-02", 30)]) == 0 == P.read_pace([])
# A paper's bar is its hinted and its kinds of work, and each of its piles is told with its count.
assert sum(page.split_stages(got)) == got.target == got.hinted + sum(page.split_kinds("times", got).values())
# A pile's own sentence shows only where it says more than its kind's.
assert 'class="more"' not in page.pile_line(cp.PLANS["reread"], 3, page.NO_DATE)
assert cp.PLANS["copy"].text in page.pile_line(cp.PLANS["copy"], 3, page.NO_DATE)
assert cp.PAPER[("indysunday", "download")].text != cp.KINDS["download"].text
told = page.pile_list("times", got, [0] + [None] * 5, "2026-12-26", {"reread": "2026-12-24"})
assert told.count("last moved 24 Dec") == 1 and "cryptic-desktop" not in told, told
assert [int(n) for n in re.findall(r"<b>(\d+)</b>", told)] == sorted(got.piles.values(), reverse=True), told


# A pile keeps the day it last fell; one that stands still two days wakes its owner once, with every such
# pile named. A pile outside the target, or finished, never does.
def night(**piles):
    return {"series": {s: {"buckets": [{"source": a, "cause": b, "puzzles": n} for a, b, n in rows]}
                       for s, rows in piles.items()}}


nights = [("2026-12-20", night(times=[("gale", "blank-clues", 9), ("none", "no-source", 5)], azed=[("andlit", "ocr-blank", 4)])),
          ("2026-12-21", night(times=[("gale", "blank-clues", 7), ("none", "no-source", 5)], azed=[("andlit", "ocr-blank", 4)])),
          ("2026-12-22", night(times=[("gale", "blank-clues", 8), ("none", "no-source", 5)], azed=[("andlit", "ocr-blank", 4)]))]
assert coverage.moved(nights) == {("times", "reread"): "2026-12-21", ("azed", "copy"): "2026-12-20"}
assert coverage.stalled(nights) == {cp.SITE: ["- azed copy: 4 puzzles, last fell 2026-12-20"]}
nights.append(("2026-12-23", night(times=[("gale", "blank-clues", 8), ("none", "no-source", 5)], azed=[])))
assert coverage.stalled(nights) == {cp.SCANS: ["- times reread: 8 puzzles, last fell 2026-12-21"]}
assert coverage.stalled(nights, {("book", "grid"): (5, "2026-12-19"), ("times", "hints"): (2, "2026-12-23")}) == {
    cp.SCANS: ["- times reread: 8 puzzles, last fell 2026-12-21"], cp.SITE: ["- book grid: 5 puzzles, last fell 2026-12-19"]}
# Hints written move their pile even on a day new puzzles refilled it; clues with no grid move when one is filed.
site = P.site_piles({"2026-12-20": {"times": [20, 12, 10, 8, 5, None, None, None]},
                     "2026-12-21": {"times": [20, 12, 12, 11, 7, None, None, None]},
                     "2026-12-22": {"times": [20, 14, 12, 11, 7, None, None, None]}})
assert site == {("times", "hints"): (4, "2026-12-21"), ("times", "answers"): (1, "2026-12-21"),
                ("times", "grid"): (2, "2026-12-21")}, site
woken, real = [], coverage.wake_room.wake
coverage.wake_room.wake = lambda text, room: woken.append((room, text)) or 0
try:
    assert coverage.wake_stalled(nights) == 0 and coverage.wake_stalled([]) == 0
finally:
    coverage.wake_room.wake = real
assert [r for r, _ in woken] == [cp.SCANS] and "times reread: 8" in woken[0][1], woken
print("ok")
