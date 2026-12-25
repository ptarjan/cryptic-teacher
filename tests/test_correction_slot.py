#!/usr/bin/env python3
# Do the rereads that only correct puzzles we hold share one slot while work that can add a new puzzle waits?
# 12-16: the CORRECTS_HELD reasons (urgency tier 3) passed the fix share, each with its own reason cap of 1, so 3-4 of 8 slots
# (4.3 of 11.1 slot-hours) ran them for 1 new puzzle while "again" reads wrote 6.5 a slot-hour.
#
#     python3 tests/test_correction_slot.py
import types

import _path  # puts tools/ on sys.path
import edition_queue as Q

fails = []


def check(name, ok, *detail):
    if not ok:
        fails.append(name)
        print("FAIL", name, *detail)


def unit(rel, reason, **more):
    return {"kind": "read", "paper": "telegraph", "rel": rel, "reason": reason, "rank": 2, "needs": [], **more}


def yields(rows):
    """A ClassYield standing on `rows` ([when, class, reason, new puzzles, seconds]) at time 1000."""
    y = Q.ClassYield(clock=lambda: 1000.0)
    y.loaded = True
    y.rows = rows
    return y


CORR, PAYS, DRY = [r for r in sorted(Q.CORRECTS_HELD) if Q.reads_class(unit("a", r)) == "fix"][:3]  # three correcting reasons rereads are "fix" ones of
OTHER = "some other reason"
Q.CLASS_YIELD = yields([])  # nothing measured: "again" reads count as never-read ones (again_pays)

check("correcting_unit: a read of a CORRECTS_HELD reason", Q.correcting_unit(unit("a", CORR)))
check("correcting_unit: not an 'again' read of one (it can save a puzzle), nor a first read of a page whose file is gone",
      not Q.correcting_unit(unit("a", CORR, again="2026-12-01T00:00:00+00:00")) and not Q.correcting_unit(unit("a", CORR, unheld=True)))
check("correcting_unit: not a scan, a never-read read or a reread of another reason",
      not Q.correcting_unit({**unit("a", CORR), "kind": "scan"}) and not Q.correcting_unit(unit("a", "never read"))
      and not Q.correcting_unit(unit("a", OTHER)))

check("corrections_held: the first is not held, one more while puzzle-adding work waits is, whatever number run",
      [Q.corrections_held(n, True) for n in (0, 1, 3)] == [False, True, True])
check("corrections_held: nothing is held while no work that adds a puzzle waits", not Q.corrections_held(1, False) and not Q.corrections_held(5, False))
check("corrections_held: their slots are a count of their own", not Q.corrections_held(1, True, 2) and Q.corrections_held(2, True, 2))

rows = [[900.0, "fix", PAYS, 9, 3600.0], [900.0, "fix", DRY, 0, 3600.0], [900.0, "new", "never read", 3, 3600.0],
        [900.0, "again", DRY, 50, 3600.0]]
check("fill_may_pass_cap: with a class, only its rows count (an 'again' read's writes are no credit to the reason's fix rereads)",
      Q.fill_may_pass_cap(rows, PAYS, 1000, False, "fix") and not Q.fill_may_pass_cap(rows, DRY, 1000, False, "fix")
      and not Q.fill_may_pass_cap(rows, DRY, 1000, False, "new"))
check("fill_may_pass_cap: no class counts every row, as before", Q.fill_may_pass_cap(rows, DRY, 1000, False))
check("ClassYield.passes_cap: takes the class", yields(rows).passes_cap(PAYS, False, "fix") and not yields(rows).passes_cap(DRY, False, "fix"))


def balancer(**more):
    """A stand-in for the queue's slot balancer with its methods from _SlotBalancer."""
    b = types.SimpleNamespace(idle_relax=0, ceiling_left=6, never_live=0, waited_live=0, never_floor=4, never_read_waits=lambda: True,
                              corrections_live=1, corrections_pay={}, corrections_n=0, fix_split=Q.FixSplit(0, {}, {}),
                              fix_yields=lambda v: False, value_held=lambda v: False)
    for name in ("corrections_only", "adds_puzzles_wait", "corrections_capped"):
        setattr(b, name, (lambda n: lambda *a: getattr(Q._SlotBalancer, n)(b, *a))(name))
    for k, v in more.items():
        setattr(b, k, v)
    return b


held = lambda b, u: Q._SlotBalancer.fix_held(b, u)
Q.CLASS_YIELD = yields(rows)
if True:
    b = balancer()
    check("fix_held: a correcting reread waits for the joint slot, whatever its reason", held(b, unit("a", CORR)) and held(b, unit("a", DRY)))
    check("fix_held: the walk counts what the joint slot held", b.corrections_n == 2, b.corrections_n)
    check("fix_held: a reason measured to write what never-read does is no mere correction", not held(b, unit("a", PAYS)))
    check("fix_held: an 'again' read of a correcting reason is never-read work, not held", not held(b, unit("a", CORR, again="2026-12-01T00:00:00+00:00")))
    check("fix_held: the first correcting reread starts (corrections make progress)", not held(balancer(corrections_live=0), unit("a", CORR)))
    check("fix_held: with no work that adds a puzzle waiting, corrections go on past their slot",
          not held(balancer(never_read_waits=lambda: False), unit("a", CORR)))
    check("fix_held: a fix reason still to measure is work that adds puzzles", held(balancer(never_read_waits=lambda: False,
          fix_split=Q.FixSplit(1, {}, {"r": 3})), unit("a", CORR)))
    check("fix_held: so is one the share gives slots", held(balancer(never_read_waits=lambda: False, fix_split=Q.FixSplit(0, {"r": 2}, {})), unit("a", CORR)))
    check("fix_held: slots left empty lift the joint slot as they lift the fix share", not held(balancer(idle_relax=2), unit("a", CORR)))
    check("fix_held: the never-read floor still holds a correcting reread as before",
          held(balancer(ceiling_left=1, never_floor=1, corrections_live=0), unit("a", CORR)))
    sol = next(r for r in Q.fix_reasons.of("solution") if r not in Q.CORRECTS_HELD)
    check("fix_held: a read of a published solution for an unanswered puzzle is none of this", not held(balancer(), unit("a", sol)))

# The Listener pool's own slots: a pool read passes the fix-reason caps while the pool is under LISTENER_BESIDE_TIMES.
pdf = {"kind": "read", "paper": "listener", "rel": "mephisto:a.pdf", "reason": "refused clues-short before its fix"}
own = lambda u, *running: Q._SlotBalancer.pool_slot(types.SimpleNamespace(
    units_running=lambda: [(i, (v, 0)) for i, v in enumerate(running)]), u)
times = {"kind": "read", "paper": "times", "rel": "t", "reason": "never read"}
check("pool_slot: a Listener read has a slot while the pool is under LISTENER_BESIDE_TIMES, whatever else runs",
      own(pdf, *[pdf] * (Q.LISTENER_BESIDE_TIMES - 1), times, times))
check("pool_slot: none once the pool runs LISTENER_BESIDE_TIMES units", not own(pdf, *[pdf] * Q.LISTENER_BESIDE_TIMES))
check("pool_slot: no other paper's read, nor a fetch", not own(times) and not own({**pdf, "kind": "fetch"}))

print("correction slot:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
