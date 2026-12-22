#!/usr/bin/env python3
# Does the ceiling's step-up hold (tools/mem_gate.py up_reserve / step_up_held) size its reserve from
# what was measured: the new units' steady size, how far the running pool is under its steady size, and
# the 95% fall of MemAvailable at a standing ceiling (note_avail); a grown pool -> a small reserve, a
# young one -> a large one; nothing measured (or CT_VM_UP_UNITS) -> the old FLOOR + 4 x UNIT?
#
#     python3 tests/test_mem_gate_reserve.py
#
# Fake data only; no live ~/.cache, no processes.
import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
os.environ.pop("CT_VM_UP_UNITS", None)
import mem_gate as mg

M = 1 << 20
failed = 0


def check(name, want, got):
    global failed
    if want != got:
        failed += 1
        print(f"FAIL {name}: want {want!r}, got {got!r}")
    else:
        print(f"ok   {name}")


def hist(**kinds):
    h = {}
    for k, vals in kinds.items():
        h[k] = collections.deque(vals, maxlen=mg.PEAK_KEEP)
    return h


peaks = hist(read=[300 * M] * 10, scan=[800 * M] * 10)

# No history: the old rule exactly.
res, _ = mg.up_reserve([("read", 100 * M)] * 20, 2, {})
check("no history: reserve is VM_UP_UNITS x UNIT", mg.VM_UP_UNITS * mg.UNIT, res)
check("no history: held under FLOOR + 4 UNIT, same as the old rule",
      (True, False),
      (mg.step_up_held(20, 22, 0, None, mg.FLOOR + 3 * mg.UNIT, (res, "")) is not None,
       mg.step_up_held(20, 22, 0, None, mg.FLOOR + 4 * mg.UNIT, (res, "")) is not None))
check("reserve=None keeps the old signature's rule", True,
      mg.step_up_held(20, 22, 0, None, mg.FLOOR + mg.UNIT) is not None)

# The measured rule: reserve = new units x steady size + the pool's shortfall under its steady size
# + the 95% fall of MemAvailable (scaled by the pool's growth).
steady = hist(read=[300 * M] * 10, scan=[700 * M] * 10)  # every reading: mean 500 MB
drops = collections.deque((i * 50 * M for i in range(40)), maxlen=mg.DROP_KEEP)  # 0..1950 MB, p95 = 1900 MB
check("p95 of the falls rounds up to a fall that occurred", 1900 * M, mg._quantile(drops, mg.RESERVE_Q))
check("steady size: the kind's own mean, a new unit's the whole pool's", (300 * M, 700 * M, 500 * M),
      (mg.steady_size("read", steady, peaks), mg.steady_size("scan", steady, peaks), mg.steady_size(None, steady, peaks)))
grown = [("read", 300 * M)] * 10 + [("scan", 700 * M)] * 10
res_old, parts = mg.up_reserve(grown, 2, peaks, drops, steady)
swing = int(1900 * M * min(2.0, 22 / 20))
check("grown pool: 2 new at steady size + the scaled p95 fall, nothing for the running", 1000 * M + swing, res_old)
check("parts text names each term", True,
      "2 new x 500 MB steady + 0 MB the 20 running are under their steady size + 2090 MB p95 fall in "
      f"{mg.DROP_SPAN} s of 40 measured" in parts)
check("grown pool: far under every unit's growth to its peak (the old rule's sum)", True,
      res_old < 10 * 100 * M + 2 * 800 * M + 2000 * M)
check("grown pool: a VM with FLOOR + 3.1 GB is not held, one with FLOOR + 3 GB is", (None, True),
      (mg.step_up_held(20, 22, 0, None, mg.FLOOR + 3100 * M, (res_old, parts)),
       mg.step_up_held(20, 22, 0, None, mg.FLOOR + 3000 * M, (res_old, parts)) is not None))

