#!/usr/bin/env python3
# Does /progress/ count each phase right? The backfill must date each puzzle's
# phases where tools/progress.py says, the build must replace today's file
# phases with its own index while carrying the ledger's counts forward, the
# paces must divide by days and not by points, and the page must draw every
# chart with today's totals in it. A deploy after tonight's row must show its
# own filed/solved/hinted with the recorded known and queue, and its time.
#
#     python3 tests/test_progress.py
#
# A synthetic history and index, so nothing here reads the corpus or writes to
# the tree.
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
TMPDIR = tempfile.mkdtemp()
atexit.register(shutil.rmtree, TMPDIR, ignore_errors=True)
import subprocess
import _path  # puts tools/ on sys.path
os.environ["TMP"] = TMPDIR

import os
from datetime import date
from pathlib import Path
import progress as P
import progress_record as R
import build_seo_pages as B

rows = [("times-1", "times", "2026-10-01", "2026-10-01", True),
        ("times-2", "times", "2026-10-01", "2026-10-03", True),
        ("times-3", "times", "2026-10-02", None, False),
        ("azed-9", "azed", "2026-10-03", "2026-10-03", True)]
ledgers = {"2026-10-03": {"series": {"times": {"exist": 10, "filed": 3}}}}
days = R.backfill_days(rows, {"times-2": "2026-10-04"}, ledgers, "2026-10-04")
assert list(days) == ["2026-10-01", "2026-10-02", "2026-10-03", "2026-10-04"], list(days)
assert days["2026-10-01"] == {"times": [None, None, 2, 1, 1, None, None, None, None, None]}, days["2026-10-01"]
assert days["2026-10-03"] == {"azed": [None, None, 1, 1, 1, None, None, None, None, None],
                              "times": [10, 3, 3, 2, 1, None, None, None, None, None]}, days["2026-10-03"]
# times-2's hints date from its Annotate commit, not its filing.
assert days["2026-10-04"]["times"] == [None, None, 3, 2, 2, None, None, None, None, None], days["2026-10-04"]
# A ledger with buckets gives the series' actionable puzzles; one saved without
# buckets (progress_counts.json) its own `recoverable`; neither, None.
bucketed = {"series": {"times": {"exist": 10, "filed": 3, "buckets": [
    {"puzzles": 4, "actionable": True}, {"puzzles": 2, "actionable": True}, {"puzzles": 9, "actionable": False}]},
    "azed": {"exist": 5, "filed": 1, "recoverable": 7}, "book": {"exist": 5, "filed": 1}}}
assert P.day_row({}, bucketed) == {"times": [10, 3, 0, 0, 0, None, None, 6, None, None], "azed": [5, 1, 0, 0, 0, None, None, 7, None, None],
                                   "book": [5, 1, 0, 0, 0, None, None, None, None, None]}, P.day_row({}, bucketed)

path = Path(os.environ["TMP"]) / "progress.json"
P.save(days, path)
assert P.load(path) == days and len(path.read_text().splitlines()) == len(days) + 2
# A row saved before the queue phases existed stays five long on disk.
assert '"times":[10,3,3,2,1]' in path.read_text(), path.read_text()

# The read queue: downloaded and queued, recorded on two nights.
days["2026-10-05"] = P.day_row({"times": [3, 2, 2], "azed": [1, 1, 1]}, None, {"times": [100, 40]})
days["2026-10-07"] = P.day_row({"times": [3, 2, 2], "azed": [1, 1, 1]}, None, {"times": [110, 30]})
assert days["2026-10-07"]["times"] == [None, None, 3, 2, 2, 110, 30, None, None, None]
P.save(days, path)
assert P.load(path) == days

# The queue's backfill: a scan counts from the day it landed, leaves queued
# the day it was first read, and a recorded count is never replaced.
import edition_backlog as E
scans = [("times", 1, "2026-10-02", "2026-10-03"), ("times", 1, "2026-10-03", None),
         ("canberra", 0.5, "2026-10-03", None), ("canberra", 0.5, "2026-10-03", None)]
hist = E.history(scans, ["2026-10-01", "2026-10-02", "2026-10-03", "2026-10-05"])
assert hist["2026-10-01"] == {} and hist["2026-10-02"] == {"times": [1, 1]}, hist
assert hist["2026-10-03"] == {"times": [2, 1], "canberra": [1, 1]}, hist
q = {d: {s: list(c) for s, c in r.items()} for d, r in days.items()}
q["2026-10-04"]["times"][5:7] = [0, 0]   # a bogus zero is replaced
q["2026-10-04"]["times"][7] = 9           # and the recoverable beside it is kept
hist["2026-10-04"] = hist["2026-10-03"]
assert R.fill_queue(q, hist) == ["2026-10-02", "2026-10-03", "2026-10-04"]
assert q["2026-10-04"]["times"][5:8] == [2, 1, 9] and "canberra" not in q["2026-10-04"], q["2026-10-04"]
assert q["2026-10-03"]["times"] == [10, 3, 3, 2, 1, 2, 1, None, None, None] \
    and q["2026-10-03"]["canberra"] == [None, None, 0, 0, 0, 1, 1, None, None, None], q
assert q["2026-10-05"]["times"][5:7] == [100, 40], "a recorded night is kept"
assert "canberra" not in q["2026-10-05"], "a counted night's missing series stays missing"
assert all(a >= b for r in q.values() for c in r.values() for a, b in zip(P.nested(c)[:5], P.nested(c)[1:5]))

# One puzzle a series and print date, however many copies are on disk: the
# Gale Times and archive.org's NewsUK Times hold the same 1970-1999 dates, and
# FT items hold a date twice under two issue numbers. A date is read once any
# copy is; an undated dir counts on its own.
assert E.edition_day("1989-10-10_30968") == "1989-10-10" and E.edition_day("1970-04-07") == "1970-04-07"
assert E.edition_day("19891010") == "19891010" and E.edition_day("2001-01-019") == "2001-01-019"
eds = [("times", "1975-03-01", True), ("times", "1975-03-01", False),     # Gale read, NewsUK not
       ("times", "1975-03-02", False), ("times", "1975-03-02", False),    # neither read
       ("times", "1975-03-03", False),
       ("ftcryptic", "1989-10-10_30968", False), ("ftcryptic", "1989-10-10_30969", True),
       ("ftcryptic", "1989-10-11_30970", False)]
