#!/usr/bin/env python3
# Do the rereads that only correct puzzles we hold share one slot while work that can add a new puzzle waits?
# 12-16: the CORRECTS_HELD reasons (urgency tier 3) passed the fix share, each with its own reason cap of 1, so 3-4 of 8 slots
# (4.3 of 11.1 slot-hours) ran them for 1 new puzzle while "again" reads wrote 6.5 a slot-hour.
#
# Nor did a page whose hints wait on its reread get a slot (12-25, 80 of them): a request's mark gives it one of its own.
#
#     python3 tests/test_correction_slot.py
import json
import os
import tempfile
import types
from pathlib import Path

import _path  # puts tools/ on sys.path
import edition_queue as Q
import hint_slot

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

# Pages a request marks as blocking a puzzle's hints (hint_slot): slots of their own, whatever the plan's order and shares say.
A, B, C, D = (f"GaleTelegraph1953UKEnglish/1953-09-{d}" for d in (21, 22, 23, 24))
requests = Path(tempfile.mkdtemp()) / "requests.jsonl"
check("hint_slot.mark: one mark an edition, none again while it has one",
      (hint_slot.mark([("telegraph-1", A), ("telegraph-2", B), ("telegraph-1", A)], requests), hint_slot.mark([("telegraph-1", A)], requests)) == (2, 0))
with open(requests, "a") as f:
    f.write(json.dumps({"id": "telegraph-3", "filer": "archive", "source": C, "clues": "", "why": ["printedClue"],
                        "requestedAt": "2026-12-25T00:00:00+00:00"}) + "\n")
got = hint_slot.marks([requests, None])
check("hint_slot.marks: the marked editions only, the same dict while the ledger stands",
      sorted(got) == [A, B] and hint_slot.marks([requests, None]) is got, got)
check("hint_slot.slots: one, two from a unit ceiling of 8", (hint_slot.slots(7), hint_slot.slots(8)) == (1, 2))

marked = {rel: "2026-12-25T12:00:00+00:00" for rel in (A, B, D)}  # D: marked, not in the plan
hint_slot.marks = lambda: marked
Q.mem_gate.unit_ceiling = lambda: 12
os.environ.pop("CT_LOCAL_MIRROR", None)
plan = [unit(rel, "annotation asked") for rel in (C, A, B)]
last_read = {A: {"readAt": "2026-12-01T00:00:00+00:00"}, B: {"readAt": "2026-12-26T00:00:00+00:00"}}


def picks(running=(), tried=()):
    b = types.SimpleNamespace(stands={"telegraph": last_read}, queue=plan, first=[], fresh_reads=[], reads=plan, tried=set(tried),
                              hint_memo=(None, None, ()), hint_free=0, cache=None,
                              units_running=lambda: [(i, (u, 0)) for i, u in enumerate(running)])
    return Q._SlotBalancer.hint_picks(b), b.hint_free


got, free = picks()
check("hint_picks: the marked pages not read since their mark, the one the plan lacks too, each read whatever its row says",
      [u["rel"] for u, _, _ in got] == [A, D] and all(u["force"] and slot == "read" for u, _, slot in got) and free == 2, got, free)
check("hint_picks: a running one takes a slot, and two fill them", picks([plan[1]])[1] == 1 and picks([plan[1], unit(D, "x")]) == ([], 0))
check("hint_picks: an unmarked read, or one read since its mark, takes none", picks([plan[0], plan[2]])[1] == 2)
check("hint_picks: a page this run has tried is not picked again", [u["rel"] for u, _, _ in picks(tried=[Q.key_of(plan[1])])[0]] == [D])

print("correction slot:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