young = [("read", 100 * M)] * 10 + [("scan", 380 * M)] * 10
res_young, _ = mg.up_reserve(young, 2, peaks, drops, steady)
check("young pool: its shortfall under steady size is reserved too", (1000 + 2000 + 3200) * M + swing, res_young)
check("young pool: held where the grown one was not", True,
      mg.step_up_held(20, 22, 0, None, mg.FLOOR + 5000 * M, (res_young, "")) is not None)
check("the pool is summed: a unit over its steady size offsets one under it", 500 * M + int(1900 * M * min(2.0, 3 / 2)),
      mg.up_reserve([("read", 500 * M), ("read", 100 * M)], 1, peaks, drops, steady)[0])
check("a pool over its steady size adds no negative growth", 500 * M + 1900 * M * 2,
      mg.up_reserve([("read", 900 * M)], 1, peaks, drops, steady)[0])
check("the fall's scaling stops at 2 (1 running + 3 new)", 1500 * M + 1900 * M * 2,
      mg.up_reserve([("read", 300 * M)], 3, peaks, drops, steady)[0])
check("nothing running: the fall unscaled", 500 * M + 1900 * M, mg.up_reserve([], 1, peaks, drops, steady)[0])

# Too few falls measured: DROP_DEFAULT stands in. No probe readings: the mean of the recorded peaks.
few_drops = collections.deque([10 * M] * (mg.DROP_MIN - 1))
res_few, parts_few = mg.up_reserve(grown, 2, peaks, few_drops, steady)
check("under DROP_MIN falls: the default fall", 1000 * M + int(mg.DROP_DEFAULT * min(2.0, 22 / 20)), res_few)
check("under DROP_MIN falls: the text says so", True, f"default fall ({mg.DROP_MIN - 1} of {mg.DROP_MIN} measured)" in parts_few)
check("no probe readings: a unit's steady size is the mean of its kind's peaks, a new unit's of all peaks",
      (300 * M, 800 * M, 550 * M), (mg.steady_size("read", {}, peaks), mg.steady_size("scan", {}, peaks), mg.steady_size(None, {}, peaks)))
check("peaks only: 2 new x 550 + units under their mean peak + default fall",
      1100 * M + 10 * 420 * M + int(mg.DROP_DEFAULT * min(2.0, 22 / 20)),
      mg.up_reserve([("read", 300 * M)] * 10 + [("scan", 380 * M)] * 10, 2, peaks, collections.deque(), {})[0])
check("a kind with no readings takes its pool's, else every kind's", (700 * M, 500 * M),
      (mg.steady_size("scan ft", hist(**{"scan times": [700 * M] * 3, "read x": [300 * M] * 3}), peaks),
       mg.steady_size("trove", steady, peaks)))

# note_avail: a probe DROP_SPAN old records how far MemAvailable fell under it while the ceiling stood.
seen, got = collections.deque(), []
for i, a in enumerate([7000, 6500, 7200, 5000, 6000, 6800, 6900, 7100, 7000, 7300, 7400]):
    mg.note_avail(seen, i * 120, a * M, 14, got, 600)
# probe 0 (7000) saw a low of 5000 in the next 600 s; probe 1 (6500) too; 2 (7200) too; 3 (5000) never fell;
# 4 (6000) never fell; 5 (6800): its window (to t=1200) is complete at the last probe, low 6900 -> 0.
check("falls at a standing ceiling", [2000 * M, 1500 * M, 2200 * M, 0, 0, 0], got)
check("history keeps only the last span of probes", 5, len(seen))
seen, got = collections.deque(), []
for i, (a, c) in enumerate([(7000, 14), (6500, 14), (6000, 16), (5000, 16), (5500, 16), (5400, 16), (5300, 16), (5200, 16)]):
    mg.note_avail(seen, i * 120, a * M, c, got, 600)
check("a window the ceiling moved in is left out (only the probe at 16 throughout counts)", [1000 * M], got)
seen, got = collections.deque(), []
for t, a in [(0, 7000), (120, 6000), (900, 5000), (1800, 4000)]:
    mg.note_avail(seen, t, a * M, 14, got, 600)
