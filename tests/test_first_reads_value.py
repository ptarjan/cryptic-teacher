#!/usr/bin/env python3
# Are the never-read pages ordered by the new puzzles per job-hour their group's first reads gave (first_reads.value),
# the scans and deferred runs of its pages counted as hours, and a held puzzle no find?
#
#     python3 tests/test_first_reads_value.py
#
# Pure: units are dicts, the tally is a file in a temp dir, the clock is a number.
import json
import os
import tempfile

import _path  # puts tools/ on sys.path
import first_reads as F

F._SHAPES_LOADED.append(True)  # the groups below are named by decade, whatever this machine's shapes file says
F._SHAPES.clear()
fails = []


def check(name, ok, *detail):
    if not ok:
        fails.append(name)
        print("FAIL", name, *detail)


NOW, CODE = 1_000_000.0, "c1"
SUN, TEL = "GaleSundayTimes 1950s", "GaleTelegraph 1950s"


def outcome(g, new, secs, age=60):
    return [NOW - age, g, new, CODE, 1, secs]


def cost(g, secs, age=60):
    return [NOW - age, g, 0, CODE, 1, secs, F.COST]


# 12-15 measure, 11 days of the queue log: Sunday Times 1950s filed on 56% of first reads, Telegraph 1950s on 33%, yet the
# Telegraph's pages hold more puzzles and took less time: 3.4 new puzzles per job-hour against 2.3.
rows = ([outcome(SUN, 1, 600)] * 14 + [outcome(SUN, 0, 600)] * 11            # 14 new in 25 reads of 10 minutes
        + [cost(SUN, 300)] * 12                                              # and 12 scans of 5 minutes
        + [outcome(TEL, 2, 300)] * 8 + [outcome(TEL, 0, 300)] * 17           # 16 new in 25 reads of 5 minutes
        + [cost(TEL, 120)] * 25)                                             # and 25 scans of 2
st = F.standing_counts(rows, NOW)
check("standing_counts keeps filed, outcomes, new puzzles, hours and timed outcomes",
      st[SUN][:3] == [14, 25, 14] and st[TEL][:3] == [8, 25, 16] and abs(st[SUN][3] - (25 * 600 + 12 * 300) / 3600) < 1e-9 and st[SUN][4] == 25
      and abs(st[TEL][3] - (25 * 300 + 25 * 120) / 3600) < 1e-9, st)
check("by share the Sunday Times leads", F.share(st, SUN) > F.share(st, TEL), F.share(st, SUN), F.share(st, TEL))
check("by new puzzles per job-hour the Telegraph leads", F.value(st, TEL) > F.value(st, SUN), F.value(st, TEL), F.value(st, SUN))
check("a cost row is no outcome of a first read", F.valid_counts(rows, NOW, CODE) == {SUN: [14, 25], TEL: [8, 25]}, F.valid_counts(rows, NOW, CODE))

# the order the queue gets: two groups of never-read pages, the Sunday Times' first in the plan
def page(paper, series, i):
    return {"kind": "read", "paper": paper, "rel": f"{series}/{1950 + i // 400}-{1 + i % 12:02d}-{1 + i % 28:02d}_{i}",
            "reason": "never read", "date": f"1950-01-{1 + i % 28:02d}"}


sun = [page("galesundaytimes", "GaleSundayTimes1950UKEnglish", i) for i in range(30)]
tel = [page("telegraph", "GaleTelegraph1950UKEnglish", i) for i in range(30)]
fix = {"kind": "read", "paper": "telegraph", "rel": "GaleTelegraph1951UKEnglish/1951-01-01", "reason": "some fix reread"}
reads = sun + tel
reads.insert(5, fix)
due = {SUN: [14, 25], TEL: [8, 25]}  # nothing due scouts
out, scouts, held = F.arrange(reads, due, order=st)
first = [u for u in out if F.is_first_read(u)]
check("the Telegraph's pages go ahead of the Sunday Times'", [F.group_of(u["rel"]) for u in first[:30]] == [TEL] * 30, [F.group_of(u["rel"]) for u in first[:3]])
check("a fix reread keeps its place", out.index(fix) == reads.index(fix))
check("each is the best of its paper: none is held behind another", held == [], held)
out_share, _, _ = F.arrange(reads, due, order=due)
check("with no hours measured the order is the share's", [F.group_of(u["rel"]) for u in out_share if F.is_first_read(u)][:30] == [SUN] * 30)

