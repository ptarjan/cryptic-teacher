#!/usr/bin/env python3
# Do fix rereads and never-read reads share unit slots by measured writes per unit-hour (edition_queue.fix_quota),
# and do Times fix rereads stay out of the non-Times cap's "Times work due"?
#
#     python3 tests/test_class_share.py
import os
import sys
import tempfile
from pathlib import Path

os.environ.update(CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 192.0.2.180 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import edition_queue as eq

fails = []


def check(name, got, want):
    if got != want:
        fails.append(f"{name}: got {got!r}, want {want!r}")


fix_reason = eq.FIRST_FIXES[0]
fix = {"kind": "read", "paper": "gale", "reason": fix_reason, "rank": 2}
new = {"kind": "read", "paper": "galetelegraph", "reason": "", "rank": 1}
scan = {"kind": "scan", "paper": "gale", "reason": fix_reason, "rank": 2}
check("fix class", eq.reads_class(fix), "fix")
check("new class", eq.reads_class(new), "new")
check("scan no class", eq.reads_class(scan), None)
check("a reread annotation asked for is a fix reread", eq.reads_class({**new, "reason": "annotation asked"}), "fix")

# Current yields: fix ~0 writes in 30 unit-hours, never-read ~4 writes per unit-hour: fix keeps its 1-slot floor.
now = 1_000_000.0
rows = [[now - 3600, "fix", fix_reason, 0, 2100.0]] * 50 + [[now - 1800, "new", "", 2, 1800.0]] * 40
fr, nr = eq.class_rate(rows, "fix", now), eq.class_rate(rows, "new", now)
check("fix rate low", fr < 0.1, True)
check("new rate high", nr > 1.5, True)
check("quota floor at 9 slots", eq.fix_quota(fr, nr, 9), 1)
# Equal yields share evenly; a fix paying far better gets all but one slot; each class keeps one.
check("equal split", eq.fix_quota(2.0, 2.0, 8), 4)
check("never-read pays better: fix keeps one slot", eq.fix_quota(4.8, 12.3, 14), 1)
check("fix rich", eq.fix_quota(50.0, 1.0, 9), 8)
check("zero rates", eq.fix_quota(0.0, 0.0, 9), 4)
check("one slot", eq.fix_quota(0.0, 5.0, 1), 1)
# No data in the window: the prior gives an even split.
check("prior even", eq.fix_quota(eq.class_rate([], "fix", now), eq.class_rate([], "new", now), 10), 5)
# Old rows fall out of the window.
old = [[now - 40 * 3600, "new", "", 100, 3600.0]]
check("window", eq.class_rate(old, "new", now), eq.CLASS_PRIOR_RATE)

# fix_capped: only fix rereads, only while never-read reads wait, at quota, past the first reads.
check("capped", eq.fix_capped(fix, 1, 1, True, True), True)
check("under quota", eq.fix_capped(fix, 0, 1, True, True), False)
check("nothing waits", eq.fix_capped(fix, 5, 1, False, True), False)
check("first reads free", eq.fix_capped(fix, 5, 1, True, False), False)
check("first reads share one slot", eq.fix_capped(fix, 5, 1, True, False, 1), True)
check("new never capped", eq.fix_capped(new, 5, 1, True, True), False)

# ClassYield persists and counts first reads per reason.
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "c.json"
    cy = eq.ClassYield(path=lambda: path, clock=lambda: now)
    for _ in range(eq.FIRST_READS - 1):
        cy.note(fix, 0, 2000.0)
    check("first reads pending", cy.first_reads_done(fix), False)
    cy.note(fix, 1, 2000.0)
    cy.note(new, 3, 600.0)
    check("first reads done", cy.first_reads_done(fix), True)
    check("other reason pending", cy.first_reads_done(dict(fix, reason="other")), False)
    cy2 = eq.ClassYield(path=lambda: path, clock=lambda: now)
    f2, n2 = cy2.rates()
    # With the prior's one unit-hour at CLASS_PRIOR_RATE: fix (1+1)/(1+3*2000/3600) = 0.75,
    # new (1+3)/(1+600/3600) = 24/7.
    check("reloaded", (round(f2, 4), round(n2, 4)), (0.75, round(24 / 7, 4)))
    cy.note(scan, 9, 9.0)
    check("scan not noted", len(cy.rows), eq.FIRST_READS + 1)

# The non-Times cap holds only while Times work is due (times_due now leaves out Times fix rereads).
check("held when due", eq.non_times_held(new, {"times"}, True, 2, 2), True)
check("free when only fix rereads", eq.non_times_held(new, {"times"}, False, 2, 2), False)

# Times work is due only while one of its units could start: not tried or running, its reason under its cap.
check("a Times read can start", eq.times_startable({"k": "asked"}, set(), {"asked": 2}, 3), True)
check("its reason is at its cap", eq.times_startable({"k": "asked"}, set(), {"asked": 3}, 3), False)
check("no reason cap", eq.times_startable({"k": "asked"}, set(), {"asked": 3}, 0), True)
check("already running", eq.times_startable({"k": None}, {"k"}, {}, 3), False)

# A walk that began nothing with slots empty lifts the caps that refused units: the non-Times cap and the
# reason cap first (never-read work), the fix share only if a walk at that level still left the slots empty.
irl = eq.idle_relax_level
check("idle: non-Times cap gives way first", irl(0, 0, 4, {"non-Times cap": 9, "fix share": 3}), 1)
check("idle: still idle with the fix share refusing", irl(1, 0, 4, {"fix share": 3, "memory": 1}), 2)
check("idle: fix share alone has nothing to wait for", irl(0, 0, 1, {"fix share": 3}), 2)
check("idle: a start puts every cap back", irl(2, 1, 1, {"fix share": 3}), 0)
check("idle: full ceiling puts every cap back", irl(1, 0, 0, {"non-Times cap": 3}), 0)
check("idle: memory alone relaxes nothing", irl(0, 0, 2, {"memory": 3}), 0)
check("idle: the slot reserve gives way", irl(0, 0, 2, {"slot reserve": 37448}), 1)
check("idle: reason cap gives way", irl(0, 0, 1, {"reason cap": 3}), 1)
check("idle: level 1 stays while nothing starts", irl(1, 0, 1, {"memory": 3}), 1)

if fails:
    print("\n".join(fails))
    sys.exit(1)
print("ok")