check("a probe followed by under half a span of probes records nothing", [], got)
seen, got = collections.deque(), []
for i, a in enumerate([11000, 7000, 6500, 7200, 7000, 6900, 7100, 7000]):
    mg.note_avail(seen, i * 120, a * M, 14, got, 600, full=i > 0)
check("a window begun on a part-idle pool (a refill) is left out", [500 * M, 0], got)
check("fill_slots: the step's own units, plus the slots no unit fills yet; unknown count: the step alone",
      (2, 4, 2, 2, 2), (mg.fill_slots(14, 16, 14), mg.fill_slots(14, 16, 12), mg.fill_slots(14, 16, 15),
                        mg.fill_slots(14, 16, 0), mg.fill_slots(14, 16, None)))
mg.note_avail(seen, 0, None, 14, got, 600)
check("no MemAvailable figure: nothing noted", [500 * M, 0], got)
h = {}
mg.record_steady("read", 0, h)
mg.record_steady("read", 5 * M, h)
check("record_steady keeps positive readings only", [5 * M], list(h["read"]))

# The fall is measured from the low of the span before a probe (the low water a step up is held to), not from the
# probe's own reading: a crest followed by a pool that settles at the level it was at before leaves no fall to
# charge a reading taken in that level (12-15: p95 falls of 4-5 GB charged against readings in a trough).
for with_past in (False, True):
    seen, got, past = collections.deque(), [], collections.deque() if with_past else None
    for i, a in enumerate([5000, 5000, 5000, 9000, 5000, 5000, 5000, 5000, 5000, 5000, 5000, 5000]):
        mg.note_avail(seen, i * 120, a * M, 14, got, 600, past=past)
    check("crest then settled: the fall from the probe's own reading" if not with_past else
          "crest then settled: no fall under the low water before it",
          [0, 0, 0, 4000 * M, 0, 0, 0] if not with_past else [0] * 7, got)
seen, got, past = collections.deque(), [], collections.deque()
for i, a in enumerate([7000] * 6 + [5000] * 7):
    mg.note_avail(seen, i * 120, a * M, 14, got, 600, past=past)
check("a real step down still records its fall, from the low before it", [0] + [2000 * M] * 5 + [0, 0], got)
check("past keeps the span before the latest probe that left", True, all(past[-1][0] - t < 600 for t, _ in past))

w = collections.deque()
check("low water: the first reading is its own low", (5000 * M, None, 3000 * M),
      mg.low_water(w, 0, (5000 * M, None, 3000 * M), 600))
check("low water: the lowest of each figure over the span, a figure never read stays None",
      (5000 * M, 100 * M, 3000 * M), mg.low_water(w, 120, (9000 * M, 100 * M, 4000 * M), 600))
check("low water: a reading a span old leaves the window",
      (8000 * M, 100 * M, 4000 * M), mg.low_water(w, 700, (8000 * M, 200 * M, 5000 * M), 600))
check("low water: no vm reading is no vm figure", (None, 200 * M, 5000 * M),
      mg.low_water(collections.deque(), 0, (None, 200 * M, 5000 * M), 600))

