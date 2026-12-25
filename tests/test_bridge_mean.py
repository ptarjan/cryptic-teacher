#!/usr/bin/env python3
# The pacer projects the bridge's spend to the weekly reset at its mean over a
# week (prereset_plan.bridge_mean), not at the 6-hour rate of a busy morning.
# 2026-11-05: 1.4 pts/h x 140 h exceeded all that was left, so the width was 0.
#
#     python3 tests/test_bridge_mean.py
import _path  # puts tools/ on sys.path
import contextlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

os.environ["CT_CLOUD_DIR"] = tempfile.mkdtemp()
import cloud_burn
import prereset_plan as P
import token_prices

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

# The cloud batches' part of the bridge's figure, and what the batches out have still to spend.
cloud_burn.root().joinpath("batch").mkdir(parents=True, exist_ok=True)
used = {"model": "opus", "input": 0, "output": 1000, "cache_read": 0, "cache_5m": 0, "cache_1h": 0}
w = token_prices.total_weight("opus", cloud_burn.as_usage(used))
ran = [{"at": 1000, "event": "sent", "batch": "done-1", "id": i} for i in "ab"]
ran.append({"at": 4600, "event": "usage", "batch": "done-1", "id": "", "usage": [used]})
(cloud_burn.root() / "log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in ran))
for name, rec in [("out-1", {"ids": list("cdef"), "got": ["c"], "until": 9000}),
                  ("late-1", {"ids": ["g"], "until": 100}),
                  ("shut-1", {"ids": ["h"], "until": 9000, "closed": 4000}),
                  ("said-1", {"ids": ["i"], "until": 9000, "usage": True})]:
    (cloud_burn.root() / "batch" / f"{name}.json").write_text(json.dumps(rec))
check("owed: the puzzles not home yet of the batches still running, at a reported puzzle's weight",
      w > 0 and abs(cloud_burn.owed(5000) - 3 * w / 2) < 1e-6 * w)
check("the cloud's points an hour over the window", abs(P.cloud_rate(2.0 / w, 4600, 2.0) - 1.0) < 0.02)
check("no points a token: unknown", P.cloud_rate(None, 4600, 2.0) is None)
check("a mean that is no fit's: unknown", P.mean_cloud(json.dumps({"at": 4600, "rate": 1.0}), 5000) is None)
(cloud_burn.root() / "log.jsonl").unlink()
check("no report to go by: nothing owed", cloud_burn.owed(5000) == 0.0)
for rec in (cloud_burn.root() / "batch").glob("*.json"):
    rec.unlink()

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
        burn.append((True, tokens, t + 150))
    pct += PER_TOKEN * tokens + REST / 12
    if pct >= 99:
        pct = 0.0
    rows.append((t + 300, float(int(pct))))  # whole points, as the meter reads
rest, per_token = P.fit_spend(rows, burn)
check(f"the fit finds the unseen spend ({rest:.2f} pts/h) and the burn's points per token "
      f"({per_token * 1e6:.3f} a million)", abs(rest - REST) < 0.5 and abs(per_token - PER_TOKEN) < 0.03e-6)
check("too few stretches: no fit", P.fit_spend(rows[:60], burn) is None)
check("no tokens on record: no fit", P.fit_spend(rows, []) is None)
steady = [(True, 1e6, t0 + i * 300 + 150) for i in range(96 * 12)]
check("tokens that never varied: no fit", P.fit_spend([(t0 + i * 300, float(i % 90)) for i in range(96 * 12)], steady) is None)

# 12-25: the cloud batches' spend is on no transcript here, and they work when the burn does. With the slope over the
# burn's tokens alone it read as the burn's: a run at 1.35 points an hour, and one run allowed where two were.
# That week in two-hour steps, in millions of token weight an hour (the burn's, others here, the cloud's) at PRICE
# points each, and UNSEEN points an hour from elsewhere: five days with no burn, a day and a half of it, mostly
# beside the cloud, a quiet stretch, and both starting again.
PRICE, UNSEEN, SLOT = 0.145e-6, 1.6, 1.5e6
OTHERS = [4.4, 3.5, 6.4, 1.8, 4.6, 2.1, 1.5, 1.0, 9.5, 5.7, 2.0, 2.5]
week = [(0.0, OTHERS[i % 12], 0.0) for i in range(60)]
week += [(1.6, 6.7, 0.0)] * 6 + [(2.8, 4.0, 24.0)] * 3 + [(3.6, 9.2, 47.7)] * 3 + [(3.0, 4.1, 37.1)] * 3
week += [(1.3, 8.4, 1.0)] * 3 + [(0.0, 0.7, 0.0)] * 5 + [(1.5, 1.5, 12.9)]
marks, usage_rows, cloud, used = [], [(t0, 0.0)], [], 0.0
for i, step in enumerate(week):
    begun = t0 + i * 7200
    if step[2]:
        cloud.append((begun, step[2] * 2e6))
    for j in range(24):
        t = begun + j * 300
        marks += [(True, step[0] * 1e6 / 12, t + 150), (False, step[1] * 1e6 / 12, t + 150)]
        used += (sum(step) * 1e6 * PRICE + UNSEEN) / 12
        usage_rows.append((t + 300, float(int(used % 100))))
end = usage_rows[-1][0]
(cloud_burn.root() / "log.jsonl").write_text("".join(json.dumps(row) + "\n" for at, weight in cloud for row in (
    {"at": at, "event": "sent", "batch": f"b{at}", "id": "x-1"},
    {"at": at, "event": "sent", "batch": f"b{at}", "id": "x-2"},
    # an Opus 5.6 output token is $20 a million, a weight of 4
    {"at": at + 7200, "event": "usage", "batch": f"b{at}", "id": "", "clues": {}, "usage": [
        {"model": "claude-opus-5-6", "input": 0, "cache_read": 0, "cache_5m": 0, "cache_1h": 0, "output": weight / 4}]})))
check("the cloud's spend is what its batches reported",
      abs(sum(w for w, _ in cloud_burn.spend(t0, end)) / sum(w for _, w in cloud) - 1) < 1e-6)
half = cloud_burn.spend(cloud[0][0] + 3600, cloud[0][0] + 7200)
check("spread over the time each was out", abs(sum(w for w, _ in half) / (cloud[0][1] / 2) - 1) < 0.02)
alone = P.fit_spend(usage_rows, [m for m in marks if m[0]])[1] * SLOT
check(f"over the burn's tokens alone a run reads {alone:.2f} points an hour, over 3 times its own", alone > 3 * PRICE * SLOT)
P.weekly_usage.SAMPLE_CSV_PATH = os.path.join(os.environ["CT_CLOUD_DIR"], "usage.csv")
Path(P.weekly_usage.SAMPLE_CSV_PATH).write_text("".join(f"{t},seven_day,{p},0\n" for t, p in usage_rows))
P.transcript_marks = lambda _projects, _cwd, since, until: ([m for m in marks if since <= m[2] <= until], 2.0)
P.time.time = lambda: end
pools = [f"  weekly 1% -> 1% in 0.083h at width 1.0 (pool of 1, ended {end - 300 * i})" for i in reversed(range(24))]
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / ".prereset.debug.log").write_text("\n".join(pools))
    P.refresh_bridge_mean(tmp)
    spend = P.bridge_spend(tmp, pools, end, 100, spawn=False)