assert E.by_day(eds) == {"times": [3, 2], "ftcryptic": [2, 1]}, E.by_day(eds)
# Read and not filed: a date some copy of which was read, with no puzzle filed
# for it (none of these dates is filed), so To fetch never counts it.
_corpus = E.archive_coverage.corpus
E.archive_coverage.corpus = lambda series: ({"1989-10-10": 1} if series == "ftcryptic" else {}, {})
assert E.read_not_filed(eds) == {"times": 1}, E.read_not_filed(eds)
E.archive_coverage.corpus = _corpus

# A Trove row is a Canberra puzzle when it is filed or held back as itself:
# not a Times reprint (refused, renamed, or numbered by
# canberra_london_numbers), not a copy of another number's clues, and not a
# clean write whose file is gone (folded into the Times). On 2026-10-15 760
# rows held an id and the page said 760 downloaded; 664 were Canberra's.
held, renamed, london = {"canberra-1"}, {"canberra-3"}, {"a7"}
rows = [{"article": "a1", "id": "canberra-1"},                       # filed
        {"article": "a2", "id": "canberra-2", "pending": "clues unread"},  # held back
        {"article": "a3", "id": "canberra-3", "wrote": True},        # renamed to the Times
        {"article": "a4", "id": "canberra-4", "refusedWrite": "refusing to write canberra-4: REPRINT reprints times-1: ..."},
        {"article": "a5", "id": "canberra-5", "refusedWrite": "requested canberra-5 but the page served the clues of canberra-9 (30 of 30 clues are the same)"},
        {"article": "a6", "id": "canberra-6", "wrote": True},        # folded: file gone
        {"article": "a7", "id": "canberra-7", "pending": "x"},       # a London reprint
        {"article": "a8", "id": "canberra-8", "refusedWrite": "refusing to write canberra-8: 9-across holds a clue number"},
        {"article": "a9"}]                                           # no puzzle
got = [E.trove_puzzle(r, held, renamed, london) for r in rows]
assert got == [True, True, False, False, False, False, False, True, False], got

# Listener pages count once per puzzle number read (606 pages were 552
# numbers on 2026-10-15); an unread page or an unmatched one counts alone.
import json, tempfile
from pathlib import Path
import gale_listener as GL
with tempfile.TemporaryDirectory() as t:
    inbox, store = Path(t, "in"), Path(t, "store")
    inbox.mkdir(), store.mkdir()
    for n in "abcdef":
        (inbox / f"{n}.pdf").write_bytes(b"%PDF")
    led = [{"sha": "1", "file": "a.pdf", "number": 36}, {"sha": "2", "file": "b.pdf", "number": 36},
           {"sha": "3", "file": "c.pdf", "number": 15}, {"sha": "4", "file": "d.pdf", "number": None}]
    # A document read under one file name, saved again under another: no unread page, no puzzle of its own.
    (inbox / "GALE_GM2500000001.pdf").write_bytes(b"%PDF")
    (inbox / "GM2500000001.pdf").write_bytes(b"%PDF")
    led.append({"sha": "5", "file": "GALE_GM2500000001.pdf", "number": 7})
    (store / GL.LEDGER).write_text("".join(json.dumps(r) + "\n" for r in led))
    assert E.listener_counts(inbox, store) == [8, 2, 6, 2], E.listener_counts(inbox, store)

live = P.with_today(days, {"times": [5, 4, 3], "azed": [1, 1, 1]}, "2026-10-08")
assert live["2026-10-08"] == {"azed": [None, None, 1, 1, 1, None, None, None, None, None],
                              "times": [10, 3, 5, 4, 3, 110, 30, None, None, None]}, live["2026-10-08"]
assert P.totals(live["2026-10-08"]) == [10, 3, 6, 5, 4, 110, 30, None, None, None]
# The recoverable count carries forward like the queue: from the newest earlier
# night that has it, and a day's own is kept.
fixed = {"2026-10-05": {"times": [10, 3, 3, 2, 2, 100, 40, 12]}, "2026-10-06": {"times": [10, 3, 3, 2, 2, 100, 40, None]}}
assert P.with_today(fixed, {"times": [4, 3, 2]}, "2026-10-07")["2026-10-07"]["times"] == [10, 3, 4, 3, 2, 100, 40, 12, None, None]
assert P.with_today({**fixed, "2026-10-07": {"times": [None, None, 0, 0, 0, None, None, 5]}},
                    {"times": [4, 3, 2]}, "2026-10-07")["2026-10-07"]["times"] == [10, 3, 4, 3, 2, 100, 40, 5, None, None]
# Filling it from saved ledgers: only the days that have a known and no count.
fd = {"2026-10-05": {"times": [10, 3, 3, 2, 2, 100, 40, None], "azed": [None, None, 1, 1, 1, None, None, None]},
      "2026-10-06": {"times": [10, 3, 3, 2, 2, 100, 40, 99, None, None]}, "2026-10-07": {"times": [10, 3, 3, 2, 2, None, None, None, None, None]}}
assert R.fill_recoverable(fd, {"2026-10-05": bucketed, "2026-10-06": bucketed}) == ["2026-10-05"]
assert fd["2026-10-05"]["times"][7] == 6 and fd["2026-10-05"]["azed"][7] is None
assert fd["2026-10-06"]["times"][7] == 99 and fd["2026-10-07"]["times"][7] is None
pts = P.series_of(live, P.HINTED)
assert P.daily(pts)[-1] == ("2026-10-08", 1), P.daily(pts)
# Three puzzles hinted in the seven days since 10-01 (times-2, azed-9, the
# live one): a mean over days, not over the five points.
assert abs(P.rate(pts, 7) - 3 / 7) < 1e-9, P.rate(pts, 7)
assert P.rate(P.series_of(live, P.KNOWN), 7) == 0