# Replay of logged readings (full_pass.log 12-15 00:49-00:59, "VM has N MB available" on held step ups at 12 and 10
# units): the one reading the step was held to against the low water of the same ticks. A reading above the low
# water is held to the low, so a crest (9696) no longer passes what the trough just before it (5985) would not.
logged = [(0, 7691), (122, 6276), (370, 5985), (490, 7875), (665, 9696)]
w = collections.deque()
lows = [mg.low_water(w, t, (mb * M,), 600)[0] // M for t, mb in logged]
check("replay: low water of the logged readings", [7691, 6276, 5985, 5985, 5985], lows)
need = 5985 * M - mg.FLOOR  # a reserve the trough just meets
check("replay: the crest is held to the low water, the reading alone would pass a larger reserve",
      (None, True), (mg.step_up_held(10, 11, 0, None, lows[-1] * M, (need, "")),
                     mg.step_up_held(10, 11, 0, None, lows[-1] * M, (need + M, "")) is not None))

# A plan that ran at the low and is gone is charged once: its memory is added back to the low (12-16 14:13, 6338 MB against 7511).
check("planless: the plan's memory added back to each figure", (6000 * M, None, 3500 * M), mg.planless((4500 * M, None, 2000 * M), (1500 * M, 2)))
check("planless: not measured, as read", (4500 * M, None), mg.planless((4500 * M, None), None))
w = collections.deque()
mg.low_water(w, 0, mg.planless((4838 * M,), (1500 * M, 2)), 600)
check("planless: the low is the units' own", (6338 * M,), mg.low_water(w, 120, mg.planless((7000 * M,), (0, 0)), 600))

# A cut pool does not hold its step up to the lows of the bigger one (12-16 09:37, 13 -> 10 -> 6 units, a low of 6613 MB
# read among the 13 held 6 -> 8 for 12 minutes at a need of 6687-7145 MB).
check("pool shrank: a cut ceiling", True, mg.pool_shrank(13, 10))
check("pool shrank: units ended with the ceiling unchanged", True, mg.pool_shrank(6, 6, True))
check("pool shrank: a standing or raised ceiling keeps its lows", (False, False, False),
      (mg.pool_shrank(6, 6), mg.pool_shrank(6, 8), mg.pool_shrank(None, 6)))
w = collections.deque()
mg.low_water(w, 0, (6613 * M,), 600)
if mg.pool_shrank(13, 6):
    w.clear()
check("after a cut the low is this pool's own reading, not the bigger pool's",
      (8473 * M,), mg.low_water(w, 120, (8473 * M,), 600))

# Fallbacks: kind without history uses all kinds; record_peak keeps the last PEAK_KEEP.
check("unknown kind falls back to all kinds", 800 * M, mg.expected_peak("trove", peaks))
check("no history at all falls back to UNIT", mg.UNIT, mg.expected_peak("read", {}))
h = {}
for i in range(mg.PEAK_KEEP + 10):
    mg.record_peak("read", (i + 1) * M, h)
check("history keeps the last PEAK_KEEP", (mg.PEAK_KEEP, 11 * M), (len(h["read"]), h["read"][0]))
mg.record_peak("read", 0, h)
check("a zero peak is not recorded", mg.PEAK_KEEP, len(h["read"]))

# Finer kinds: a kind with KIND_MIN peaks uses its own; fewer, its pool's (first word); a small
# Listener page reader is not charged the Jumbo solution reads' peak.
fine = hist(**{"listener": [300 * M] * 5, "listener jumbo": [1400 * M] * 5})
check("fine kind with history uses its own peaks", 300 * M, mg.expected_peak("listener", fine))
check("fine kind with history uses its own peaks (jumbo)", 1400 * M, mg.expected_peak("listener jumbo", fine))
check("new fine kind falls back to its pool", 1400 * M, mg.expected_peak("listener tls", fine))
few = hist(**{"read times GaleTimes1935UKEnglish": [1100 * M], "read ft GaleFT1975UKEnglish": [600 * M] * 4})
check("fine kind under KIND_MIN uses its pool", 1100 * M, mg.expected_peak("read times GaleTimes1935UKEnglish", few))
check("small Listener pages at their steady size leave no growth: one new unit + the fall",
      850 * M + int(1900 * M * min(2.0, 6 / 5)), mg.up_reserve([("listener", 300 * M)] * 5, 1, fine, drops, fine)[0])

# The queue's own planning processes (the plan fork and its per-paper children, 1.5-2 GB resident each, mostly
# pages shared with the queue) start and end every few minutes and do not follow the unit ceiling. Their memory is
# added back to MemAvailable before the units' fall is measured (UNIT_DROPS), and charged once, at its measured
# size less what they hold now (12-14/15: 78% of 217 held step ups' reserve was the whole VM's fall, p95 4.2 GB,
# scaled by the pool's growth).
unit_drops = collections.deque((i * 10 * M for i in range(40)), maxlen=mg.DROP_KEEP)  # p95 = 380 MB
plan_sizes = collections.deque([1500 * M] * 20 + [2000 * M] * 20, maxlen=mg.DROP_KEEP)  # p95 = 2000 MB
unit_swing = int(380 * M * min(2.0, 22 / 20))
split = mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, 0)
res_split, parts_split = split
check("split: new + the units' own scaled fall + the planner's whole size when none runs",
      1000 * M + unit_swing + 2000 * M, res_split)
