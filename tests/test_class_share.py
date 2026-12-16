#!/usr/bin/env python3
# Do fix rereads and never-read reads share unit slots by measured writes per unit-hour (edition_queue.fix_quota, fix_split),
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

# fix_split: a due reason earns slots only while its own rate is at least never-read's, not by the class's pooled rate.
# 12-13: pooled fix 4.66 against never-read 7.91 held the class to one slot while one reason wrote 12.3 an hour.
good, poor, fresh = eq.FIRST_FIXES[:3]
# The rereads a found solution brings are no never-read pages: they do not raise the yardstick (12-16: 7.9 for 4.1).
mix = [[now - 60, "new", "never read", 84, 18.8 * 3600], [now - 60, "new", "inputs changed", 126, 5.5 * 3600]]
check("yardstick: never-read pages alone", round(eq.class_rate(mix, "new", now), 2), round((84 + eq.CLASS_PRIOR_RATE) / 19.8, 2))

rows2 = ([[now - 600, "new", "", 8, 3600.0]] * 10                       # never-read: 8 an hour
         + [[now - 600, "fix", good, 3, 300.0]] * 40                    # good: 120 in 3.3 unit-hours, far over never-read
         + [[now - 600, "fix", poor, 0, 300.0]] * 40)                   # poor: nothing
due2 = {good: 500, poor: 900, fresh: 3000}
sp = eq.fix_split(rows2, due2, 12, 4, now)
check("best reason earns its cap", sp.slots, {good: 4})
# No reads of its own: the hours that would expect 3 writes at never-read's 7.36 an hour (settle_hours: 0.41, not the prior's
# whole unit-hour), at the fix reads' mean 300 s, are 5 reads.
check("a reason with no reads is measured", sp.need, {fresh: 5})
check("three short reads do not measure", eq.measured(eq.FIRST_READS, 0.07), False)
check("a unit-hour of two reads does not", eq.measured(2, 1.5), False)
check("three reads over the unit-hour do", eq.measured(eq.FIRST_READS, 1.0), True)
# A reason with no write in hours that would expect 3 at never-read's rate cannot beat it: measured before the unit-hour.
check("settle hours for no write", round(eq.settle_hours(0, 7.5), 3), 0.399)
check("a low rate cannot rule it out", eq.settle_hours(0, 0.5), eq.CLASS_PRIOR_HOURS)
check("writes near never-read's keep the unit-hour", eq.settle_hours(8, 7.5), eq.CLASS_PRIOR_HOURS)
check("no rate to beat: the unit-hour", eq.settle_hours(0, 0.0), eq.CLASS_PRIOR_HOURS)
check("no write in 0.4 unit-hours is measured", eq.measured(eq.FIRST_READS, 0.4, 0, 7.5), True)
check("not before its first reads", eq.measured(eq.FIRST_READS - 1, 0.4, 0, 7.5), False)
check("not in too few hours", eq.measured(eq.FIRST_READS, 0.3, 0, 7.5), False)
check("not with writes", eq.measured(eq.FIRST_READS, 0.4, 6, 7.5), False)
check("one exploring slot for few short reads", sp.explore, 1)
check("class total", eq.fix_total(sp), 5)
# Nothing pays as never-read does: the class keeps one slot, and the best of what is due holds it.
sp = eq.fix_split(rows2, {poor: 900}, 12, 4, now)
check("nothing earns: one slot", (sp.explore, sp.slots, sp.need), (0, {poor: 1}, {}))
check("nothing due: the class floor", eq.fix_total(eq.fix_split(rows2, {}, 12, 4, now)), 1)
# Many new reasons with long reads: exploring slots grow to read them in about an hour, at most the reason cap.
many = {f"new{i}": 100 for i in range(30)}
long_rows = rows2 + [[now - 600, "fix", "long", 0, 1800.0]] * 5
check("explore capped at a third of the ceiling", eq.fix_split(long_rows, many, 12, 4, now).explore, 4)
check("explore not above the reasons to measure", eq.fix_split(long_rows, {"a": 9}, 12, 4, now).explore, 1)
# A reason's reads still to run: its first reads past the need wait, and the exploring slots are shared.
two = eq.FixSplit(2, {}, {fresh: 2})
fresh_u = dict(fix, reason=fresh)
check("first read starts", eq.fix_capped(fresh_u, two, 0, 0, True), False)
check("its reads all running", eq.fix_capped(fresh_u, two, 2, 0, True), True)
check("exploring slots all held", eq.fix_capped(fresh_u, two, 0, 2, True), True)
# A measured reason waits for its own slots; none earned, none to start.
sp4 = eq.FixSplit(1, {good: 4}, {})
check("under its slots", eq.fix_capped(dict(fix, reason=good), sp4, 3, 1, True), False)
check("at its slots", eq.fix_capped(dict(fix, reason=good), sp4, 4, 1, True), True)
check("no slot earned", eq.fix_capped(dict(fix, reason=poor), sp4, 0, 1, True), True)
check("nothing waits", eq.fix_capped(dict(fix, reason=poor), sp4, 5, 1, False), False)
check("new never capped", eq.fix_capped(new, sp4, 5, 1, True), False)