# Every stage nests in the one above, per series and in total: downloaded is
# filed plus the unread, capped at known-but-unfiled; hinted needs solved.
assert P.file_counts([("a", True, True), ("a", False, True), ("a", True, False)]) == {"a": [3, 2, 1]}
cases = [[100, 90, 40, 30, 20, 500, 400],   # unread capped at known - filed = 60
         [100, 90, 40, 30, 20, 50, 10],
         [None, None, 76, 76, 76, None, None],   # no ledger: known follows downloaded
         [10, 10, 12, 12, 12, 3, 3],            # more filed than known
         [50, 5, 30, 40, 45, None, None]]       # stale solved/hinted above filed
for c in cases:
    n = P.nested(c)
    assert all(a >= b for a, b in zip(n[:5], n[1:5])) and n[0] >= n[5] >= n[1], (c, n)
assert P.nested(cases[0]) == [100, 100, 40, 30, 20, 100] and P.nested(cases[1]) == [100, 50, 40, 30, 20, 50]
assert P.nested(cases[2]) == [76, 76, 76, 76, 76, 76]
tot = P.nested_totals(dict(enumerate(cases)))
assert all(a >= b for a, b in zip(tot[:5], tot[1:5])) and tot[0] >= tot[5] >= tot[1], tot
assert tot == [sum(P.nested(c)[i] for c in cases) for i in range(6)]
# The recoverable puzzles that are not unread scans sit between downloaded and
# known (the page's "Found, to retry"): the queue is taken off them, the rest
# is capped at what is known and not yet downloaded, and it is never negative
# or there for a series the ledger does not count. A row saved before the
# field existed (seven long) reads as having none.
assert P.nested([100, 90, 40, 30, 20, 50, 10, 25]) == [100, 50, 40, 30, 20, 65]
assert P.nested([100, 90, 40, 30, 20, 50, 10, 500]) == [100, 50, 40, 30, 20, 100], "capped at known"
assert P.nested([100, 90, 40, 30, 20, 50, 10, 4]) == [100, 50, 40, 30, 20, 50], "fewer than queued: none to retry"
assert P.nested([None, None, 40, 30, 20, 50, 10, 25]) == [50, 50, 40, 30, 20, 50], "no ledger: no retry"
assert P.nested([100, 90, 40, 30, 20, 50, 10]) == [100, 50, 40, 30, 20, 50]
nest_tot = P.nested_totals({"a": [100, 90, 40, 30, 20, 50, 10, 25], "b": [10, 10, 12, 12, 12, 3, 3, 9]})
assert nest_tot == [112, 62, 52, 42, 32, 77], nest_tot   # b: more filed than known, so nothing to retry
stages = B.at_stages(nest_tot)
assert stages == [32, 10, 10, 10, 15, 35] and sum(stages) == nest_tot[0] and min(stages) >= 0, stages

assert [B.done_by(w, "2026-12-08") for w in (None, 0, .2, 5, 120)] == \
    ["no date yet", "done", "9 Dec", "13 Dec", "Apr 2027"]

assert B.STAGES[-2:] == ("reread", "known")
assert B.DATED == ("solved", "filed", "queued") and not hasattr(B, "UNDATED_STAGES")
assert B.UNDATED == "undated"   # the listing year of an undated puzzle, a different thing


import re

import coverage_plans


def left_rows(page):
    """(kind, name, puzzles, done by) of each row of What's left, and the total it gives."""
    rows = re.findall(r'<tr><td class="kind"><span class="key-dot ph-([a-z]+)"></span>([^<]+)</td>'
                      r'<td class="n">([\d,]+)</td><td class="what">[^<]+(?:<span class="trend">.*?</span></span>)?</td><td class="by">([^<]+)</td>', page)
    total = re.search(r'<tr class="total"><td class="kind">Total left</td><td class="n">([\d,]+)</td>', page)
    return [(k, l, int(n.replace(",", "")), d) for k, l, n, d in rows], int(total.group(1).replace(",", ""))


# What's left: the most first, no empty row, a date only where the kind's stage has a pace, and the sum.
kinds = dict.fromkeys(coverage_plans.KINDS, 0)
kinds.update(hints=3, answers=9, badread=20, new=1)
got, total = left_rows(B.left_table(kinds, [0, 1, 2, 3, None, 0], "2026-12-08"))
assert got == [("badread", "Read badly", 20, B.NO_DATE), ("answers", "Answers to find", 9, "10 Dec"),
               ("hints", "Hints to write", 3, "9 Dec"), ("new", "Newly counted", 1, "done")], got
assert total == 33

P.HISTORY = path

idx = {"puzzles": [{"series": "times", "hasSolutions": True, "annotated": True}] * 4
                  + [{"series": "times", "hasSolutions": False, "annotated": False}]}
def ided(idx):
    """Index rows as the build has them: an id, a number and a date each."""
    idx["puzzles"] = [{**p, "id": f"{p['series']}-{i}", "number": i, "date": "2026-10-01"}
                      for i, p in enumerate(idx["puzzles"])]
    return idx
ided(idx)
html = B.progress_page(idx, today=date(2026, 10, 8), counts={})
import re
import page_progress
main = html.split("<main", 1)[1].split("</main>")[0]
assert main.count("<svg") == 1 and "<polyline" in main, main[:2000]
# What's left adds up to the number left, and with the hinted to the target.
splits = {s: P.split(c, {}) for s, c in
          P.with_today(P.load(path), P.index_counts(idx["puzzles"]), "2026-10-08")["2026-10-08"].items()}
want = [sum(col) for col in zip(*map(page_progress.split_stages, splits.values()))]
rows, total = left_rows(main)
assert total == sum(n for _, _, n, _ in rows) == sum(want[1:]) and len(want) == len(B.STAGES) == 6, (rows, want)
assert f"{want[0]:,} of the {sum(want):,} puzzles in our target" in main and f" {total:,} left" in main, main[:600]
assert f"{want[1] + want[2]:,} of the {sum(want[:3]):,} puzzles on the site still need hints" in main, main[:600]
# Dates: a queue that grew has none; Need answers is dated by the answers arriving (10 a day, 30 left).
fall = {f"2026-10-0{i}": {"times": [200, None, 100, 50 + i * 10, 50, 150, 10 + i]} for i in (1, 2)}
# What waits on a fix or a find has no pace, so no date.
assert B.waits(fall, "2026-10-02") == [0, None, 3.0, None, 0, None], B.waits(fall, "2026-10-02")
retry = {f"2026-10-0{i}": {"times": [400, None, 100, 50, 50, 150, 10, 410 - i * 100]} for i in (1, 2)}
assert B.at_stages(P.nested_totals(retry["2026-10-02"])) == [50, 0, 50, 10, 200, 90], \
    B.at_stages(P.nested_totals(retry["2026-10-02"]))