check("split: the fall part (what the room's memory.high check leaves out) holds both",
      unit_swing + 2000 * M, split.swing)
check("split: parts text names the units' fall and the planner", True,
      "p95 fall" in parts_split and "(the queue's other processes left out) + 2000 MB for the plan fork" in parts_split)
res_part, _ = mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, 1200 * M)
check("split: a plan running charges only what it can still take", 1000 * M + unit_swing + 800 * M, res_part)
res_big, _ = mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, 2500 * M)
check("split: a plan at or over its size charges nothing more", 1000 * M + unit_swing, res_big)
res_scaled, _ = mg.up_reserve([("read", 300 * M)] * 1, 3, peaks, drops, steady, unit_drops, plan_sizes, 0)
check("split: the unit count scales the units' fall, never the planner", 1500 * M + 380 * M * 2 + 2000 * M, res_scaled)
check("split: the units' fall alone is under the whole VM's at the same pool", True, unit_swing < swing)
old_rule = mg.up_reserve(grown, 2, peaks, drops, steady, collections.deque(), collections.deque(), 0)[0]
check("no units' falls measured: the whole VM's (the old rule)", res_old, old_rule)
check("units' falls under DROP_MIN: the whole VM's falls", res_old,
      mg.up_reserve(grown, 2, peaks, drops, steady, collections.deque(list(unit_drops)[:mg.DROP_MIN - 1]), plan_sizes, 0)[0])
check("planner readings under DROP_MIN: the whole VM's falls", res_old,
      mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, collections.deque(list(plan_sizes)[:mg.DROP_MIN - 1]), 0)[0])
check("what the planner holds now could not be measured: the whole VM's falls", res_old,
      mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, None)[0])
check("neither measured nor the whole VM's: the default fall", 1000 * M + int(mg.DROP_DEFAULT * min(2.0, 22 / 20)),
      mg.up_reserve(grown, 2, peaks, collections.deque(), steady, collections.deque(), plan_sizes, 0)[0])
mg.VM_UP_FIXED = True
check("CT_VM_UP_UNITS set: the old rule despite the split", mg.VM_UP_UNITS * mg.UNIT,
      mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, 0)[0])
mg.VM_UP_FIXED = False

# A plan fork starting (-2 GB of MemAvailable) in a window of probes, its memory added back: no fall for the units.
raw, units = [7000, 7000, 7000, 5000, 5000, 5000, 5000, 5000, 5000, 5000, 5000], [0, 0, 0, 2000, 2000, 2000, 2000, 2000, 2000, 2000, 2000]
seen_raw, got_raw, seen_net, got_net = collections.deque(), [], collections.deque(), []
for i, (a, held) in enumerate(zip(raw, units)):
    mg.note_avail(seen_raw, i * 120, a * M, 14, got_raw, 600)
    mg.note_avail(seen_net, i * 120, (a + held) * M, 14, got_net, 600)
check("a plan fork starting is a fall of the VM", True, max(got_raw) >= 2000 * M)
check("with its memory added back it is no fall of the units", [0] * len(got_net), got_net)
seen_net, got_net = collections.deque(), []
for i, (a, held) in enumerate(zip([7000, 7000, 7000, 5000, 5000, 5000, 5000, 5000, 5000, 5000, 5000], [2000] * 11)):
    mg.note_avail(seen_net, i * 120, (a + held) * M, 14, got_net, 600)
