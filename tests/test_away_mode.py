#!/usr/bin/env python3
# Away mode of the unit ceiling (tools/mem_gate.py): is the owner at the desktop (seconds since the last input
# plus desktop_busy's verdict), does ceiling_step use the small Windows reserve while he is away (and stay
# exactly as it was when not), and does his return set the normal ceiling at once and name the units to end?
#
#     python3 tests/test_away_mode.py
#
# Fake data only: ssh and the desktop probe are replaced, nothing is run or written outside a temp dir.
import collections
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
for k in [k for k in os.environ if k.startswith("CT_AWAY") or k in ("CT_SEVERE_FREE", "CT_CEILING_DROP_BELOW")]:
    del os.environ[k]
tmp = tempfile.mkdtemp()
os.environ["CT_UNIT_CEILING_FILE"] = os.path.join(tmp, "unit_ceiling")
import mem_gate as mg
from _check import want_got_colon as check, fails

# --- the idle reading
NOW = 1796552312


def idle(minutes, at=None):
    return f"{int(mg.time.time() if at is None else at)} {minutes * 60 + 5}\r\n"


check("idle: whole minutes", (0, 15), (mg.desktop_idle_minutes(idle(0, NOW), NOW), mg.desktop_idle_minutes(idle(15, NOW), NOW)))
check("idle: 120 s old is read, 121 is unknown", (15, None),
      (mg.desktop_idle_minutes(idle(15, NOW), NOW + 120), mg.desktop_idle_minutes(idle(15, NOW), NOW + 121)))
check("idle: a stamp far ahead is unknown", None, mg.desktop_idle_minutes(idle(15, NOW), NOW - 500))
check("idle: empty, None, half a line and an error are unknown", (None,) * 4,
      tuple(mg.desktop_idle_minutes(t, NOW) for t in ("", None, f"{NOW}", "The system cannot find the file specified.")))
check("idle: the game guard's flag is someone there", (0, 0),
      (mg.desktop_idle_minutes(f"{NOW} 7395 guard\r\n", NOW), mg.desktop_idle_minutes("guard", NOW)))
check("idle: the command's mark is the parser's", 2, mg.IDLE_CMD.count("echo  " + mg.GUARD_MARK + ")"))

# --- away: idle long enough and nothing busy; an unknown reading is not away
check("is_away: default limit is 10 min", 10, mg.AWAY_IDLE_MIN)
check("is_away: 9 not, 10 yes", (False, True), (mg.is_away(9, None), mg.is_away(10, None)))
check("is_away: a game, video, pending game or 3D load is not away", False, mg.is_away(120, "game: playing Wow"))
check("is_away: unknown idle is not away", False, mg.is_away(None, None))
check("is_away: the desktop not answering is not away", False, mg.is_away(120, "desktop: not answering since 21:00"))
check("is_away: own limit", (True, False), (mg.is_away(3, None, 3), mg.is_away(2, None, 3)))

# --- ceiling_step: away=False is the rule as it was; away uses the small reserve
check("step: away=False is the default", True,
      all(mg.ceiling_step(c, f, 50, away=False) == mg.ceiling_step(c, f, 50)
          for c in (8, 12, 20, 32) for f in (None, 300, 900, 1500, 2500, 4600, 9000)))
check("step normal: 1500 steps down, 2500 holds, 4600 steps up", (18, 20, 22),
      (mg.ceiling_step(20, 1500, 50), mg.ceiling_step(20, 2500, 50), mg.ceiling_step(20, 4600, 50)))
check("step away: 1500 and 2500 are roomy (hold, up), 900 steps down", (20, 22, 18),
      (mg.ceiling_step(20, 1500, 50, away=True), mg.ceiling_step(20, 2500, 50, away=True), mg.ceiling_step(20, 900, 50, away=True)))