assert B.waits(retry, "2026-10-02")[4:] == [None, None], B.waits(retry, "2026-10-02")
# Outflow, not net: Need answers' count stays level at 50 (new files arrive as answers do),
# yet 30 answers a day empty it in 50/30 days.
inflow = {f"2026-10-0{i}": {"times": [400, None, 100 + i * 30, 50 + i * 30, 50, 150, 10]} for i in (1, 2)}
assert B.waits(inflow, "2026-10-02")[2] == 50 / 30, B.waits(inflow, "2026-10-02")
# Need hints stays level while answers feed it: it is dated by the pace of the hints.
level = {f"2026-10-0{i}": {"times": [200, None, 100, 60 + i * 10, 50 + i * 10, 150, 10]} for i in (1, 2)}
assert B.waits(level, "2026-10-02")[:3] == [0, 1.0, 2.0], B.waits(level, "2026-10-02")
assert "{" not in html.split("<main", 1)[1].split("</main>")[0], "an unfilled placeholder"
# Scans to read has a date only while the last READING_DAYS read some: a week's fall
# followed by days that grew (the reader on other work) is "no date yet", while a
# queue still falling is dated.
def queue_days(sizes):
    return {f"2026-12-0{i + 1}": {"times": [500, None, 100, 100 - n, 50, 300, n]} for i, n in enumerate(sizes)}
stalled = queue_days([80, 70, 60, 50, 55, 60])
assert B.waits(stalled, "2026-12-06")[3] is None, B.waits(stalled, "2026-12-06")
reading = queue_days([80, 70, 60, 50, 40, 30])
assert B.waits(reading, "2026-12-06")[3] == 3.0, B.waits(reading, "2026-12-06")
# A batch of new scans on the last day (downloaded 300 to 340) is not a stopped reader.
batch = queue_days([80, 70, 60, 40, 35, 50])
batch["2026-12-06"]["times"][5] = 340
# Those new scans are real arrivals, counted in full: reads gained 10 a day (the
# median), downloads 40 over 5 days (8 a day), so 50 scans clear in 50 / (10 - 8).
assert B.waits(batch, "2026-12-06")[3] == 25.0, B.waits(batch, "2026-12-06")
# A lumpy week: reads steady at 300 a day, a burst of 700 new scans on the 6th, two
# nights that only repeat the night before (the nightly count did not run: the
# file phases beside it still moved) and a day the reader stood still. The net
# change of the queue has a median of zero (it shrank 600 on the days that
# counted two reads), which would say "no date"; the date is the queue over
# reads less the arrivals' mean.
reads = [0, 300, 300, 900, 900, 1500, 1500, 2100]
grabbed = [3000, 3000, 3000, 3000, 3000, 3700, 3740, 3740]
lumpy = {}
for i, (r, g) in enumerate(zip(reads, grabbed)):
    row = {"times": [10000, None, 100 + (i % 2), 100, 50, g, g - r]}   # filed moves every night
    lumpy[f"2026-12-0{i + 1}"] = row
want = (3740 - 2100) / (300 - (3740 - 3000) / 7)
got = B.waits(lumpy, "2026-12-08")[3]
assert got is not None and abs(got - want) < 0.05 * want, (got, want)
naive = P.steady_rate([(d, c["times"][6]) for d, c in lumpy.items()], 7)
assert naive is not None and naive > -1, naive   # the median net change is no fall at all
# Carried nights are dropped on the columns the pace reads, and on the whole row for the others.
assert list(P.measured(lumpy, (P.DOWNLOADED, P.QUEUED))) == [f"2026-12-0{i}" for i in (1, 2, 4, 6, 7, 8)]
assert list(P.measured(lumpy)) == list(lumpy)
assert list(P.measured({"a": {"x": [1, 2]}, "b": {"x": [1, 2]}, "c": {"x": [1, 2], "y": [None, None]}})) == ["a"]
# One burst day does not date a backlog: 8000 cleared in a day, then nothing, is no pace.
assert P.steady_rate([("2026-12-01", 8000), ("2026-12-02", 2000), ("2026-12-03", 2010), ("2026-12-04", 2020)], 7) == 10
assert P.steady_rate([("2026-12-01", 90), ("2026-12-03", 70), ("2026-12-04", 60)], 7) == -10

# The live overlay (Paul 10-12: "The progress page should update more
# regularly"): a deploy hours after tonight's row was recorded shows its own
# index's filed/solved/hinted, keeps the recorded known and queue, and stays
# nested; the page says the time it was built.
from datetime import datetime
import tempfile
from unittest import mock
import page_progress
import solutions_wanted
night = dict(P.load(path))
night["2026-10-09"] = {"times": [10, 3, 4, 3, 2, 30, 4], "azed": [None, None, 1, 1, 1, None, None]}
P.save(night, path)
idx2 = {"puzzles": [{"series": "times", "hasSolutions": True, "annotated": True}] * 6
                   + [{"series": "times", "hasSolutions": True, "annotated": False}] * 2
                   + [{"series": "times", "hasSolutions": False, "annotated": True}] * 2
                   + [{"series": "azed", "hasSolutions": True, "annotated": True}]}
