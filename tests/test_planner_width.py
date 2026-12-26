#!/usr/bin/env python3
"""The planner's width: the caps (memory, CPU, load, quota pace, ceiling), the rate read off the log, the width
published, and why it is what it is."""
import contextlib
import json
import os
from pathlib import Path
import re
import sys

import _path  # puts tools/ on sys.path
from _check import report, wrong
from _planner import _utc
import footprint
import mem_gate
import mem_pressure
import prereset_plan as pp
import weekly_usage

NAMED_CAPS_CASES = [
    ((1, 1, (1, 0), None), ["overnight 1"]),            # the pace held to the overnight cap
    ((1, 1, (1, 0), None, True), ["overnight 1"]),      # a rush held to it: its pace reads "rush"
    ((1, 1, (3, 0), None), []),                         # an overnight cap over the width binds nothing
    ((5, 5, None, None), []),                           # on pace: the pace names itself
    ((1, None, None, 1), ["pace unknown 1"]),           # no pace: the last width held
    ((1, None, None, 1, True), []),                     # a rush always has its pace
]


# (need, memory cap, cpu cap, current width) -> width
WIDTH_CASES = [
    ((3, 3, None, 3), 3),          # 11-11: rushing at 2.9 GB free under a 4 GB reserve, 3 runs alive: 3, not 348
    ((4, 40, 40, 14), 4),          # on track: the need, however small
    ((26, 40, 40, 14), 26),        # behind: wider than now
    ((26, 8, 40, 14), 8),          # memory holds 8
    ((26, 40, 6, 14), 6),          # the idle cores hold 6
    ((26, 40, None, 14), 26),      # CPU unmeasured: no cap
    ((None, None, None, None), pp.DEFAULT_WIDTH),  # nothing readable
    ((None, 40, 40, 9), 9),        # meter unread: keep the current width
    ((60, None, 40, 14), pp.DEFAULT_CEILING),      # memory unread
    ((26, 0, 40, 14), 1),          # no memory free: still one run
    ((26, 40, 0, 14), 1),          # no core idle: still one run
    ((0, 40, 40, 14), 1),          # bridge spends the window: one run without --may-pause
    ((0, 40, 40, 14, 0), 0),       # ...and none for one that naps at 0
    ((26, 40, 0, 14, 0), 0),       # no core idle, for one that naps
]


# (weekly pct, hours to its reset, per-run rate and bridge points an hour in
#  weekly points) -> need; EXHAUSTED is 99. Every need is due at the reset
# (aim_hours), less only AIM_MIN_H.
R = 6.0


NEED_CASES = [(a, w) for a, w in [
    ((89, 10.0, 2.0 / R, 0), 3),     # 10 weekly over 10h at a third a run-hour
    ((59, 10.0, 2.0 / R, 0), 12),    # 40 weekly over 3.33 run-hours a run
    ((99, 10.0, 2.0 / R, 0), 0),     # week spent to EXHAUSTED
    ((100, 10.0, 2.0 / R, 0), 0),    # past it
    ((None, 10.0, 2.0 / R, 0), None),
    ((50, None, 2.0 / R, 0), None),  # reset unread
    ((50, 10.0, 0, 0), None),        # no rate
    # reset passed: a fresh week, 99 points over 168h at a third a run-hour
    ((50, 0.0, 2.0 / R, 0), 2),
    ((100, -0.1, 2.0 / R, 0), 2),    # the meter still shows the week just spent
    # The bridge's projected spend comes off the top: the burn takes the surplus.
    ((59, 10.0, 2.0 / R, 12 / R), 6),    # bridge 20 of the 40, projected to the reset
    ((59, 10.0, 2.0 / R, 35 / R), 0),    # bridge alone spends the week by the reset
    ((59, 10.0, 2.0 / R, None), 12),     # bridge unmeasured: nothing subtracted
    # weekly 10% with 58h to go, bridge 4 an hour, 1.95 a run, 6.5
    ((10, 58.0, 1.95 / 6.5, 4 / 6.5), 3),
    # 2026-10-13 23:00: 73% with 10.5h left, bridge 7.4 an hour from one busy
    # hour, needed 4 aimed at the reset, and the week ended at 90%
    ((73, 10.5, 2.09 / 6.37, 7.4 / 6.37), 4),
    # capacity short: 11% weekly left with 2h to go in 4 run-hours, 16 runs:
    # more than a cpu cap of 3-10 holds, so width_for runs at the cap from now
    # and the need rises as the hours shrink
    ((88, 2.0, 2.0 / R, 0), 16),
    ((88, 1.0, 2.0 / R, 0), 33),
    ((88, 0.05, 2.0 / R, 0), 660),   # the floor: the last checkpoint is finite
]]