check(f"beside a busy cloud a run at home still reads its own spend ({spend.rate:.2f} pts/h)",
      spend.fit and abs(spend.rate / (PRICE * SLOT) - 1) < 0.15)
hours = len(week) * 2
at_home = PRICE * sum(w for mine, w, _ in marks if mine) / hours
check(f"the cloud's is everybody else's ({spend.mean:.2f} pts/h), and the two add up to the meter",
      abs(spend.mean + at_home - used / hours) < 0.25)
others = sum(PRICE * 1e6 * (step[1] + step[2]) + UNSEEN for step in week[-3:]) / 3
check(f"in the short rate too ({spend.short:.2f} pts/h, really {others:.2f})", abs(spend.short - others) < 0.4)
caps = [P.overnight_cap(10, end, end + 22 * 3600, rate, 1.5, end + 14 * 3600) for rate in (spend.rate, alone)]
check(f"the night allows {caps[0]} runs, not {caps[1]}", caps[0] >= 2 > caps[1])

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
                                "prices": P.FIT_STAMP}))
    check("the fit's own rest is projected with it", P.bridge_mean(Path(tmp), now, peak, spawn=False, key="rest") == 4.8)
    check("the split's rate without it", P.bridge_mean(Path(tmp), now, peak, spawn=False) == 0.8)
    check("the fit is read back", P.fitted(path.read_text()) == (2e-7, 3e6))
    check("a fit at other prices is not read", P.fitted(json.dumps(dict(json.loads(path.read_text()), prices="old"))) == (None, None))
    check("nor one over the burn's tokens alone",
          P.fitted(json.dumps(dict(json.loads(path.read_text()), prices=P.token_prices.STAMP))) == (None, None))
    check("nor one from before the prices were stamped",
          P.fitted(json.dumps({k: v for k, v in json.loads(path.read_text()).items() if k != "prices"})) == (None, None))