ided(idx2)
live = P.with_today(P.load(path), P.index_counts(idx2["puzzles"]), "2026-10-09")["2026-10-09"]
assert live == {"times": [10, 3, 10, 8, 6, 30, 4, None, None, None], "azed": [None, None, 1, 1, 1, None, None, None, None, None]}, live
chain = P.nested_totals(live)
assert chain == [11, 11, 11, 9, 7, 11], chain   # times: known 10, downloaded 10 + min(4, 0)
assert all(a >= b for a, b in zip(chain[:5], chain[1:5])) and chain[0] >= chain[5] >= chain[1], chain
html = B.progress_page(idx2, now=datetime(2026, 10, 9, 14, 5), counts={})
want = "As of 14:05 on 9 Oct."
assert want in html, re.search(r"As of[^<]*", html).group(0)
assert P.load(path)["2026-10-09"]["times"][2:5] == [4, 3, 2], "the build never writes the history"
# Number puzzles count as finished, and the page says how many of those shown with answers have no hints.
assert "number puzzle" not in html
idx3 = {"puzzles": [*idx2["puzzles"],
                    {**idx2["puzzles"][0], "id": "times-n", "number": 98, "annotated": False, "numeric": True},
                    {**idx2["puzzles"][0], "id": "times-u", "number": 99, "annotated": False, "numeric": True,
                     "hasSolutions": False}]}
said = B.progress_page(idx3, now=datetime(2026, 10, 9, 14, 5), counts={})
assert "Also counted as finished: 1 number puzzle, shown with answers and no hints." in said, said
# The page draws last night's piles: known 40, 10 filed, 4 pages unread, 16 with a copy that is not
# finished, 10 with no free copy, which are told apart from the target and never dropped.
night["2026-10-09"]["times"] = [30, 3, 4, 3, 2, 30, 4, 20]
P.save(night, path)
tally = {"series": {"times": [40, 10]},
         "piles": {"times": {"gale/downloaded": 4, "gale/blank-clues": 16, "none/no-source": 10}}}
html = B.progress_page(idx2, now=datetime(2026, 10, 9, 14, 5), counts=tally)
assert "Not in our target: no free source found</h2><p><b>10</b> more" in html, html
assert "34 of all 41 puzzles we know of are still missing" in html, html
assert "<b>16</b> Read badly" in html and "finish date" not in html, html
main = html.split("<main", 1)[1].split("</main>")[0]
# times' 30 known + azed's 1: 7 hinted of 31, and the 24 left in four rows. The total of every known puzzle is
# told with the ones outside the target, not in the lead.
assert "7 of the 31 puzzles in our target have full hints: 22.5%. 24 left.</p>" in main, main[:600]
rows, total = left_rows(main)
assert [(k, n) for k, _, n, _ in rows] == [("badread", 16), ("read", 4), ("hints", 2), ("answers", 2)], rows
assert total == 24 and rows[0][3] == B.NO_DATE, rows
assert main.index("<h2>What") < main.index("<h2>By paper") < main.index("<h2>On the site") < main.index("<h2>Not in our")
night["2026-10-09"]["times"] = [10, 3, 4, 3, 2, 30, 4]
P.save(night, path)
# Answers held while their print is looked for are not dated before the release; without the hold, as before.
pace = [0, 1.0, 1.0, None, 0, None]
with tempfile.TemporaryDirectory() as tmp, mock.patch.object(solutions_wanted, "COLD_HOLD", Path(tmp) / "hold.tsv"):
    solutions_wanted.COLD_HOLD.write_text("times-h\t2026-10-20\tsought\nazed-h\t2026-11-20\tsought\n")
    lacking = [{"id": "times-h", "series": "times", "hasSolutions": False},
               {"id": "azed-h", "series": "azed", "hasSolutions": True}]
    holds = page_progress.hold_days(lacking, "2026-10-09", {})
    assert holds == {"times": 11}, holds
    assert page_progress.held_to(pace, holds["times"]) == [0, 11, 11, None, 0, None]
    assert page_progress.held_to(pace, holds.get("azed", 0)) == pace
    assert page_progress.hold_days(lacking, "2026-10-20", {}) == {}, "the hold is over on its release day"

# A page built after London midnight, before the day's count, opens no new day: its live point is the history's
# day, not a calendar date with the one before it missing. A count already made for that date moves it on.
from datetime import timezone
from unittest import mock
from zoneinfo import ZoneInfo
P.save({**night, "2026-10-07": night["2026-10-09"], "2026-10-08": night["2026-10-09"]}, path)
london = ZoneInfo("Europe/London")
early = datetime(2026, 10, 10, 0, 30, tzinfo=london)
counted = {d: {"known": {"times": [40, 10]}, "piles": {}} for d in ("2026-10-07", "2026-10-08")}
assert P.live_day(early, counted) == "2026-10-09", P.live_day(early, counted)
html = B.progress_page(idx2, now=early, counts={}, nights=counted)
assert "As of 00:30 on 10 Oct." in html, re.search(r"As of[^<]*", html).group(0)
assert ">9 Oct</text>" in html and ">10 Oct</text>" not in html, re.findall(r">(\d+ Oct)</text>", html)
assert P.live_day(early, {**counted, "2026-10-10": {}}) == "2026-10-10"
assert P.live_day(datetime(2026, 10, 10, 14, 0, tzinfo=timezone.utc), counted) == "2026-10-10"
# The count's run is told the day the queue started it, which it records however late its tree was ready.
with mock.patch.dict(os.environ, {"UNIT_DAY": "2026-10-01"}), mock.patch.object(R, "write_counts", lambda d: d):
    assert R.main(["progress_record.py", "counts"]) == "2026-10-01"
P.save(night, path)
# The piles night by night (page_trends): what a change means is told only where the paper's own sums prove it.
import page_trends as T


def night_of(hinted, outside=0, **piles):
    """One paper's night, its piles named by kind of work."""
    return {"times": P.Split(hinted, piles, {"no-source": outside} if outside else {})}


assert T.sums(night_of(5, 7, read=3, hints=2)) == (17, 7, 5)


def cause(before, after, kind):
    """A kind's change between two nights, and what the page calls it."""
    step = T.tally(after, T.by_kind)[kind] - T.tally(before, T.by_kind)[kind]
    return step, T.why(kind, step, T.changes(before, after, T.by_kind)[kind])