# Replays of a week paced every 5 minutes, where the bridge spends less than
# projected and a cap holds the width: (its pct, hours left, per-run rate,
# bridge projected, bridge real, width cap, share of the width really running)
# -> must reach EXHAUSTED (within REPLAY_SLACK) at the reset. This is
# 2026-10-13's night (it ended at 90%).
REPLAY_SLACK = 1.5  # aimed at the reset with no margin: a point or so short is a hit


REPLAY_CASES = [
    (60, 16.0, 2.09 / 6.37, 5.0 / 6.37, 2.5 / 6.37, 8, 0.95),
]


def replay(pct, hours, rate, bridge_proj, bridge_real, cap, share, step=1 / 12):
    """The meter's level at the reset; it is read in whole points, as
    weekly_usage gives it, and spent in steps of five minutes."""
    while hours > 0:
        need = pp.paced_need(int(pct), hours, rate, bridge_proj) or 0
        pct += (min(need, cap) * share * rate + bridge_real) * step
        hours -= step
    return pct


# (csv text, start, end) -> (points, hours) the weekly meter rose
_ROW = "{},seven_day,{},9999999999\n"


METER_CASES = [
    ("".join(_ROW.format(t, p) for t, p in [(0, 10), (1800, 14), (3600, 20)]),
     0, 3600, (10.0, 1.0)),
    # a reset between rows: the fall is skipped, the rise after it counts
    ("".join(_ROW.format(t, p) for t, p in [(0, 90), (1800, 2), (3600, 6)]),
     0, 3600, (4.0, 1.0)),
    # newest row too old to say anything about now
    ("".join(_ROW.format(t, p) for t, p in [(0, 10), (600, 12)]), 0, 3600, None),
    (_ROW.format(3000, 10), 0, 3600, None),
    ("garbage", 0, 3600, None),
    (None, 0, 3600, None),
]


GB = 1024 * 1024


