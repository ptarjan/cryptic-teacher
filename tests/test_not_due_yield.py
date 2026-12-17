#!/usr/bin/env python3
# Do fix rereads wait only for the solution reads measured to write at least what they do (edition_queue.solution_outranked), with a
# heading-rescan reason rated with the "inputs changed" rereads it feeds, and is a fix reread whose row shows no fix reason due left
# unstarted and uncounted as ready (fix_reread_gone, _SlotBalancer.read_gone / solutions_ready)?
#
#     python3 tests/test_not_due_yield.py
#
# Pure: rows and unit dicts, a stub for the one ledger-row question, no files, no OCR, no network.
import os
import shutil
import sys
import tempfile
import types

import _path

assert _path.__file__

_home = tempfile.mkdtemp()
os.environ.update(HOME=_home, CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 192.0.2.180 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw",
                  DESKTOP_HOSTS_STATIC="1", CT_AUTO_RELOAD="0", CT_NEWEST_FIRST="gale")
import edition_queue as eq

failed = []


def check(name, got, want):
    if got != want:
        failed.append(name)
        print("FAILED:", name, "got", got, "want", want)


NOW = 1_000_000_000.0
EARLIER = NOW - 3600


def reads(cls, reason, n, wrote, hours):
    """n finished reads of `reason` together writing `wrote` new puzzles in `hours` unit-hours."""
    return [[EARLIER, cls, reason, wrote // n + (1 if i < wrote % n else 0), hours * 3600.0 / n] for i in range(n)]


FIX = "page left blank with only clues the readers printed flawed"
LOW = "short solution grid read again"
HIGH = "solution grid read short of a light"
NEW = "solution heading missed and read"
FEEDER = "Gale FT page printing the solution of an unanswered puzzle"
rows = (reads("fix", FIX, 10, 20, 1.2) + reads("fix", LOW, 10, 2, 1.2) + reads("fix", HIGH, 10, 25, 1.2)
        + reads("fix", NEW, 1, 0, 0.01) + reads("fix", FEEDER, 10, 0, 1.2) + reads("new", "inputs changed", 20, 60, 2.4))
bar = eq.fix_bar(rows, NOW, {}, FIX)
check("a fix reason's bar is its rate with the prior", round(bar, 2), round(21 / 2.2, 2))
check("a measured solution reason that writes less is outranked", eq.solution_outranked(rows, NOW, {}, LOW, bar), True)
check("one that writes as much or more is not", eq.solution_outranked(rows, NOW, {}, HIGH, bar), False)
check("one not measured yet still leads (one short read)", eq.solution_outranked(rows, NOW, {}, NEW, bar), False)
check("a reason with no row at all still leads", eq.solution_outranked(rows, NOW, {}, "never seen", bar), False)
check("a heading-rescan reason's own rows alone read as zero", eq.solution_outranked(rows, NOW, {}, FEEDER, bar), True)
check("pooled with the reads it feeds it is not outranked", eq.solution_outranked(rows, NOW, {}, FEEDER, bar, frozenset([FEEDER])), False)
check("the pool is no help to a reason that is no feeder", eq.solution_outranked(rows, NOW, {}, LOW, bar, frozenset([FEEDER])), True)
check("the rows of the fix reads that left the window count (past)",
      eq.solution_outranked([], NOW, {NEW: [10, 0, 1.2]}, NEW, bar), True)
check("reads older than the window do not", eq.reason_seen([[NOW - 13 * 3600, "fix", LOW, 5, 360.0]], NOW, {}, (LOW,)), [0, 0, 0.0])
check("a class other than fix is read too (a solution read classed new)",
      eq.reason_seen([[EARLIER, "new", LOW, 2, 360.0]], NOW, {}, (LOW,)), [1, 2, 0.1])
check("the heading-rescan reasons are feeders", {t for t in eq.feeder_reasons() if "solution of an unanswered puzzle" in t} != set(), True)
check("a plain solution reason is not", FIX in eq.feeder_reasons() or LOW in eq.feeder_reasons(), False)

cy = eq.ClassYield(path=None, clock=lambda: NOW)
cy.loaded, cy.rows = True, rows
check("ClassYield asks the same", (cy.solution_outranked(LOW, FIX), cy.solution_outranked(HIGH, FIX)), (True, False))

# --- the walk: what a fix reread waits for, and a read whose row shows nothing due
_real = eq.fa.fix_reason
try:
    eq.fa.fix_reason = lambda row: None
    check("no fix reason due of its row: gone", eq.fix_reread_gone({"inputs": "x"}), True)
    check("no row, or a row never read: not gone", (eq.fix_reread_gone(None), eq.fix_reread_gone({"scan": {}})), (False, False))
    eq.fa.fix_reason = lambda row: "some reason"
    check("a fix reason due of its row: not gone", eq.fix_reread_gone({"inputs": "x"}), False)
finally:
    eq.fa.fix_reason = _real


def sol(rel, reason):
    return {"kind": "read", "paper": "gale", "rel": rel, "reason": reason, "rank": 1, "needs": []}


cands = [(sol("a/1", LOW), "k1"), (sol("a/2", HIGH), "k2"), (sol("a/3", LOW), "k3"), (sol("a/4", "unmeasured reason"), "k4")]
gone = {"k2"}
me = types.SimpleNamespace(supply_cands=cands, tried=set(), busy=set(), waits=lambda v: False, vlm_waits=lambda v: False,
                           read_gone=lambda v: [k for u, k in cands if u is v][0] in gone)
me.outranked = lambda reason, fix: cy.solution_outranked(reason, fix)
count = eq._SlotBalancer.solutions_ready
check("every solution read counts but the gone one", count(me, 10), 3)
check("the count stops at the limit", count(me, 2), 2)
check("a fix reason that the measured lower reasons are below counts only the rest", count(me, 10, FIX), 1)
me.tried.add("k4")
check("a tried one is not ready", count(me, 10, FIX), 0)
me.tried.clear()
me.busy.add("k1")
check("a running one is not", count(me, 10), 2)

# a fix reread's wait is counted by its own reason and kept for the pass
fixed = {"kind": "read", "paper": "gale", "rel": "a/9", "reason": "x since", "rank": 1, "needs": []}
ask = types.SimpleNamespace(solutions_ready_for={}, free={"read": 2}, ceiling_left=2,
                            solutions_ready=lambda limit, below=None: {"x since": 0}.get(below, 5))
eq.reads_class = lambda unit: "fix"
check("a fix reread does not wait when no solution read ready outranks it", eq._SlotBalancer.fix_yields(ask, fixed), False)
check("the count is kept for its reason", list(ask.solutions_ready_for), ["x since"])
ask.solutions_ready = lambda limit, below=None: 3
ask.solutions_ready_for = {}
check("it waits when solution reads ready would take the slots left", eq._SlotBalancer.fix_yields(ask, fixed), True)

# --- read_gone spends at most GONE_PASS_SECS a pass on rows read since the plan: the rest are left to their own process
_real_gone, _real_fix, _real_reg, _real_mono, _real_log = eq.fix_reread_gone, eq.is_fix_reread, eq.registered_texts, eq.time.monotonic, eq.log
clock, asked, said = [0.0], [], []


def slow_gone(row):
    asked.append(row["n"])
    clock[0] += row.get("cost", 0.0)
    return row["gone"]


try:
    eq.fix_reread_gone, eq.is_fix_reread, eq.registered_texts = slow_gone, lambda u: True, lambda: frozenset(["r since"])
    eq.time.monotonic, eq.log = lambda: clock[0], said.append
    ledger = {f"a/{i}": {"inputs": "x", "n": i, "gone": True, "cost": 0.0} for i in range(6)}
    ledger["a/0"]["cost"] = eq.GONE_PASS_SECS + 40.0  # the first of a paper in a process: the cold read of its held puzzles
    gme = types.SimpleNamespace(stands={"gale": ledger}, stood=lambda u: True, gone_seen={}, gone_spent=0.0)
    units = [{"kind": "read", "paper": "gale", "rel": f"a/{i}", "reason": "r since", "rank": 1, "needs": []} for i in range(6)]
    got = [eq._SlotBalancer.read_gone(gme, u) for u in units]
    check("the check in flight is not cut short, the rows after it are not asked", (asked, got), ([0], [True] + [False] * 5))
    check("the pass says so once", len(said), 1)
    check("only the asked row is kept", len(gme.gone_seen), 1)
    gme.gone_spent = 0.0  # start_reads: the next pass
    got = [eq._SlotBalancer.read_gone(gme, u) for u in units]
    check("the next pass asks the rest, the kept answer standing", (asked, got), ([0, 1, 2, 3, 4, 5], [True] * 6))
    check("cheap checks never reach the bound", len(said), 1)
finally:
    eq.fix_reread_gone, eq.is_fix_reread, eq.registered_texts, eq.time.monotonic, eq.log = _real_gone, _real_fix, _real_reg, _real_mono, _real_log

shutil.rmtree(_home, ignore_errors=True)
if failed:
    sys.exit(1)
print("ok")