check("a fall of the units while the plan holds its memory still counts", 2000 * M, max(got_net))

# What the queue's other processes hold: `edition_queue.py run` command lines but this process's own, private pages only.
import tempfile
with tempfile.TemporaryDirectory() as proc:
    def fake(pid, argv, clean=None, dirty=None, smaps=True):
        os.makedirs(f"{proc}/{pid}")
        with open(f"{proc}/{pid}/cmdline", "wb") as f:
            f.write(b"\0".join(a.encode() for a in argv) + b"\0")
        if smaps:
            with open(f"{proc}/{pid}/smaps_rollup", "w") as f:
                f.write(f"Rss:  1500000 kB\nShared_Dirty:  900000 kB\nPrivate_Clean:  {clean} kB\nPrivate_Dirty:  {dirty} kB\n")
    q = ["/venv/bin/python3", "tools/edition_queue.py", "run", "--reread", "x"]
    fake(100, q, 0, 600_000)  # the queue itself
    fake(101, q, 0, 350_000)  # its plan fork keeps the command line
    fake(102, q, 4, 750_000)  # a per-paper child
    fake(103, ["timeout", "16200", "nice", "python3", "tools/edition_queue.py", "run"], 0, 100)
    fake(104, ["python3", "tools/edition_queue.py", "unit", "read", "galetls", "x"], 0, 500_000)  # a unit
    fake(105, ["python3", "tools/other.py", "run"], 0, 500_000)
    os.makedirs(f"{proc}/self")  # (not a pid)
    open(f"{proc}/version", "w").close()
    check("queue_pids: every python edition_queue.py run but its own, not the timeout around one", [101, 102], sorted(mg.queue_pids(proc, 100)))
    check("private_bytes: private clean + dirty, not resident", (4 + 750_000) * 1024, mg.private_bytes(102, proc))
    check("private_bytes: a process gone is nothing held", 0, mg.private_bytes(999, proc))
    check("queue_held: their private bytes and how many", ((350_000 + 4 + 750_000) * 1024, 2), mg.queue_held(proc, 100))
    fake(106, q, smaps=False)
    check("queue_held: one unreadable: not measured, not zero", None, mg.queue_held(proc, 100))
    check("no /proc: not measured", None, mg.queue_pids(proc + "/none"))
    p2 = []
    mg.record_planner(0, p2)
    mg.record_planner(900 * M, p2)
    check("record_planner keeps readings over zero", [900 * M], p2)

# CT_VM_UP_UNITS restores the old rule.
mg.VM_UP_FIXED = True
check("CT_VM_UP_UNITS set: old rule despite history", mg.VM_UP_UNITS * mg.UNIT,
      mg.up_reserve(grown, 2, peaks, drops, steady)[0])
mg.VM_UP_FIXED = False