check("no fit in an older file", P.fitted(json.dumps({"at": now, "rate": mean})) == (None, None))
check("nor in no file", P.fitted(None) == (None, None))

# 12-21: samples stopped for 15 minutes and more several times a day. Each time the others were
# read as 0.5 pts/h to the reset and as nothing overnight, so the width jumped, then fell back.
HOUR, renews = 3600, P.RESET_RENEWS
state = {}


def plan(home, at, last, pct, short):
    """(runs needed, runs the night allows, the width line) at `at`, the newest sample at
    `last` and the others at `short` an hour in the samples: width() itself."""
    rows = range(int(last) - 7 * HOUR, int(last) + 1, 300)
    Path(P.weekly_usage.SAMPLE_CSV_PATH).write_text("".join(
        f"{t},seven_day,{round(pct - short * (last - t) / HOUR)},{renews + 15 * HOUR}\n" for t in rows))
    state.update(at=at, pct=pct)
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        P.width("5")
    line = next(ln for ln in err.getvalue().splitlines() if ln.startswith("width "))
    cap = re.search(r"overnight cap (\d+)", line)
    return json.loads((home / P.mem_gate.BURN_STATE).read_text())["need"], cap and int(cap[1]), line


with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    os.environ.update(CT_MAIN_CHECKOUT=tmp, RESET_ANCHOR=str(home / "anchor.json"), OWNER_AWAY=str(home / "away.json"))
    (home / "anchor.json").write_text(json.dumps({"left": 0, "at": renews - 5 * 86400}))
    P.weekly_usage.SAMPLE_CSV_PATH = str(home / "usage.csv")
    P.weekly_usage.usage_pct = lambda _group: state["pct"]
    P.weekly_usage.resets_in_hours = lambda _group: ((renews + 15 * HOUR - state["at"]) / HOUR, None)
    P.transcript_marks = lambda *_a: ([], 0.0)
    P.cpu_load = lambda _path: None
    P.awake.load = lambda *_a, **_k: {"span": (22.5, 30.5), "last": None}
    P.time.time = lambda: state["at"]
    measured = {"at": renews - 21 * HOUR, "rate": 0.54, "rest": 2.2, "per_weight": 4.25e-7, "slot_weight": 1e6,
                "prices": P.FIT_STAMP}
    for name, start, pct, short, want in [("the afternoon", renews - 20 * HOUR, 20, 0.3, 4),
                                          ("his night", renews - 13 * HOUR, 60, 2.2, 2)]:
        (home / P.BRIDGE_MEAN_FILE).write_text(json.dumps(measured))
        # minutes on, minutes at the newest sample: sampled, 16 and 30 minutes without, sampled again
        got = [plan(home, start + at * 60, start + last * 60, pct, short) for at, last in [(0, 0), (16, 0), (30, 0), (35, 35)]]
        check(f"{name}: the pace holds as samples stop and come back ({[g[0] for g in got]})", [g[0] for g in got] == [want] * 4)
        check("the line says which plans had no recent sample",
              ["no recent sample" in g[2] for g in got] == [False, True, True, False])
        if name == "his night":
            sampled = [plan(home, start + at * 60, start + at * 60, pct, short)[1] for at in (0, 16, 30, 35)]
            check(f"the overnight cap is the one unbroken samples give ({[g[1] for g in got]}, {sampled})",
                  [g[1] for g in got] == sampled and None not in sampled)
    stale = P.bridge_spend(home, [], start + 30 * 60 + 35 * 60)
    check(f"stale: both rates are the mean on file ({stale})", (stale.short, stale.mean, stale.stale) == (2.2, 2.2, True))
    (home / P.BRIDGE_MEAN_FILE).write_text(json.dumps(dict(measured, prices="old")))
    for at, what in [(35, "sampled"), (65, "not sampled")]:
        moved = P.bridge_spend(home, [], start + at * 60, spawn=False)
        check(f"a price moved, {what}: the last fit's points an hour stand until the refit ({moved})",
              (moved.mean, round(moved.rate, 3), moved.short >= 2.2) == (2.2, 0.425, True))
    (home / P.BRIDGE_MEAN_FILE).write_text(json.dumps(dict(measured, rest=None, per_weight=None)))
    check("no fit on file: the mean it holds", P.bridge_spend(home, [], start + 65 * 60)[:2] == (0.54, 0.54))
    (home / P.BRIDGE_MEAN_FILE).unlink()
    check("never measured: the conservative default",
          P.bridge_spend(home, [], start + 65 * 60)[:2] == (P.OTHER_USE_DEFAULT, P.OTHER_USE_DEFAULT))

sys.exit(1 if fails else 0)
