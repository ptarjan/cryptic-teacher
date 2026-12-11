#!/usr/bin/env python3
# The pacer projects the bridge's spend to the weekly reset at its mean over a
# week (prereset_plan.bridge_mean), not at the 6-hour rate of a busy morning.
# 2026-11-05: 1.4 pts/h x 140 h exceeded all that was left, so the width was 0.
#
#     python3 tests/test_bridge_mean.py
import _path  # puts tools/ on sys.path
import json
import sys
import tempfile
from pathlib import Path

import prereset_plan as P

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


R = 2.09 / 6.37  # points per run-hour, as in the planner's own cases
peak, mean = 1.4, 0.2
check("the 6h peak over 140h spends it all: need 0", P.paced_need(6, 140, R, peak) == 0)
need = P.paced_need(6, 140, R, mean)
check(f"the weekly mean leaves a real need ({need})", need is not None and need >= 1)

check("the burn's cwd as its records name it", P.same_tree(
    "/home/mac/.cryptic-teacher/prereset_backfill", "/home/srv/.cryptic-teacher/prereset_backfill"))
check("another tree is not the burn", not P.same_tree(
    "/home/mac/github/cryptic-teacher", "/home/srv/.cryptic-teacher/prereset_backfill"))
check("no cwd is not the burn", not P.same_tree(None, "/burn"))

now = 1_000_000.0
with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    path = home / P.BRIDGE_MEAN_FILE
    check("no file: the short rate stands", P.bridge_mean(home, now, peak, spawn=False) == peak)
    path.write_text("garbage")
    check("unreadable file: the short rate stands", P.bridge_mean(home, now, peak, spawn=False) == peak)
    path.write_text(json.dumps({"at": now - 3600, "rate": mean}))
    check("fresh file: its mean", P.bridge_mean(home, now, peak, spawn=False) == mean)
    path.write_text(json.dumps({"at": now - 3 * P.BRIDGE_MEAN_TTL_S, "rate": mean}))
    check("stale file still serves", P.bridge_mean(home, now, peak, spawn=False) == mean)
    path.write_text(json.dumps({"at": now + 99, "rate": mean}))
    check("a file from the future is unread", P.bridge_mean(home, now, peak, spawn=False) == peak)

# The meter counts spend no transcript on this machine shows. 2026-12-09: splitting the
# whole rise between the local transcripts read a run at 3-4 times its real points, the pace
# asked for 4-6 runs, and the week turned over at 77%. fit_spend takes the two apart.
PER_TOKEN, REST = 0.2e-6, 5.0  # points per token weight, and an hour from everything else
t0 = 1_700_000_000
burn, rows, pct = [], [(t0, 0.0)], 0.0
for i in range(96 * 12):  # four days in 5-minute steps, the burn's tokens rising and falling
    t = t0 + i * 300
    tokens = [0.0, 0.5e6, 1.5e6, 3e6][i // 36 % 4]
    if tokens:
        burn.append((t + 150, tokens))
    pct += PER_TOKEN * tokens + REST / 12
    if pct >= 99:
        pct = 0.0
    rows.append((t + 300, float(int(pct))))  # whole points, as the meter reads
rest, per_token = P.fit_spend(rows, burn)
check(f"the fit finds the unseen spend ({rest:.2f} pts/h) and the burn's points per token "
      f"({per_token * 1e6:.3f} a million)", abs(rest - REST) < 0.5 and abs(per_token - PER_TOKEN) < 0.03e-6)
check("too few stretches: no fit", P.fit_spend(rows[:60], burn) is None)
check("a burn that never ran: no fit", P.fit_spend(rows, []) is None)
steady = [(t0 + i * 300 + 150, 1e6) for i in range(96 * 12)]
check("a burn that never varied: no fit", P.fit_spend([(t0 + i * 300, float(i % 90)) for i in range(96 * 12)], steady) is None)

# A slot is one of the pool asked for: the 45 in flight are mostly finished runs waiting to commit.
line = "  weekly 1% -> 2% in 0.083h at width {} (pool of {}, ended {})"
log = [line.format("45.15", 10, t0 + 300 * (i + 1)) for i in range(24)]
even = [(t0 + 300 * i + 150, 2.5e6) for i in range(24)]
slot = P.slot_weight(log, even, t0 + 7300)
check(f"tokens per slot-hour count the pool ({slot})", slot is not None and abs(slot / 3e6 - 1) < 0.02)
late = even[:12] + [(t, w / 5) for t, w in even[12:]]
slot = P.slot_weight(log, late, t0 + 7300, hours=0.5)
check(f"near the reset it looks back no further than it must hold for ({slot})",
      slot is not None and abs(slot / 0.6e6 - 1) < 0.02)
check("too few dated intervals: none", P.slot_weight(log[:5], even, t0 + 7300) is None)
check("undated lines are not read", P.slot_weight(["  weekly 1% -> 2% in 0.083h at width 5.0 (pool of 5)"] * 20,
                                                  even, t0 + 7300) is None)


def night(estimate, rest=REST, cap=20, hours=8.4, spend=0.6):
    """Where a week at 1% lands `hours` on, re-planned every 5 minutes: estimate(points and
    run-hours so far) gives (others' rate, a run's); a run really spends `spend` an hour."""
    pct, points, run_hours = 1.0, 2.2 * 20, 20.0  # 20 run-hours logged before at 2.2
    while hours > 0:
        others, rate = estimate(points, run_hours)
        runs = min(cap, P.paced_need(pct, hours, rate, others))
        step = (runs * spend + rest) / 12
        pct, points, run_hours = pct + step, points + step, run_hours + runs / 12
        hours -= 1 / 12
    return pct


old = night(lambda points, run_hours: (0.8, points / run_hours), rest=3.0)
new = night(lambda points, run_hours: (REST, 0.6), rest=3.0)
check(f"12-09, others at 3 of the 5 an hour projected: {new:.0f}% fitted, {old:.0f}% split", old < 90 and new > 95)
high = night(lambda points, run_hours: (REST, 0.6), rest=7.0)
check(f"others at 7 of 5 an hour: no more than they spend themselves ({high:.0f}%)", high < 101)

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / P.BRIDGE_MEAN_FILE
    path.write_text(json.dumps({"at": now - 60, "rate": 0.8, "rest": 4.8, "per_weight": 2e-7, "slot_weight": 3e6,
                                "prices": P.token_prices.STAMP}))
    check("the fit's own rest is projected with it", P.bridge_mean(Path(tmp), now, peak, spawn=False, key="rest") == 4.8)
    check("the split's rate without it", P.bridge_mean(Path(tmp), now, peak, spawn=False) == 0.8)
    check("the fit is read back", P.fitted(path.read_text()) == (2e-7, 3e6))
    check("a fit at other prices is not read", P.fitted(json.dumps(dict(json.loads(path.read_text()), prices="old"))) == (None, None))
    check("nor one from before the prices were stamped",
          P.fitted(json.dumps({k: v for k, v in json.loads(path.read_text()).items() if k != "prices"})) == (None, None))
check("no fit in an older file", P.fitted(json.dumps({"at": now, "rate": mean})) == (None, None))
check("nor in no file", P.fitted(None) == (None, None))

sys.exit(1 if fails else 0)