# Pages read became answers to find: neither end is finished work, nor newly found.
a, b = night_of(10, read=50, answers=5), night_of(10, read=20, answers=35)
assert cause(a, b, "read") == (-30, "moved on"), cause(a, b, "read")
assert cause(a, b, "answers") == (30, "moved in"), cause(a, b, "answers")
# Puzzles written up are finished; a pile that grew with the target is newly found; one that left it is not work.
assert cause(night_of(10, hints=9), night_of(19), "hints") == (-9, "finished")
assert cause(night_of(10, read=5), night_of(10, read=45), "read") == (40, "newly found")
assert cause(night_of(10, read=45), night_of(10, 40, read=5), "read") == (-40, "no longer counted")
# Half new and half from another pile: said as either, never as one of them.
assert cause(night_of(0, read=20, hints=20), night_of(0, read=60), "read") == (40, "moved in or newly found")

nights = {"2026-10-01": night_of(10, 40, read=50, answers=5), "2026-10-07": night_of(10, 40, read=50, answers=5),
          "2026-10-08": night_of(12, 10, read=48, answers=35)}
said = T.news(nights)
assert "<b>Since yesterday:</b> 2 finished, 30 newly found. 55 left then, 83 now." in said, said
trend = T.Trends(nights, T.by_kind)
assert trend.said("answers", "answers") == "<b>+30</b> since yesterday, newly found \u00b7 <b>+30</b> in 7 days", \
    trend.said("answers", "answers")
assert "<b>\u22122</b> since yesterday, moved on" in trend.show("read", "read"), trend.show("read", "read")
# Until tonight's count is in, its piles are last night's: no "since yesterday" for them.
assert T.Trends(nights, T.by_kind, "2026-10-07").said("read", "read") == "<b>\u22122</b> in 7 days"
moved = {"2026-10-07": night_of(10, read=50, answers=5), "2026-10-08": night_of(10, read=20, answers=35)}
assert "Moved out of: Waiting to be read 30. Moved into: Answers to find 30." in T.news(moved), T.news(moved)
assert "Waiting to be read" not in T.news(moved, "2026-10-07") and "Answers to find 30" in T.news(moved, "2026-10-07")
# The chart: a column a counted night, the rise numbered and explained, and a summary to read aloud.
chart = T.left_chart(nights)
assert 'aria-label="Puzzles left each day: 55 on 1 Oct, 83 now.' in chart, chart
assert "<li><b>8 Oct</b> 28 more left: a free copy was found of 30 puzzles we had none for.</li>" in chart, chart
assert re.search(r'class="ph-read" d="([^"]+)"', chart).group(1).count("M") == 3, chart
alone = {"2026-10-08": nights["2026-10-08"]}
assert T.left_chart(alone) == T.news(alone) == "", "one night has no change to tell"
# Across a recount no pile's change is told, its line breaks and turns faint, and the chart says why; the site's own
# puzzles were not recounted.
with mock.patch.dict(T.RECOUNTED, {"2026-10-08": "counted a new way."}):
    trend = T.Trends(nights, T.by_kind)
    assert trend.said("read", "read") == "counted a new way on 8 Oct" and trend.show("read", "read").count('<polyline class="old"') == 1
    assert trend.said("answers", "answers") and 'class="old"' not in trend.show("answers", "answers")
    assert "2 finished. The way of counting changed" in T.news(nights) and "newly" not in T.news(nights), T.news(nights)
    assert T.marks(nights) == [("2026-10-08", "counted a new way.")], T.marks(nights)
    # The small line's break is drawn as one: the old line reaches the dashed upright, and the label says why.
    line = T.spark({"2026-10-06": 9, "2026-10-07": 8, "2026-10-08": 3}, "read")
    old, bar = re.search(r'class="old" points="([^"]*)"', line)[1], re.search(r'<line x1="(\d+)"', line)[1]
    assert old.split()[-1].split(",")[0] == bar == re.search(r'<circle cx="(\d+)"', line)[1], line
    assert "counted a new way since 8 Oct" in line, line
    # The old line goes on along the upright to the new count: to the dot alone, or to the new line's start.
    assert old.split()[-1] == ",".join(re.search(r'<circle cx="(\d+)" cy="(\d+)"', line).groups()), line
    line = T.spark({"2026-10-06": 9, "2026-10-07": 8, "2026-10-08": 3, "2026-10-09": 5}, "read")
    old, new = re.findall(r'<polyline[^>]* points="([^"]*)"', line)
    assert old.split()[-1] == new.split()[0], line
    assert "8 Oct" in T.recount_note("2026-10-09") and T.recount_note("2026-10-15") == ""

# A night is kept as the ledger's own buckets, a line a day, and read back as piles only beside its row of the history.
kept = Path(TMPDIR) / "pile_nights.json"
buckets = [{"source": "gale", "cause": "downloaded", "puzzles": 4}, {"source": "none", "cause": "no-source", "puzzles": 0}]
for day in ("2026-10-08", "2026-10-09"):
    R.write_night(day, {"times": {"exist": 10, "filed": 3, "buckets": buckets}}, {"times": 1}, kept)
held = P.load_nights(kept)
assert held["2026-10-09"]["piles"] == {"times": {"gale/downloaded": 4}} and held["2026-10-09"]["clues"] == {"times": 1}, held
lines = kept.read_text(encoding="utf-8").splitlines()
assert len(lines) == 4 and all('"2026-10-0' in line for line in lines[1:3]), lines
shown = P.night_splits({"2026-10-09": {"times": [10, 3, 4, 3, 2, 30, 4, 4]}}, held)
assert list(shown) == ["2026-10-09"] and shown["2026-10-09"]["times"].hinted == 2, shown
assert P.load_nights(Path(TMPDIR) / "none.json") == {}

# One counting path: a night's row and the overlay apply the index's own tests.
import index_build
import puzzle_io


def told(solved, annotated, f):
    """What a night's row and the index's row say of puzzle file `f` where the index's two tests answer `solved` and `annotated`."""
    with mock.patch.multiple(puzzle_io, puzzle_is_solved=lambda p: solved, puzzle_is_annotated=lambda p: annotated), \
         mock.patch.multiple(index_build, puzzle_is_solved=lambda p: solved,
                             shim_path=lambda p: Path(os.environ["TMP"]) / "told.js"):
        night_row, index_row = R.puzzle_row(f), index_build.index_row(f)
    return night_row[3] is not None, night_row[4], index_row["hasSolutions"]