check("step away: halves only under half the severe line; the normal severe line is 1000", (10, 18, 10, 20),
      (mg.ceiling_step(20, 400, 50, away=True), mg.ceiling_step(20, 900, 50, away=True),
       mg.ceiling_step(20, 900, 50), mg.ceiling_step(20, 1000, 50, away=True)))
check("step away: the other rules stand (cpu, swap, faults, idle queue)", (18, 18, 18, 20, 20),
      (mg.ceiling_step(20, 9000, 95, away=True), mg.ceiling_step(20, 9000, 10, swap_mb=mg.SWAP_DOWN_MB + 1, away=True),
       mg.ceiling_step(20, 1500, 10, faults=mg.FAULTS_DOWN + 1, away=True),
       mg.ceiling_step(20, 9000, 10, running=3, away=True), mg.ceiling_step(20, 9000, 10, swap_mb=mg.SWAP_HOLD_MB + 1, away=True)))
check("step away: a low pre-drop reading (low_mb) counts", 18, mg.ceiling_step(20, 9000, 10, low_mb=900, away=True))
check("step away: unknown RAM leaves it", 20, mg.ceiling_step(20, None, 10, away=True))
check("drop line: 4800 normal, 2300 away", (4800, 2300), (mg.drop_below_mb(False), mg.drop_below_mb(True)))
check("away lines: down is SEVERE_FREE_MB", (mg.SEVERE_FREE_MB, 2000), (mg.AWAY_DOWN_FREE_MB, mg.AWAY_UP_FREE_MB))

# --- return: the normal ceiling at once, the units that do not fit ended
check("return: roomy Windows ends none and keeps the ceiling", (30, 0), mg.return_plan(5000, 30, 30, 600))
check("return: 1200 free, 20 running at ~600 MB: 2 units over the 2000 MB line", (18, 2), mg.return_plan(1200, 20, 30, 600))
check("return: 200 free ends 3 and the ceiling is the 17 that fit", (17, 3), mg.return_plan(200, 20, 30, 600))
check("return: the ceiling never goes under lo, the ending does", (12, 10), mg.return_plan(-4000, 20, 30, 600, lo=12))
check("return: a part-idle queue gets the ceiling the room holds (6 running + 1 spare)", (8, 0), mg.return_plan(2600, 6, 12, 600))
check("return: no Windows figure changes nothing", (30, 0), mg.return_plan(None, 20, 30, 600))
check("return: running unknown ends none, the ceiling follows the room", (28, 0), mg.return_plan(800, None, 30, 600))
check("return: ending is never more than is running", 3, mg.return_plan(-90000, 3, 30, 600)[1])
check("newest: the n newest by start", [7, 4], mg.newest_units([(3, 10.0), (4, 30.0), (7, 50.0), (9, 20.0)], 2))
check("newest: none asked, none given", [], mg.newest_units([(3, 10.0)], 0))

# --- the controller's state: away, a blip, back; the return writes the ceiling and asks for the ends
idle_out = [idle(15)]
busy_why = [None]
mg._win_idle = lambda host: idle_out[0]
mg._desktop_busy_why = lambda host: busy_why[0]
free = [1200]
mg._win_free = lambda host: free[0]
mg.RETURN_WAIT = 0
ctl = mg.CeilingController("micro@h", None, "")
ctl.running = 20
check("ctl: idle 15, nothing busy: away, one line", (True, False), ctl._check_away())
check("ctl: the away line says why", True, any(l.startswith("owner away (15 min idle") for l in ctl.lines))
ctl.lines = []
idle_out[0] = ""
check("ctl: one unreadable probe while away holds", (True, False), ctl._check_away())
check("ctl: two in a row count as back", (False, True), ctl._check_away())
check("ctl: back says the desktop did not answer", "no answer from the desktop", ctl.back)
idle_out[0] = idle(15)
check("ctl: away again", (True, False), ctl._check_away())
idle_out[0] = idle(0)
check("ctl: input is back at once", (False, True), ctl._check_away())
check("ctl: back says input", "keyboard or mouse used", ctl.back)
idle_out[0] = idle(15)
ctl._check_away()
busy_why[0] = "game: starting (D:\\llm\\game-pending)"
check("ctl: a pending game is back", (False, True), ctl._check_away())
check("ctl: back says the game", "game: starting (D:\\llm\\game-pending)", ctl.back)
busy_why[0] = None
idle_out[0] = idle(0)
check("ctl: not away stays not away, no return", (False, False), ctl._check_away())

