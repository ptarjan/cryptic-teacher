#!/usr/bin/env python3
# Do the rereads of a reason whose reads wrote nothing at all (reason_changes) go behind the rereads that write, in the plan's
# order (edition_queue.demote_bands), every unit kept, a reason that mends (writes updates) or has few reads left where it was,
# and solution reads and first reads untouched?
#
#     python3 tests/test_reason_changes.py
import json
import math
import os
import sys
import tempfile
from pathlib import Path

os.environ.update(CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 192.0.2.180 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import edition_queue as eq
import first_reads
import reason_changes as RC

fails = []


def check(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


NOW = 1_000_000.0
improbable = lambda mu: eq.poisson_cdf(0, mu) < eq.SETTLE_P


def reads(reason, n, wrote, age=3600.0):
    return [[NOW - age - i, reason, 1 if i < wrote else 0] for i in range(n)]


# 12-15 shapes: one reason 40 reads that wrote nothing, one that mends (1 of 20), one that writes (5 of 10), one with 3 reads.
rows = reads("idle", 40, 0) + reads("mends", 20, 1) + reads("writes", 10, 5) + reads("few", 3, 0)
check("only the reason with many reads and no write is idle", RC.idle_reasons(rows, NOW, improbable), {"idle"})
check("a reason with a few reads is not proven idle", "few" in RC.idle_reasons(rows, NOW, improbable), False)
check("a reason that mends is not idle", "mends" in RC.idle_reasons(rows, NOW, improbable), False)
check("nothing wrote anywhere: nothing is judged", RC.idle_reasons(reads("a", 100, 0) + reads("b", 100, 0), NOW, improbable), set())
check("no rows", RC.idle_reasons([], NOW, improbable), set())
# the bound is the queue's own: no write is improbable where 3 were expected
check("3 expected writes is the bound", improbable(3.0) and not improbable(2.9), True)
# a write ages out after OK_HOURS: the reason that wrote once is idle once it has, and a read that wrote long ago is not counted
old = [[NOW - (first_reads.OK_HOURS + 1) * 3600, "idle", 1]]
check("a write past OK_HOURS counts for nothing", RC.idle_reasons(rows + old, NOW, improbable), {"idle"})
# only the newest KEEP reads of a reason count
many = reads("recent", first_reads.KEEP, 0, age=60.0) + [[NOW - 7200.0 - i, "recent", 1] for i in range(5)]
check("the newest KEEP reads count", "recent" in RC.idle_reasons(many + reads("writes", 40, 20), NOW, improbable), True)

# The tally: a file, a clock, rows [when, reason, wrote]; first reads, solution-free rereads only
tmp = tempfile.mkdtemp()
clock = [NOW]
t = RC.Tally(path=lambda: os.path.join(tmp, "reason_changes.json"), clock=lambda: clock[0])
read = {"kind": "read", "paper": "gale", "rel": "GaleTimes1935UKEnglish/1935-02-14", "reason": "idle", "rank": 2}
for i in range(40):
    clock[0] = NOW + i
    t.note(read, 0)
for i in range(10):
    clock[0] = NOW + 100 + i
    t.note({**read, "reason": "writes"}, 1 if i % 2 else 0)
t.note({**read, "reason": first_reads.REASON}, 1)
t.note({**read, "kind": "scan"}, 1)
t.note({**read, "paper": "listener"}, 1)
t.note({**read, "reason": ""}, 1)
clock[0] = NOW + 200
check("rows kept for rereads only", sorted({r[1] for r in t.rows()}), ["idle", "writes"])
check("one row a read", len(t.rows()), 50)
check("the tally's idle set", t.idle(improbable), {"idle"})
with open(os.path.join(tmp, "reason_changes.json")) as f:
    check("rows are 3-item lists", all(len(r) == 3 for r in json.load(f)), True)
check("a missing file is no rows", RC.Tally(path=lambda: os.path.join(tmp, "none.json")).idle(improbable), set())

# The plan's order: within a rank, the idle reason's rereads go behind the others' (order kept), a higher rank stays behind a lower
eq.REASON_CHANGES = t
sol = next(r for r in sorted(eq.SOLUTION_REASONS) if eq.solution_reason(r))


def unit(rel, reason, rank=2, **kw):
    return {"kind": "read", "paper": "gale", "rel": rel, "reason": reason, "rank": rank, **kw}


check("note_reread leaves a solution read out",
      (eq.note_reread(unit("GaleTimes1935UKEnglish/1935-02-20", sol), 0), {r[1] for r in t.rows()})[1], {"idle", "writes"})
check("note_reread leaves a page asked for out",
      (eq.note_reread(unit("GaleTimes1935UKEnglish/1935-02-20", eq.gale_jumbo_read.ASKED_REASON), 0), {r[1] for r in t.rows()})[1],
      {"idle", "writes"})


def rel(k):
    return f"GaleTimes1935UKEnglish/1935-02-{k:02d}"


plan = [unit(rel(1), "idle"), unit(rel(2), "writes"), unit(rel(3), "idle"), unit(rel(4), "mends"), unit(rel(5), "idle", rank=1),
        unit(rel(6), eq.NEW_WORK[0], rank=2), unit(rel(7), "writes", rank=3), unit(rel(8), sol)]
tuples = [(u["rank"], 0, n, u) for n, u in enumerate(plan)]
got = [u["rel"] for _, _, _, u in eq.demote_bands(tuples)]
check("idle reasons go behind within their rank, ranks stay in order, first and solution reads stay", got,
      [rel(k) for k in (5, 2, 4, 6, 8, 1, 3, 7)])
check("no unit dropped", sorted(got), sorted(u["rel"] for u in plan))
check("a unit whose reason is not idle keeps the order it had", [x for x in got if x in (rel(2), rel(4), rel(6), rel(8))],
      [rel(k) for k in (2, 4, 6, 8)])

print("reason changes:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