# puzzle_row views only fully annotated files (2026-10-15: viewing all ~55k
# serially under nice ran past 900s), and still counts as the view does: an
# annotation whose tree no longer gives its answer is no hint.
import json
def viewed_row(f):
    p = puzzle_io.read_puzzle_view(f)
    got = p["source"]["acquiredOn"]
    solved = max(got, (p.get("solutions") or {}).get("date") or got) if puzzle_io.puzzle_is_solved(p) else None
    return p["id"], p["series"], got, solved, puzzle_io.puzzle_is_annotated(p), puzzle_io.stuck_unsolved(p)
hinted = Path("tools/fixtures/quiptic-619.json")   # a frozen annotated puzzle: the corpus may hold no unannotated one
for solved in (True, False):
    for annotated in (True, False):
        assert told(solved, annotated, hinted) == (solved, annotated, solved), (solved, annotated, told(solved, annotated, hinted))
work = Path(os.environ["TMP"]) / "puzzles"
work.mkdir()
bare = json.loads(hinted.read_text())
for e in bare["entries"]:
    e.pop("annotation", None)
broken = json.loads(hinted.read_text())
for e in broken["entries"]:
    if "annotation" in e:   # every tree names words the clue no longer has
        e["clue"]["text"] = "Xq zv."   # (not just the first: some trees, e.g. a cryptic definition's, name none)
files = [work / "a.json", work / "b.json", work / "c.json"]
files[0].write_text(hinted.read_text())
files[1].write_text(json.dumps(bare))
files[2].write_text(json.dumps(broken))
assert puzzle_io.puzzle_is_annotated(broken), "raw: every clue still has an annotation"
want = [viewed_row(f) for f in files]
assert [w[4] for w in want] == [True, False, False], want
assert [R.puzzle_row(f) for f in files] == want, ([R.puzzle_row(f) for f in files], want)

# The row cache: a second run reads nothing, a file that moved is read again,
# a gone file is dropped, and a change to the deriving code reads every file.
cache, reads, real = Path(os.environ["TMP"]) / "rows.json", [], R.puzzle_row
R.puzzle_row = lambda f: reads.append(f.name) or real(f)
try:
    assert R.cached_rows(files, cache) == want and len(reads) == 3, reads
    reads.clear()
    assert R.cached_rows(files, cache) == want and reads == [], reads
    files[2].write_text(hinted.read_text())
    assert R.cached_rows(files, cache) == want[:2] + [want[0]] and reads == ["c.json"], reads
    reads.clear()
    files[1].unlink()
    assert R.cached_rows(files, cache) == [want[0], want[0]] and reads == [], reads
    assert len(json.loads(cache.read_text())["rows"]) == 2
    R.code_digest, digest = (lambda: "changed"), R.code_digest
    try:
        assert R.cached_rows(files, cache) == [want[0], want[0]] and len(reads) == 2, reads
    finally:
        R.code_digest = digest
    # Stale rows (older digest, file unmoved) are re-derived annotated first,
    # then oldest first, only while the budget lasts; the rest keep their rows.
    R.code_digest = lambda: "v1"
    try:
        R.cached_rows(files, cache)
        R.code_digest = lambda: "v2"
        ticks = iter(range(0, 1000, 10))
        reads.clear()
        R.cached_rows(files, cache, clock=lambda: next(ticks), budget=15, batch=1)
        # clock reads: start=0, 10 (<15: batch 1), 20 (>=15: stop)
        assert len(reads) == 1, reads
        assert reads == [files[0].name], reads  # the annotated one goes first
        rows = json.loads(cache.read_text())["rows"]
        assert sorted(v[3] for v in rows.values()) == ["v1", "v2"], rows
        reads.clear()
        R.cached_rows(files, cache)  # no budget pressure: converges
        assert len(reads) == 1, reads
        assert {v[3] for v in json.loads(cache.read_text())["rows"].values()} == {"v2"}
    finally:
        R.code_digest = digest
    # A committed file is keyed by repo-relative path and blob id: another
    # checkout (other root, other mtimes) hits the same rows with no reads.
    blob_cache = Path(os.environ["TMP"]) / "blob-rows.json"
    one = [files[0]]
    bl = {"a.json": "b1"}
    R.cached_rows(one, blob_cache, blobs=bl, root=files[0].parent)
    reads.clear()
    os.utime(files[0], (1, 1))
    R.cached_rows(one, blob_cache, blobs=bl, root=files[0].parent)
    assert reads == [], reads
    assert list(json.loads(blob_cache.read_text())["rows"]) == ["a.json"]
    R.cached_rows(one, blob_cache, blobs={"a.json": "b2"}, root=files[0].parent)
    assert reads == ["a.json"], reads
    # New files share the budget: a cold cache stops partway and says so.
    cold, ticks = Path(os.environ["TMP"]) / "cold.json", iter(range(0, 1000, 10))
    reads.clear()
    got = R.cached_rows(files[:1] + files[2:], cold, clock=lambda: next(ticks), budget=15, batch=1)
    assert len(reads) == 1 and len(got) == 1, (reads, got)
    assert R.UNREAD == 1, R.UNREAD
    # ...and a night cut off so records no row (a partial count is a fake drop).
    R.corpus, corpus_was = (lambda: got), R.corpus
    try:
        assert R.record("2099-01-01") is None
        assert R.main(["progress_record.py", "record"]) == R.SKIPPED == 3, "a skipped row exits 3: step not done"
    finally:
        R.corpus = corpus_was
finally:
    R.puzzle_row = real

# A row counted by a run that started past midnight UTC is the day's it was due.
for at, day in (("2026-12-08T01:18", "2026-12-07"), ("2026-12-07T13:40", "2026-12-07"), ("2026-12-08T13:36", "2026-12-07")):
    assert P.due_day(datetime.fromisoformat(at + "+00:00")) == day, at