# ClassYield persists and counts first reads per reason.
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "c.json"
    cy = eq.ClassYield(path=lambda: path, clock=lambda: now)
    for _ in range(eq.FIRST_READS - 1):
        cy.note(fix, 0, 2000.0)
    check("first reads pending", cy.first_reads_done(fix), False)
    cy.note(fix, 1, 2000.0)
    cy.note(new, 3, 600.0)
    check("first reads done", cy.first_reads_done(fix), True)  # 3 reads of 2000 s: over the unit-hour
    check("other reason pending", cy.first_reads_done(dict(fix, reason="other")), False)
    cy2 = eq.ClassYield(path=lambda: path, clock=lambda: now)
    f2, n2 = cy2.rates()
    # With the prior's one unit-hour at CLASS_PRIOR_RATE: fix (1+1)/(1+3*2000/3600) = 0.75,
    # new (1+3)/(1+600/3600) = 24/7.
    check("reloaded", (round(f2, 4), round(n2, 4)), (0.75, round(24 / 7, 4)))
    cy.note(dict(fix, reason=eq.FIRST_FIXES[1]), 0, 20.0)
    cy.note(dict(fix, reason=eq.FIRST_FIXES[1]), 0, 20.0)
    cy.note(dict(fix, reason=eq.FIRST_FIXES[1]), 0, 20.0)
    check("three quick reads are not a measure", cy.first_reads_done(dict(fix, reason=eq.FIRST_FIXES[1])), False)
    cy.note(scan, 9, 9.0)
    check("scan not noted", len(cy.rows), eq.FIRST_READS + 4)

# A reason measured once stays measured when its rows leave the window: ClassYield keeps their sums (past), in a file of its own.
with tempfile.TemporaryDirectory() as d:
    path, past_path = Path(d) / "c.json", Path(d) / "p.json"
    clock = [now]
    cy = eq.ClassYield(path=lambda: path, clock=lambda: clock[0], past_path=lambda: past_path)
    cy.note(new, 8, 1200.0)  # never-read: 9 / (1 + 1/3) = 6.75 an hour with the prior
    for _ in range(eq.FIRST_READS):
        cy.note(fix, 0, 600.0)  # half a unit-hour with no write: settle_hours is 0.44
    check("measured in the window", cy.first_reads_done(fix), True)
    clock[0] = now + eq.CLASS_HOURS * 3600 + 60
    cy.note(new, 8, 1200.0)
    check("the aged rows leave", [r[1] for r in cy.rows], ["new"])
    check("their sums are kept", {r: [v[0], v[1], round(v[2], 6)] for r, v in cy.past.items()}, {fix_reason: [eq.FIRST_READS, 0, 0.5]})
    check("still measured", cy.first_reads_done(fix), True)
    sp = cy.split({fix_reason: 50}, 12, 4)
    check("so not explored again", (sp.explore, sp.need), (0, {}))
    cy2 = eq.ClassYield(path=lambda: path, clock=lambda: clock[0], past_path=lambda: past_path)
    check("a restart keeps them", cy2.first_reads_done(fix), True)
    check("another reason is not", cy2.first_reads_done(dict(fix, reason="other")), False)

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