# (meminfo, RSS of runs in flight) -> memory cap
MEM_CASES = [
    (f"MemTotal: 1 kB\nMemAvailable: {6 * GB} kB\n", [], (6 * GB - pp.MEM_HEADROOM_KB) // pp.RUN_RSS_KB),
    (f"MemAvailable: {6 * GB} kB\n", [512000, 512000], 2 + (6 * GB - pp.MEM_HEADROOM_KB) // 512000),
    (f"MemAvailable: 0 kB\n", [], 0),
    # 2026-11-11: no room, 3 seconds-old runs at 7 MB: width = runs alive
    (f"MemAvailable: 0 kB\n", [7000, 7000, 7000], 3),
    # 12-03: free swap counts as room
    (f"MemAvailable: {GB} kB\nSwapFree: {GB} kB\n", [], (2 * GB - pp.MEM_HEADROOM_KB) // pp.RUN_RSS_KB),
    (f"MemAvailable: {6 * GB} kB\n", [7000, 7000, 7000], 3 + (6 * GB - pp.MEM_HEADROOM_KB) // pp.RUN_RSS_FLOOR_KB),
    ("garbage", [], None),
    (None, [], None),
]


# (meminfo, RSS of runs in flight) -> the memory cap's inputs in words (mem_detail)
MEM_DETAIL_CASES = [
    (f"MemAvailable: {6 * GB} kB\nSwapTotal: {4 * GB} kB\nSwapFree: 0 kB\n", [],
     "memory 6.0 GB available, 230 MB a run, swap 4.0/4.0 GB used (free swap counts as room)"),
    (f"MemAvailable: {6 * GB} kB\n", [512000], "memory 6.0 GB available, 500 MB a run"),
    ("garbage", [], None),
]


# (cores other processes use, cores the burn uses, cores, runs) -> cpu cap
CPU_CASES = [
    (0.5, 1.0, 4, 4, 14),     # idle box: 3.5 cores at 0.25 a run
    (3.0, 1.0, 4, 4, 4),      # the bridge busy on 3 cores: the burn shrinks
    (4.0, 1.0, 4, 4, 0),      # nothing idle
    (5.0, 1.0, 4, 4, 0),      # overcommitted
    (0.5, 0.0, 4, 4, None),   # no burn CPU to measure a run by
    (0.5, 1.0, 4, 0, None),   # no run in flight
    (None, 1.0, 4, 4, None),
    (2.13, 0.98, 6, 13.22, 52),  # the span's average, not the 3 alive at the plan (cap 11)
]


# (RUSH's stamp, weekly pct, now) -> rush active
RUSH_CASES = [
    ("2000000\n", 71, 1000000, True),
    ("2000000\n", 99, 1000000, True),
    ("2000000\n", 100, 1000000, False),   # weekly spent
    ("2000000\n", 71, 2000000, False),    # the weekly reset passed
    (None, 71, 1000000, False),
    ("garbage", 71, 1000000, False),
    ("2000000\n", None, 1000000, False),
]


# (RUSH's stamp, weekly pct, now) -> disarmed
RUSH_OFF_CASES = [
    ("2000000\n", 71, 1000000, False), ("2000000\n", 100, 1000000, True),
    ("2000000\n", 71, 2000001, True), ("2000000\n", None, 1000000, False),
    ("garbage", 100, 1000000, False),
]


# (1-minute load, cores, uncapped width) -> load cap
LOAD_CASES = [
    (3.0, 6, 10, None),    # calm: no cap, quota use untouched
    (12.0, 6, 10, None),   # two per core: under
    (9.6, 6, 16, None),    # 2026-11-03: runs idle on the API, not a stall
    (24.0, 6, 10, None),   # exactly four per core: not above
    (26.0, 6, 10, 9),
    (30.0, 6, 16, 12),     # 11-03 ratchet: the uncapped width, not the last one
    (26.0, 6, 1, 1),       # never below 1
    (26.0, 6, 0, 1),
    (60.0, 6, 10, 4),      # swamped: two fifths
    (38.0, 6, 7, 4),       # 2026-11-01: load 38 with 7 runs
    (63.0, 6, 3, 1),
    (None, 6, 10, None),   # unread: no cap
    (30.0, 0, 10, None),
]


# (claude runs alive now, CT_SPAN_RUNS) -> runs the burn's CPU is split between
CPU_RUNS_CASES = [
    (3, "13.22", 13.22),  # the pool drained during the re-plan
    (9, "4.5", 9),        # more alive than the span averaged: those
    (5, "", 5),           # the first interval, or after a nap
    (5, None, 5),
    (5, "junk", 5),
]


WHY_CASES = [
    # (w, need, mem, cpu, busy, held, night, detail) -> reason
    ((0, 5, 4, 3, None, None, (0, 1_700_000_000), None),
     "holding back so the other rooms alone can't use up the weekly quota before the owner wakes ("
     + pp.abt(1_700_000_000) + ")"),
    ((0, 5, 0, None, None, None, None, "memory 1.1 GB available less 2 GB kept free"),
     "waiting for memory: 1.1 GB available less 2 GB kept free"),
    ((0, 5, 4, None, None, 0, None, None), "memory pressure on the machine"),
    ((0, 5, 4, None, 0, None, None, None), "the machine is busy"),
    ((0, 0, 4, None, None, None, None, None), "on pace: the weekly quota is on track without more runs"),
    ((3, 9, 4, None, None, None, None, None), None),
]


def room_self_test():
    """room_meminfo over a fake cgroup tree: the room's limit less its current use replaces the
    host's MemAvailable, swap lent to the room is no room for runs, no limit leaves the text."""
    import tempfile
    host = "MemAvailable: 9000000 kB\nSwapFree: 4000000 kB\n"
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "self").write_text("0::/rooms/r\n")
        room = t / "cg" / "rooms" / "r"
        room.mkdir(parents=True)
        (t / "cg" / "rooms" / "memory.high").write_text("max\n")
        for name, v in (("memory.high", 6 * 1048576 * 1024), ("memory.max", 10 * 1048576 * 1024),
                        ("memory.current", 5 * 1048576 * 1024), ("memory.swap.max", 0)):
            (room / name).write_text(f"{v}\n")
        got = pp.room_meminfo(host, t / "cg", t / "self")
        want = f"MemAvailable: {1048576} kB\nSwapFree: 0 kB\n"
        if wrong(got != want):
            print(f"FAIL room_meminfo {got!r} (want {want!r})", file=sys.stderr)
        (room / "memory.swap.max").write_text(f"{2 * 1048576 * 1024}\n")
        (room / "memory.swap.current").write_text(f"{1048576 * 1024}\n")
        if wrong("SwapFree: 0 kB" not in pp.room_meminfo(host, t / "cg", t / "self")):
            print("FAIL room_meminfo swap room", file=sys.stderr)
        for n in ("memory.high", "memory.max"):
            (room / n).write_text("max\n")
        # big page cache still leaves room: 5 GB current of which 4 GB file, reserve 1 GiB
        # -> used 2 GB, high 6 GB -> 4 GB room (a 1 GB-room reading without the fix)
        (room / "memory.high").write_text(f"{6 * GB * 1024}\n")
        (room / "memory.swap.max").write_text("0\n")
        (room / "memory.stat").write_text(f"anon {GB * 1024}\nfile {3 * GB * 1024}\nslab_reclaimable {GB * 1024}\n")
        if wrong(not pp.room_meminfo(host, t / "cg", t / "self").startswith(f"MemAvailable: {4 * GB} kB")):
            print("FAIL room_meminfo page cache", file=sys.stderr)
        for n in ("memory.high", "memory.max"):
            (room / n).write_text("max\n")
        if wrong(pp.room_meminfo(host, t / "cg", t / "self") != host):
            print("FAIL room_meminfo unlimited", file=sys.stderr)


def width_self_test():
    """The cases above, the rate and current width read off the log, and a
    failed read still giving a positive width."""
    checks = ([(pp.width_for, a, w) for a, w in WIDTH_CASES]
              + [(pp.paced_need, a, w) for a, w in NEED_CASES]
              + [(pp.mem_cap, (m, r), w) for m, r, w in MEM_CASES]
              # the checks' reserve: off the free memory, and off the runs when it is not free
              + [(pp.mem_cap, (f"MemAvailable: {10 * pp.RUN_RSS_KB} kB\n", [], 4 * pp.RUN_RSS_KB), 6),
                 (pp.mem_cap, ("MemAvailable: 0 kB\n", [pp.RUN_RSS_KB] * 10, 4 * pp.RUN_RSS_KB), 6),
                 (pp.mem_cap, ("MemAvailable: 0 kB\n", [pp.RUN_RSS_KB], 4 * pp.RUN_RSS_KB), 0)]
              + [(pp.mem_detail, (m, r), w) for m, r, w in MEM_DETAIL_CASES]
              + [(pp.cpu_cap, (o, b, c, r), w) for o, b, c, r, w in CPU_CASES]
              + [(pp.load_cap, (l, c, w), x) for l, c, w, x in LOAD_CASES]
              + [(pp.cpu_runs, (n, s), w) for n, s, w in CPU_RUNS_CASES]
              + [(pp.rush_active, (st, h, n), w) for st, h, n, w in RUSH_CASES]
              + [(pp.rush_disarmed, (st, h, n), w) for st, h, n, w in RUSH_OFF_CASES]
              + [(pp.ceiling, (r,), w) for r, w in [(True, 100.0), (False, pp.EXHAUSTED)]]
              + [(pp.meter_rise, (t, a, b), w) for t, a, b, w in METER_CASES]
              + [(pp.why_width, a, w) for a, w in WHY_CASES]
              + [(pp.named_caps, a, w) for a, w in NAMED_CAPS_CASES])
    for fn, args, want in checks:
        if wrong(fn(*args) != want):
            print(f"FAIL {fn.__name__}{args} = {fn(*args)} (want {want})", file=sys.stderr)
    if wrong(mem_pressure.self_test()):
        print("FAIL mem_pressure", file=sys.stderr)
    if wrong(pp.capped_rate(None, 0.9) != 0.9 or pp.capped_rate(0.5, 0.9) != 0.5 or pp.capped_rate(2.9, 0.9) != 0.9):
        print("FAIL capped_rate", file=sys.stderr)
    for args in REPLAY_CASES:
        if wrong(replay(*args) < pp.ceiling() - REPLAY_SLACK):
            print(f"FAIL replay{args}: short of {pp.ceiling():g}% at the reset", file=sys.stderr)
    line = "  weekly {}% -> {}% in 0.1h at width 14"
    logged = [line.format(i, i + 3) for i in range(12)] + [line.format(90, 2)]
    # pool lines: 0.5h at 12.5 in flight on average is 6.25 run-hours
    pool = "  weekly {}% -> {}% in 0.5h at width 12.50 (pool of 14)"
    pooled = [pool.format(i, i + 5) for i in range(12)]
    # lines with and without the pool suffix: 12 x 3 + 12 x 5 points over 12 x (1.4 + 6.25)
    mixed = logged[:12] + pooled
    for lines, want in [(logged, 3 / 1.4), (logged[:3], pp.PER_RUN_RATE),
                        (pooled, 5 / 6.25), (mixed, 96 / (12 * 7.65)),
                        # an interval with nothing in flight says nothing
                        (pooled[:9] + [pool.format(5, 9).replace("12.50", "0.00")],
                         pp.PER_RUN_RATE),
                        # 10-23: the rooms' 41 points over 3.5h at width 0.01 are not a run's rate
                        (pooled + [pool.format(38, 79).replace("0.5h at width 12.50", "3.55h at width 0.01")],
                         5 / 6.25)]:
        if wrong(abs(pp.per_run_rate(lines) - want) > 1e-9):
            print(f"FAIL per_run_rate of {len(lines)} lines = {pp.per_run_rate(lines)} "
                  f"(want {want})", file=sys.stderr)
    pools = ["--- pool of 14: a b ---", "x", "--- pool of 9: c ---", "  weekly ...",
             "--- pool of 11: 3 in flight, 40 queued ---", "  [a] started"]
    for arg, lines, want in [("12", pools, 12), (None, pools, 11), ("0", pools, 11),
                             ("x", [], None), ("7", pools, 7),
                             (None, ["--- pool of 0: ---"], None)]:
        if wrong(pp.current_width(arg, lines) != want):
            print(f"FAIL current_width({arg!r}, {lines}) = {pp.current_width(arg, lines)} "
                  f"(want {want})", file=sys.stderr)
    # The hour is tzdata's (Alberta's offset is the zone file's call); 10:59:40 rounds up a minute.
    when = _utc(2026, 11, 4, 10, 59, 40)
    if wrong(not re.fullmatch(r"Wed \d\d:00 ABT", pp.abt(when))):
        print(f"FAIL abt() = {pp.abt(when)!r}, want 'Wed HH:00 ABT'", file=sys.stderr)
    # 11-08: one reset is always held back, so the rush needs two free.
    for left, want in [(0, (False, f"pacing to {pp.abt(when)} reset; 0 of {pp.MANUAL_RESETS} manual resets left")),
                       (1, (False, f"pacing to {pp.abt(when)} reset; 1 of {pp.MANUAL_RESETS} manual resets left; 1 kept in reserve")),
                       (2, (True, f"rushing; 2 of {pp.MANUAL_RESETS} manual resets left")),
                       (3, (True, f"rushing; 3 of {pp.MANUAL_RESETS} manual resets left"))]:
        got = pp.rush_choice(left, when, when - 3 * 86400)
        if wrong(got != want):
            print(f"FAIL rush_choice({left}) = {got!r}, want {want!r}", file=sys.stderr)
    # 12-20: the last one goes too, until the count starts afresh.
    got = [pp.rush_choice(1, pp.SPEND_ALL[1] + 2 * 86400, t)[0] for t in (pp.SPEND_ALL[0] - 1, *pp.SPEND_ALL)]
    if wrong(got != [False, True, False]):
        print(f"FAIL the last reset is spendable only during SPEND_ALL: {got!r}", file=sys.stderr)
    # 11-18: within RUSH_MIN_H of the natural reset, never rush, whatever is left.
    want = (False, f"pacing to {pp.abt(when)} reset; 5 of {pp.MANUAL_RESETS} manual resets left; natural reset near")
    got = pp.rush_choice(5, when, when - 4 * 3600)
    if wrong(got != want):
        print(f"FAIL rush_choice near reset = {got!r}, want {want!r}", file=sys.stderr)
    real = weekly_usage.usage_pct
    def unreadable(_group):
        raise RuntimeError("no reading")
    weekly_usage.usage_pct = unreadable
    import tempfile
    saved = os.environ.get("CT_MAIN_CHECKOUT")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["CT_MAIN_CHECKOUT"] = tmp  # the live checkout's state stays the burn's
        try:
            import io
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                got = pp.width("7")
            # The width held for want of a pace names that, not "quota pace None".
            said = next((ln for ln in err.getvalue().splitlines() if ln.startswith("width ")), "")
            if wrong("pace unknown 7, quota pace —" not in said):
                print(f"FAIL width() with the meter unread said {said!r} "
                      "(want 'pace unknown 7, quota pace —' in its caps)", file=sys.stderr)
            # The disk's floor is a 0 with a reason of its own, whatever the other caps allow.
            short, footprint.disk_short = footprint.disk_short, lambda: True
            err = io.StringIO()
            try:
                with contextlib.redirect_stderr(err):
                    floored = pp.width("7", 0)
            finally:
                footprint.disk_short = short
            said = next((ln for ln in err.getvalue().splitlines() if ln.startswith("width ")), "")
            if wrong(floored != 0 or "disk floor 0, quota pace" not in said):
                print(f"FAIL width() under the disk's floor = {floored!r}, said {said!r}", file=sys.stderr)
            with contextlib.redirect_stderr(io.StringIO()):
                got = pp.width("7")
            if wrong(not isinstance(got, int) or got < 1):
                print(f"FAIL width() with the meter unread = {got!r} (want a positive int)",
                      file=sys.stderr)
            plan = json.loads((Path(tmp) / mem_gate.BURN_STATE).read_text())
            if wrong(plan.get("width") != got or "cpu" not in plan or plan.get("need") is not None):
                print(f"FAIL width() published {plan} (want width {got}, need None)", file=sys.stderr)
        finally:
            weekly_usage.usage_pct = real
            if saved is None:
                os.environ.pop("CT_MAIN_CHECKOUT", None)
            else:
                os.environ["CT_MAIN_CHECKOUT"] = saved
    # rush_notify: once per window, an all-clear once when it falls, again next window
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        said = []
        seq = [("weekly", 98, 0), ("weekly", 99, 1), ("weekly", 100, 0), ("weekly", 40, 1), ("weekly", 30, 0),
               ("weekly", 99, 1), ("weekly", None, 0)]
        noon = 1793563200  # 2026-11-01 12:00 Pacific: outside the night
        for name, pct, sent in seq:
            before = len(said)
            pp.rush_notify(Path(tmp), name, pct, said.append, noon)
            if wrong(len(said) - before != sent):
                print(f"FAIL rush_notify({name}, {pct}) sent {len(said) - before} (want {sent})",
                      file=sys.stderr)


if __name__ == "__main__":
    sys.exit(report("planner width", globals()))