with open(os.environ["CT_UNIT_CEILING_FILE"], "w") as f:
    f.write("30\n")
ctl.back = "keyboard or mouse used"
ctl.running = 20
ctl._return()
lines = ctl.lines
check("ctl return: ceiling written at once", "18", open(os.environ["CT_UNIT_CEILING_FILE"]).read().split()[0])
check("ctl return: the lines say the ceiling and the ends", True,
      any("ceiling 30 -> 18 at once" in l for l in lines))
n, why = ctl.take_ends()
check("ctl return: the queue is asked to end 2 (round 1; the stub's free stays low, so round 2 asks again)", True, n >= 2)
check("ctl: the ends are taken once", (0, ""), ctl.take_ends())

# --- the step reads Windows free after the cache drop has settled: a dip the drop cures cuts nothing, one it does not cure does
mg.AWAY_ON = False
mg._win_faults = lambda host: 10
mg.queue_held = lambda *a, **k: None
mg.room_caps = lambda *a, **k: None
mg.vm_available = lambda: 9000 << 20
mg.DROP_SETTLE = 0
reads = []
mg._win_free = lambda host: reads.pop(0) if reads else None
ceiling_path = os.environ["CT_UNIT_CEILING_FILE"]


def one_probe(before, after, ceiling=11):
    with open(ceiling_path, "w") as f:
        f.write(f"{ceiling}\n")
    reads[:] = [before, after]
    c = mg.CeilingController("micro@h", None, "true")
    c.running = ceiling
    c._run()
    return int(open(ceiling_path).read().split()[0]), c.lines


got, lines = one_probe(789, 2354)
check("settled: 789 MB before the drop, 2354 after: no cut", 11, got)
check("settled: the drop is still logged with both readings", True, any("789 MB -> dropped cache -> 2354 MB" in l for l in lines))
check("settled: a drop that does not cure (789 -> 1500, under the 2000 line) cuts 2", 9, one_probe(789, 1500)[0])
check("settled: a drop that leaves it under the severe line (789 -> 900) halves toward lo", 8, one_probe(789, 900)[0])
check("settled: 1500 before, 3000 after, the old rule's pre-drop line was 2000: no cut", 11, one_probe(1500, 3000)[0])
check("settled: a drop whose second reading fails leaves the first reading to decide (severe)", 8, one_probe(789, None)[0])

# --- Windows CPU is one short sample: the cut at 90 is made on the mean of the last DROP_SPAN seconds' probes
w = collections.deque()
check("cpu mean: the first reading stands alone", 98, mg.window_mean(w, 0.0, 98))
check("cpu mean: later probes average in", (79, 66), (mg.window_mean(w, 120.0, 60), mg.window_mean(w, 240.0, 40)))
check("cpu mean: readings older than the span leave", 50, mg.window_mean(w, 240.0 + mg.DROP_SPAN + 1, 50))
check("cpu mean: an unread probe is unknown, not the mean", None, mg.window_mean(w, 1e6, None))
cpu_reads = []
mg._win_cpu = lambda url: cpu_reads.pop(0) if cpu_reads else None
idle_share = [0]
real_share, mg.idle_class_share = mg.idle_class_share, lambda: idle_share[0]
reads[:] = []


def cpu_probes(values, ceiling=11):
    """The ceiling after one controller probes with Windows free 3000 MB (no drop) and each CPU reading in turn."""
    with open(ceiling_path, "w") as f:
        f.write(f"{ceiling}\n")
    c = mg.CeilingController("micro@h", "http://m", "")
    c.running = ceiling
    for v in values:
        cpu_reads.append(v)
        reads[:] = [3000]
        c._run()
        c.last = None
    return int(open(ceiling_path).read().split()[0])


