#!/usr/bin/env python3
"""Every bucket of the coverage ledger has a plan (tools/coverage_plans.py), and /progress/'s piles add up:
the target and what is left out of it are every missing puzzle, per paper and in total.
"""
import re
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import coverage
import coverage_plans as cp
import page_progress as page
import progress as P

assert _path
for bucket in coverage.CAUSES:
    assert cp.plan_key(*bucket) in cp.PLANS, f"{bucket} has no plan"
# A puzzle read and held is not one whose number is wrong.
assert [cp.plan_key("gale", c) for c in ("clue-checks", "read-not-filed", "number-date-mismatch")] == ["clue-checks", "landing", "mismatch"]
assert [cp.plan_key("trove", c) for c in ("no-grid", "clues-dont-parse", "not-read")] == ["reprint", "clue-list", "read"]
# Out of the target: no free copy known. In it: anything with one, however hard to read.
out = {b for b in coverage.CAUSES if cp.outside(*b)}
assert {("none", "no-source"), ("book", "not-lendable"), ("book", "loan-only"), ("book", "no-credentials"),
        ("timesforthetimes", "answers-only")} <= out
assert not {s for s, _ in out} & {"gale", "archive.org", "trove", "discovered"}, out
assert not out & {("andlit", "form"), ("andlit", "ocr-blank"),
                ("book", "not-split"), ("book", "reread-due"), ("timesforthetimes", "no-grid")}
# A measured book is as long as it was measured, whatever a read numbered; an unmeasured one as long as proven.
assert coverage.book_length(240, 300, 215, {292: {}, None: {}}, {214}) == 240
assert coverage.book_length(None, 100, 90, {104: {}, None: {}}, {7}) == 104 and coverage.book_length(None, None, 0, {}, set()) == 0
assert [cp.plan(s, k).owner for s, k in (("listener", "reread"), ("mephisto", "reread"), ("mephisto", "read"))] == [
    cp.SCANS, cp.SITE, cp.SCANS], "a small paper's leftovers are the site room's"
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
got = P.split(row, buckets, 2)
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
assert P.split(row, {}, 2).piles["unsorted"] == 58 and P.split(row, {}).outside == 0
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
assert 'data-pile="times/reread"> \u00b7 last moved 24 Dec<' in told, told  # piles.js writes the live time there
assert told.count("last moved 24 Dec") == 1 and "cryptic-desktop" not in told, told
assert [int(n) for n in re.findall(r"<b>(\d+)</b>", told)] == sorted(got.piles.values(), reverse=True), told


# A pile keeps the day it last fell.
def night(**piles):
    return {"series": {s: {"buckets": [{"source": a, "cause": b, "puzzles": n} for a, b, n in rows]}
                       for s, rows in piles.items()}}


nights = [("2026-12-20", night(times=[("gale", "blank-clues", 9), ("none", "no-source", 5)], azed=[("andlit", "ocr-blank", 4)])),
          ("2026-12-21", night(times=[("gale", "blank-clues", 7), ("none", "no-source", 5)], azed=[("andlit", "ocr-blank", 4)])),
          ("2026-12-22", night(times=[("gale", "blank-clues", 8), ("none", "no-source", 5)], azed=[("andlit", "ocr-blank", 4)]))]
assert coverage.moved(nights) == {("times", "reread"): "2026-12-21", ("azed", "copy"): "2026-12-20"}
# Which pile each missing puzzle of the target is in, a numbered one under its page's date too (tools/pile_track.py).
led = coverage.Ledger("tls", "numbers")
led.exists, led.filed = {1, 2, 3}, {3}
led.claim(1, "gale", "blank-clues")
led.dates = {1: {"1990-01-05"}}
aliases = {}
assert coverage.piles_by_key({"tls": led}, aliases=aliases) == {"tls": {"reread": [1]}}, "counted once"
assert aliases == {"tls": {"reread": ["1990-01-05"]}}, "and found by its date"
# The same walk gives a row a puzzle of the target, with its estimated date.
led.estimate = lambda n: 726473  # 1990-01-06
rows = []
coverage.piles_by_key({"tls": led}, rows)
assert [r for r in rows if r[1] == 1] == [["tls", 1, "reread", "gale/blank-clues", ["1990-01-05"], "1990-01-06"]], rows
# Hints written move their pile even on a day new puzzles refilled it.
site = P.site_piles({"2026-12-20": {"times": [20, 12, 10, 8, 5, None, None, None]},
                     "2026-12-21": {"times": [20, 12, 12, 11, 7, None, None, None]},
                     "2026-12-22": {"times": [20, 14, 12, 11, 7, None, None, None]}})
assert site == {("times", "hints"): (4, "2026-12-21"), ("times", "answers"): (1, "2026-12-21")}, site
# A puzzle filed between the night's row and its ledger is not one with no grid: only a held clue list is.
stale = P.split([100, 60, 40, 35, 30, None, None, None], {"gale/blank-clues": 40})
assert stale.piles == {"hints": 5, "answers": 5, "reread": 40, "unsorted": 20}, stale.piles
with tempfile.TemporaryDirectory() as d:
    held = Path(d)
    (held / "clues_only" / "book").mkdir(parents=True)
    (held / "tools" / "data").mkdir(parents=True)
    for n in (1001, 1002):
        (held / "clues_only" / "book" / f"book-{n}.json").write_text("{}")
    (held / "tools" / "data" / "renamed_ids.json").write_text('{"README": "", "book-1002": "times-12"}')
    assert P.clue_lists(held) == {"book": 1}, "a list renamed to a held puzzle is its copy, not one to place"
print("ok")