# Peaks survive a restart: save, load into a fresh dict, equal; bad file = empty. Temp HOME only.
import tempfile
with tempfile.TemporaryDirectory() as home:
    os.environ["HOME"] = home
    check("peaks path under HOME", home, str(mg.peaks_path())[:len(home)])
    saved = hist(**{"listener": [300 * M, 310 * M], "read times X": [1100 * M] * 3})
    check("save ok", True, mg.save_peaks(peaks=saved))
    back = {}
    mg.load_peaks(peaks=back)
    check("reloaded peaks equal", {k: list(v) for k, v in saved.items()}, {k: list(v) for k, v in back.items()})
    check("loading into a private dict leaves saving off", False, mg._peaks_saving)
    mg.peaks_path().write_text("{not json")
    empty = {}
    mg.load_peaks(peaks=empty)
    check("bad file = empty", {}, empty)

    check("pool path under HOME", home, str(mg.pool_path())[:len(home)])
    check("pool save ok", True, mg.save_pool(drops=drops, steady=steady))
    d2, s2 = collections.deque(maxlen=mg.DROP_KEEP), {}
    mg.load_pool(drops=d2, steady=s2)
    check("reloaded falls and steady sizes equal", (list(drops), {k: list(v) for k, v in steady.items()}),
          (list(d2), {k: list(v) for k, v in s2.items()}))
    check("pool save ok with the units' falls and the planner's sizes", True,
          mg.save_pool(drops=drops, steady=steady, unit_drops=unit_drops, planner=plan_sizes))
    d4, s4, u4, p4 = collections.deque(), {}, collections.deque(), collections.deque()
    mg.load_pool(drops=d4, steady=s4, unit_drops=u4, planner=p4)
    check("reloaded: the whole VM's falls, the units' and the planner's sizes equal", (list(drops), list(unit_drops), list(plan_sizes)),
          (list(d4), list(u4), list(p4)))
    mg.pool_path().write_text('{"low_drops": [5, 6], "drops": [7], "steady": {}}')
    d5, u5, p5 = collections.deque(), collections.deque(), collections.deque()
    mg.load_pool(drops=d5, steady={}, unit_drops=u5, planner=p5)
    check("a pool saved before the units' falls: the whole VM's stand in, the units' and the planner's start empty",
          ([5, 6], [], []), (list(d5), list(u5), list(p5)))
    mg.save_pool(drops=drops, steady=steady)
    check("loading into private stores leaves saving off", False, mg._pool_saving)
    mg.pool_path().write_text("[1, 2")
    d3, s3 = collections.deque(), {}
    mg.load_pool(drops=d3, steady=s3)
    check("bad pool file = empty", ([], {}), (list(d3), s3))

# note_joint / JOINT_DROPS (12-17): the units' swing and the plan were two 95% figures added (2374 + 1498 MB charged at
# the 14:49 step up, against the whole VM's falls at p95 2415 MB). One figure measured together: the whole VM's low in
# the span after a probe under the planless low (the plan's memory added back) before it.
seen, past, got = collections.deque(), collections.deque(), []
# a plan starts after probe 0: the whole VM reads 6500 with the plan's 1500 in it, 8000 planless (7 probes of 120 s)
for i, (a, plan) in enumerate([(8000, 0)] + [(6500, 1500)] * 5 + [(8000, 0)] * 8):
    mg.note_joint(seen, i * 120, a * M, (a + plan) * M, 14, got, 600, past=past)
check("note_joint: the plan's start counts in full (8000 planless before, 6500 whole after): 1500 MB", 1500 * M, got[0])
check("note_joint: the planless figure is what the fall is taken from, so a window with the plan alive on both sides "
      "does not hide it", 1500 * M, max(got[:5]))
seen, past, got = collections.deque(), collections.deque(), []
for i in range(14):
    mg.note_joint(seen, i * 120, 7000 * M, 7000 * M, 14, got, 600, past=past)
check("note_joint: a standing pool with no plan falls by nothing", True, bool(got) and set(got) == {0})
seen, got = collections.deque(), []
for i, c in enumerate([14] * 3 + [16] * 3 + [14] * 8):
    mg.note_joint(seen, i * 120, 5000 * M, 5000 * M, c, got, 600)
check("note_joint: windows the ceiling moved in are left out (3 of 9 left)", 3, len(got))
seen, got = collections.deque(), []
mg.note_joint(seen, 0, None, 1, 14, got, 600)
mg.note_joint(seen, 0, 1, None, 14, got, 600)
check("note_joint: no reading (either) records nothing", ([], 0), (got, len(seen)))

joint = collections.deque((i * 30 * M for i in range(40)), maxlen=mg.DROP_KEEP)  # p95 = 1140 MB, over the units' 380
both = mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, 0, joint)
joint_q = mg._quantile(joint, mg.RESERVE_Q)
unit_q = mg._quantile(unit_drops, mg.RESERVE_Q)
want_swing = int(max(joint_q, unit_q) + unit_q * (min(2.0, 22 / 20) - 1))
check("joint: new + the one fall figure (scaled in its units' part only), no plan term",
      1000 * M + want_swing, both[0])