# By paper links each series to its own page (Paul 10-12: "clicking By series
# should take you to that series"): every one with a page links to
# it, a page the build writes; a series with no page has no link.
papers = html.split("<h2>By paper</h2>", 1)[1].split("</main>")[0]
pages = {"/" + str(p.relative_to(B.ROOT).parent) + "/" for p, _ in B.series_pages(idx2)}
for s in B.listings(idx2):
    assert B.series_path(s) in pages and f'<a href="{B.site_url(B.series_path(s))}">' in papers, (s, papers)
assert "<a " not in B.paper_bars({s: P.split(c, {}) for s, c in live.items()}, [0] * 6, "2026-10-09"), "no page, no link"
assert "Finished:" in papers and papers.index(" left") < papers.index("Finished:"), papers
print("ok")

# edition_backlog counts off the SSD manifests, with nothing on the "media
# disk": the archiveorg-editions and gale-editions rows, the trove-titles rows.
mt = Path(tempfile.mkdtemp())
try:
    (mt / "dl" / ".manifest").mkdir(parents=True)
    (mt / "dl" / "trove").mkdir()
    man = mt / "dl" / ".manifest"
    (man / "archiveorg-editions.jsonl").write_text('{"edition": "GaleTelegraph1975UKEnglish/1975-03-04", "at": 1}\n')
    (man / "gale-editions.jsonl").write_text(
        '{"edition": "GaleTelegraph1975UKEnglish/1975-03-04", "at": 1}\n'
        '{"edition": "GaleTelegraph1975UKEnglish/1975-03-05", "at": 1}\n'
        '{"edition": "GaleTelegraph1929UKEnglish/1929-03-05", "at": 1}\n')   # before cryptics: no scan to read
    (man / "trove-titles.jsonl").write_text(
        '{"article": "1", "title": "x", "at": 1}\n{"article": "2", "title": "y", "at": 1}\n')
    (man / "trove-titles.complete").write_text("{}\n")
    (mt / "dl" / "trove" / "filed.jsonl").write_text('{"article": "1", "inputs": "a"}\n')
    code = ("import downloads, edition_backlog as E\n"
            "print([e[2] for e in E._editions(downloads.ARCHIVE_ORG)], E.trove_counts(downloads.TROVE))")
    got = subprocess.run([sys.executable, "-c", code], cwd=REPO / "tools", stdout=subprocess.PIPE, text=True,
                         env={**os.environ, "CT_DOWNLOADS": str(mt / "dl")}).stdout.strip()
finally:
    shutil.rmtree(mt, ignore_errors=True)
if got != "['1975-03-04', '1975-03-05'] [2, 1, 0, 1]":
    print(f"FAIL edition_backlog off the manifests: {got}")
    sys.exit(1)
print("edition_backlog off the manifests: ok")

# annotate_dates reads a batch's ids from the old subject and the new body.
import progress, progress_record
_repo = tempfile.mkdtemp(dir=TMPDIR)
_g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=_repo, check=True, capture_output=True)
_g("init", "-q")
for _m in ("Annotate solo-1", "Annotate 2 puzzles: old-1 old-2",
           "Annotate 3 puzzles\n\nnew-1 new-2\nnew-3\n\nProvenance: x y z"):
    _g("commit", "-q", "--allow-empty", "-m", _m)
_saved, progress.ROOT = progress.ROOT, _repo
try:
    _first = progress_record.annotate_dates()
finally:
    progress.ROOT = _saved
if sorted(_first) != ["new-1", "new-2", "new-3", "old-1", "old-2", "solo-1"]:
    print(f"FAIL annotate_dates: {sorted(_first)}")
    sys.exit(1)
print("annotate_dates, old and new batch forms: ok")

# A count that names its piles' puzzles loses only those now on the site: new files that were in no pile leave the
# piles alone, where a count without the names takes them off as surplus.
_buckets = {"trove/no-grid": 1, "trove/no-clue-lists": 1}
_waiting = {"canberra": {"trove/no-grid": ["canberra-690116"], "trove/no-clue-lists": ["canberra-690109"]},
            "telegraph": {"gale/not-listed": ["1939-08-25"]}, "mephisto": {"gale/page-held": [992]}}
_new = [{"series": "canberra", "id": f"canberra-{n}", "number": n} for n in range(8)]
_since = P.held_since(_new, _waiting)
assert not any(_since["canberra"].values()), _since
assert sum(P.split([10, 8, 10, 10, 10], _buckets, held=_since["canberra"]).piles.values()) == 2
assert not sum(P.split([10, 8, 10, 10, 10], _buckets).piles.values()), "a count with no names keeps the surplus rule"
_since = P.held_since([{"series": "canberra", "id": "canberra-690116", "number": 690116},
                       {"series": "telegraph", "id": "telegraph-1", "number": 1, "date": "1939-08-25"},
                       {"series": "mephisto", "id": "mephisto-992", "number": 992}], _waiting)
assert _since == {"canberra": {"trove/no-grid": 1, "trove/no-clue-lists": 0},
                  "telegraph": {"gale/not-listed": 1}, "mephisto": {"gale/page-held": 1}}, _since
assert sum(P.split([10, 8, 9, 9, 9], _buckets, held=_since["canberra"]).piles.values()) == 1

_missing = Path(TMPDIR) / "missing.json"
_missing.write_text('{"at":"2026-10-09T05:00:00","items":[["canberra","canberra-690116","reprint","trove/no-grid",[],null]]}')
assert R.waiting_keys("2026-10-09", _missing) == {"canberra": {"trove/no-grid": ["canberra-690116"]}}
assert R.waiting_keys("2026-10-10", _missing) is None, "another day's list is not these piles'"
assert R.waiting_keys("2026-10-09", Path(TMPDIR) / "absent.json") is None
print("piles lose only their own puzzles: ok")

# A row older than its count makes no "unsorted" pile of what the count had filed; a puzzle no bucket and no file
# explains still shows.
assert P.split([100, 90, 70, 70, 70], {"trove/no-grid": 10}).piles.get("unsorted", 0) == 0
assert P.split([100, 90, 70, 70, 70], {"trove/no-grid": 4}).piles["unsorted"] == 6
print("a stale row makes no unsorted pile: ok")