# a group with no hours measured stands among the measured ones, not above them
mixed = F.standing_counts([outcome(SUN, 1, 600)] * 5 + [outcome(TEL, 3, 300)] * 5, NOW)
new_g = F.value(mixed, "GaleFT 1960s")
check("an unmeasured group stands between the groups below and above its pooled rate", F.value(mixed, SUN) < new_g < F.value(mixed, TEL),
      F.value(mixed, SUN), new_g, F.value(mixed, TEL))
_lone = F.standing_counts([outcome("a", 3, 60)] + [outcome("b", 1, 600)] * 20, NOW)
check("one read does not rule on a group: a find of 3 in a minute is drawn far down from 180 an hour",
      F.value(_lone, "b") < F.value(_lone, "a") < 3 / (60 / 3600) / 4, F.value(_lone, "a"), F.value(_lone, "b"))
check("a group that took hours and gave nothing is worth less than the unmeasured",
      F.value(F.standing_counts([cost("z", 3600)] + [outcome("b", 1, 600)] * 10, NOW), "z")
      < F.value(F.standing_counts([cost("z", 3600)] + [outcome("b", 1, 600)] * 10, NOW), "never seen"))
check("rows of the old shapes (no time kept) stand as outcomes and add no hours",
      F.standing_counts([[NOW - 60, "g", 1, CODE, 1], [NOW - 60, "g", 0, CODE]], NOW) == {"g": [1, 2, 0, 0.0, 0]})
check("rows older than OK_HOURS count for nothing", F.standing_counts([outcome("g", 1, 600, age=(F.OK_HOURS + 1) * 3600)], NOW) == {})

# the tally file: outcomes carry their seconds and new count, scans and deferred runs are cost rows
_tmp = tempfile.mkdtemp()
_file = os.path.join(_tmp, "first_reads.json")
_clock = [NOW]
_t = F.Tally(path=lambda: _file, clock=lambda: _clock[0])
_read = {"kind": "read", "paper": "telegraph", "rel": "GaleTelegraph1950UKEnglish/1950-01-01", "reason": "never read"}
_scan = {"kind": "scan", "paper": "telegraph", "rel": "GaleTelegraph1950UKEnglish/1950-01-01", "reason": "never scanned"}
_stale = {"kind": "scan", "paper": "telegraph", "rel": "GaleTelegraph1950UKEnglish/1950-01-02", "reason": "scan stale (older code)"}
_fixread = {"kind": "read", "paper": "telegraph", "rel": "GaleTelegraph1950UKEnglish/1950-01-03", "reason": "some fix reread"}
_t.note(_scan, 0, CODE, 80.0)
_t.cost(_read, 200.0, CODE)       # ended deferred: its VLM asks spooled
_t.note(_read, 2, CODE, 310.4)
_t.note(_stale, 0, CODE, 40.0)    # a stale rescan is no cost of a first read
_t.note(_fixread, 1, CODE, 50.0)  # nor is a fix reread an outcome
_t.cost(_fixread, 50.0, CODE)
_t.note({**_read, "paper": "listener"}, 1, CODE, 9.0)
_rows = _t.rows()
check("the tally keeps the scan and the deferred run as cost rows and the read as an outcome",
      [(r[1], r[2], r[5], len(r) > 6 and r[6]) for r in _rows] == [(TEL, 0, 80.0, F.COST), (TEL, 0, 200.0, F.COST), (TEL, 2, 310.4, False)], _rows)
_stand = _t.standing()[TEL]
check("its standing counts the two puzzles over all three runs' hours",
      _stand[:3] == [1, 1, 2] and abs(_stand[3] - (80.0 + 200.0 + 310.4) / 3600) < 1e-9 and _stand[4] == 1, _stand)
check("a cost row is no outcome in counts", _t.counts(CODE) == {TEL: [1, 1]}, _t.counts(CODE))
with open(_file) as _f:
    _on_disk = json.load(_f)
check("the file holds lists the old reader (len 5) and this one both take: outcomes of 6 items", all(len(r) in (6, 7) for r in _on_disk), _on_disk)

# KEEP outcomes per group are kept, with the cost rows since the oldest of them, the rest dropped
for i in range(F.KEEP + 20):
    _clock[0] = NOW + i
    _t.cost(_scan, 10.0, CODE)
    _t.note(_read, 1, CODE, 100.0)
_kept = _t.rows()
check("the oldest outcomes go past KEEP", sum(1 for r in _kept if not F.is_cost(r)) == F.KEEP, sum(1 for r in _kept if not F.is_cost(r)))
check("the cost rows go with them", len(_kept) <= 2 * F.KEEP and F.is_cost(_kept[-2]), len(_kept))

print("first reads value:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