check("joint: the fall part is that figure", want_swing, both.swing)
check("joint: charged less than the units' p95 + the plan's p95 when the whole VM's fall is under their sum", True,
      both[0] < split[0])
check("joint: parts text says the plan fork is in the measured fall", True,
      "the plan fork and its children in it" in both[1] and "for the plan fork" not in both[1])
small = collections.deque((i * M for i in range(40)), maxlen=mg.DROP_KEEP)  # p95 = 37 MB, under the units' 380
low_joint = mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, 0, small)
check("joint: never under the units' own p95 (scaled as before, to the byte of float rounding)", True,
      abs(1000 * M + unit_swing - low_joint[0]) < 16)
few = collections.deque(list(joint)[:mg.DROP_MIN - 1], maxlen=mg.DROP_KEEP)
check("joint: fewer than DROP_MIN measured -> the units' fall and the plan's whole size as before", split[0],
      mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, 0, few)[0])
check("joint: not measured (held_now None) -> no joint either, the whole VM's falls as before",
      mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, None)[0],
      mg.up_reserve(grown, 2, peaks, drops, steady, unit_drops, plan_sizes, None, joint)[0])
# the 12-17 14:49:59 line: 2 new x 664 MB + 284 young + 2374 MB p95 + 1498 MB plan = 5485 MB, at 11 running
# (unit p95 2008 MB x 13/11); the whole VM's own p95 then (low_drops 2415 MB) put at the same scale:
logged_unit, logged_joint = 2008 * M, 2415 * M
old_total = 2 * 664 * M + 284 * M + int(logged_unit * 13 / 11) + 1498 * M
new_total = 2 * 664 * M + 284 * M + int(max(logged_joint, logged_unit) + logged_unit * (13 / 11 - 1))
check("logged 12-17 14:49 numbers: the joint figure is under the two added (by 1.0 GB or more)", True,
      old_total - new_total >= 1000 * M)

# The room's OOM kills (oom_after / room_oom_kills): a rise steps the ceiling down one from where it stood and holds step-ups.
check("oom: first reading (nothing seen) changes nothing", (15, None, 0), mg.oom_after(15, 15, 8, None, 3, 100, None))
check("oom: counter unchanged changes nothing", (15, 7, 0), mg.oom_after(15, 15, 8, 2, 2, 100, 7))
check("oom: unreadable counter changes nothing", (15, 7, 0), mg.oom_after(15, 15, 8, 2, None, 100, 7))
check("oom: two kills -> one unit down, cool-down SWAP_COOL from now", (14, 100 + mg.SWAP_COOL, 2), mg.oom_after(15, 15, 8, 0, 2, 100, None))
check("oom: a step up in the same probe is cut back to cur - 1", (14, 100 + mg.SWAP_COOL, 1), mg.oom_after(15, 17, 8, 4, 5, 100, None))
check("oom: a deeper step down already taken is kept", (12, 100 + mg.SWAP_COOL, 1), mg.oom_after(15, 12, 8, 4, 5, 100, None))
check("oom: never under lo", (8, 100 + mg.SWAP_COOL, 1), mg.oom_after(8, 8, 8, 4, 5, 100, None))
with tempfile.TemporaryDirectory() as root:
    os.makedirs(f"{root}/rooms/r1")
    with open(f"{root}/proc_cgroup", "w") as f: f.write("0::/rooms/r1\n")
    with open(f"{root}/rooms/r1/memory.events", "w") as f: f.write("low 0\nhigh 5\nmax 2\noom 3\noom_kill 2\n")
    check("room_oom_kills: reads oom_kill of the cgroup /proc/self/cgroup names", 2, mg.room_oom_kills(root, f"{root}/proc_cgroup"))
    check("room_oom_kills: no memory.events -> None", None, mg.room_oom_kills(f"{root}/rooms", f"{root}/proc_cgroup"))

sys.exit(1 if failed else 0)
