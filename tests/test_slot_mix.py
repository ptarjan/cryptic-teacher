#!/usr/bin/env python3
# Which reads get slots: does a reason measured poorer than never-read ride the "again" rate, are deferred runs charged to the
# read that finishes it, do reads that ask the VLM nothing wait for a full ask list?
#
#     python3 tests/test_slot_mix.py
import json
import os
import tempfile
import time
import types

import _path  # puts tools/ on sys.path
import edition_queue as Q

fails = []


def check(name, ok, *detail):
    if not ok:
        fails.append(name)
        print("FAIL", name, *detail)


NOW = 1000000.0
H = 3600.0
POOR, GOOD, FEW = "a poor fix", "a good fix", "a new fix"


def rows(*parts):
    out = []
    for cls, reason, reads, wrote, hours in parts:
        out += [[NOW - 100.0, cls, reason, wrote if i == 0 else 0, hours * H / reads] for i in range(reads)]
    return out


# Never-read pages write 4 in 2 hours (2 a unit-hour); POOR 1 in 3 hours across "again" and "fix" rows; GOOD 12 in 2 hours; FEW is short.
held = rows(("new", "never read", 8, 4, 2.0), ("again", POOR, 4, 1, 2.0), ("fix", POOR, 2, 0, 1.0),
            ("again", GOOD, 5, 12, 2.0), ("again", FEW, 2, 0, 0.1))
poor = Q.poor_reasons(held, NOW, {})
check("a reason measured below never-read is poor, its again and fix rows pooled", POOR in poor, poor)
check("one that pays is not", GOOD not in poor, poor)
check("one with too few reads or hours is not measured, so not poor", FEW not in poor, poor)
check("never-read itself is no fix reason", "never read" not in poor, poor)
check("fix_seen counts the again rows of a reason", Q.fix_seen(held, NOW, {})[POOR][0] == 6)
check("past: a measured reason stays measured after its rows aged out", POOR in Q.poor_reasons(
    [r for r in held if r[2] != POOR] + rows(("new", "never read", 8, 4, 2.0)), NOW, {POOR: [6, 1, 3.0]}))


def yield_of(rs):
    y = Q.ClassYield(clock=lambda: NOW)
    y.loaded = True
    y.rows = rs
    return y


# again_first: a poor reason's page is an ordinary fix reread, held to its reason's slots; a paying reason's page still leads.
Q.CLASS_YIELD = yield_of(held)
page = {"kind": "read", "paper": "telegraph", "rel": "a/1950-01-01", "rank": 2, "again": "2026-11-01T00:00:00+00:00"}
bad, good = {**page, "reason": POOR}, {**page, "reason": GOOD}
Q.UNFILED_FIRST = tuple(Q.UNFILED_FIRST) + (POOR, GOOD)  # fix rereads for reads_class
check("again pays overall", Q.CLASS_YIELD.again_pays())
check("a paying reason's page is of the again class", Q.again_first(good) and Q.reads_class(good) == "again")
check("a poor reason's page is not", not Q.again_first(bad) and Q.reads_class(bad) == "fix" and not Q.never_read_unit(bad))
check("the poor set is the rows' own, once a minute", POOR in Q.CLASS_YIELD.poor_reasons() and GOOD not in Q.CLASS_YIELD.poor_reasons())

# A reason moved from again to fix is not explored again: fix_split sees its rows and gives it no slot.
split = Q.fix_split(held, {POOR: 40, GOOD: 40}, 10, 8, NOW, {})
check("measured poor: no slot, no exploring", POOR not in split.slots and POOR not in split.need, split)

# The deferred seconds survive a reload with the deferral backoff, and an old three-field file still loads.
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "q.defer")
    key = ("telegraph", "a/1950-01-01", "read")
    Q.keep_defers(path, {key: 2}, {key: time.monotonic() + 60}, {key: 321.46})
    runs, until, secs = Q.last_defers(path)
    check("deferred seconds kept", runs == {key: 2} and secs == {key: 321.5}, runs, secs)
    with open(path, "w") as f:
        json.dump([[list(key), 1, time.time() + 60]], f)
    runs, until, secs = Q.last_defers(path)
    check("an older file has no seconds", runs == {key: 1} and secs == {}, runs, secs)

# vlm_waits: with the spool at its cap a read that may ask waits, one that asks nothing starts, a solution read starts.
Q.vlm_up = lambda: True
Q.ask_dry = lambda reason: reason.endswith("dry")
Q.answers_linked = lambda unit: False


def picker():
    return types.SimpleNamespace(full_wait={}, spool_wait={}, spool_cap_hit=True, full_free=[], full_held=set(), cap_held=set(),
                                 vlm_held=set(), vlm_wet=set(), defer_until={}, vlm_now=[], vlm_lost_at=[-1e9], vlm_logged=[None, 0], vlm_off=False)


def waits(u):
    me = picker()
    return Q._RankPicker.vlm_waits(me, u), me


asks = {**page, "reason": "asks the model", "paper": "telegraph"}
dry = {**page, "reason": "asks nothing dry", "paper": "telegraph"}
got, me = waits(asks)
check("a full ask list holds a read that may ask", got and me.cap_held == {Q.key_of(asks)}, got, me.cap_held)
got, me = waits(dry)
check("a read whose reason asks nothing passes it", not got and not me.cap_held, got, me.cap_held)
me = picker()
me.spool_cap_hit = False
check("below the cap nothing is held", not Q._RankPicker.vlm_waits(me, asks))


# An awarded slot stands owed: the first reason of the awards with slots unfilled and a read still to start.
slots = {"best": 4, "next": 2}
check("owed: the best reason with slots free and reads left", Q.owed_reason(slots, {"best": 1}, {"best": 9, "next": 5}) == "best")
check("owed: its slots filled, the next", Q.owed_reason(slots, {"best": 4}, {"best": 9, "next": 5}) == "next")
check("owed: no read of it left to start, no slot owed", Q.owed_reason(slots, {"best": 1}, {"best": 1, "next": 0}) is None)
check("owed: nothing awarded", Q.owed_reason({}, {}, {"best": 3}) is None)

slot_owed = Q._SlotBalancer.slot_owed
# slot_owed: an "again" read of a reason measured below the owed rate does not take the slot; others do.
def gate(owed_rate, rates, relax=0, owed="best"):
    return types.SimpleNamespace(idle_relax=relax, owed=owed, owed_rate=owed_rate, reason_rates=rates)


Q.CLASS_YIELD = yield_of(held)
check("a lower-paying again read waits for the owed slot", slot_owed(gate(8.0, {GOOD: 4.0}), good))
check("an again read paying as much goes", not slot_owed(gate(4.0, {GOOD: 4.0}), good))
check("an unmeasured reason's read goes", not slot_owed(gate(8.0, {}), good))
check("nothing owed: it goes", not slot_owed(gate(8.0, {GOOD: 4.0}, owed=None), good))
check("a walk that left slots empty lifts the hold", not slot_owed(gate(8.0, {GOOD: 4.0}, relax=1), good))
check("a never-read read is not held", not slot_owed(gate(8.0, {"never read": 1.0}), {**page, "reason": "never read", "again": None}))
check("the hold is one of the caps a walk with empty slots gives way", "fix slots owed" in Q.RELAX_FIRST)

print("slot mix:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