check("cpu: one 98% reading on its own holds, not cuts", 11, cpu_probes([98]))
check("cpu: one 98% among four 50s does not", 11, cpu_probes([50, 50, 50, 50, 98]))
c = mg.CeilingController("micro@h", "http://m", "")
c.running = 11
with open(ceiling_path, "w") as f:
    f.write("11\n")
for v in (50, 50, 50, 50):
    cpu_reads.append(v)
    reads[:] = [3000]
    c._run()
with open(ceiling_path, "w") as f:
    f.write("13\n")
cpu_reads.append(98)
reads[:] = [3000]
c._run()
check("cpu: readings from before the ceiling moved do not average in, and one 98% after it holds", 13, int(open(ceiling_path).read().split()[0]))
check("cpu: a sustained 95% cuts on the second probe", 9, cpu_probes([95, 95, 95], ceiling=11))


# --- CPU used by idle-class processes does not count against a step up; memory and the step down are unchanged
def up(cpu, idle_cpu, free_mb=9000, **k):
    return mg.ceiling_step(8, free_mb, cpu, 6, 24, 98, 92, idle_cpu=idle_cpu, **k)


check("idle class: 96% of which 16% is idle-class steps up; with none it holds", (10, 8), (up(96, 16), up(96, 0)))
check("idle class: the rest still over the line holds", 8, up(96, 3))
check("idle class: unknown CPU still counts as busy", 8, up(None, 50))
check("idle class: short memory, faults or swap hold or cut all the same", (6, 8, 8),
      (up(96, 16, free_mb=1500), up(96, 16, faults=mg.FAULTS_HOLD + 1), up(96, 16, swap_mb=mg.SWAP_HOLD_MB + 1)))
check("idle class: the step down judges the whole figure", 6, up(99, 50))
check("idle share: ticks of the processes in both readings, over the processors and the time", 25.0,
      mg.idle_class_percent({(1, 5): 100, (2, 6): 40, (3, 7): 9}, {(1, 5): 600, (2, 6): 540, (4, 8): 999}, 10, 4, 100))
with tempfile.TemporaryDirectory() as proc:
    for pid, policy in ((11, 5), (12, 0)):
        os.makedirs(f"{proc}/{pid}")
        stat = ["0"] * 50
        stat[11], stat[12], stat[19], stat[38] = "70", "30", "1234", str(policy)
        with open(f"{proc}/{pid}/stat", "w") as f:
            f.write(f"{pid} (a b) c) " + " ".join(stat) + "\n")
    check("idle ticks: only the SCHED_IDLE process, user + system", {(11, 1234): 100}, mg.idle_class_ticks(proc))


def controller_up(cpu, share):
    """The ceiling after one probe from 8 with Windows roomy, `cpu` busy and `share` of it idle-class."""
    with open(ceiling_path, "w") as f:
        f.write("8\n")
    c = mg.CeilingController("micro@h", "http://m", "")
    c.running = 8
    idle_share[0] = share
    cpu_reads.append(cpu)
    reads[:] = [9000]
    c._run()
    return int(open(ceiling_path).read().split()[0]), c.lines


os.environ.update(CT_CEILING_LO="6", CT_CEILING_CPU_HI="98", CT_CEILING_CPU_LO="92")
got, lines = controller_up(96, 16.4)
check("ctl: idle-class work lets the step up through, and the line says how much", (10, True),
      (got, any("cpu 96% (16% idle class)" in l for l in lines)))
check("ctl: the same reading with no idle-class work holds", 8, controller_up(96, 0)[0])
if hasattr(os, "SCHED_IDLE"):
    check("idle share: a short live reading is a percentage", True, 0 <= real_share(0.05) <= 100)

sys.exit(1 if fails else 0)
