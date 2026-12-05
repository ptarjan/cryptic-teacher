#!/usr/bin/env python3
# Away mode of the unit ceiling (tools/mem_gate.py): is the owner at the desktop (quser's console idle time
# plus desktop_busy's verdict), does ceiling_step use the small Windows reserve while he is away (and stay
# exactly as it was when not), and does his return set the normal ceiling at once and name the units to end?
#
#     python3 tests/test_away_mode.py
#
# Fake data only: ssh and the desktop probe are replaced, nothing is run or written outside a temp dir.
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
for k in [k for k in os.environ if k.startswith("CT_AWAY") or k in ("CT_SEVERE_FREE", "CT_CEILING_DROP_BELOW")]:
    del os.environ[k]
tmp = tempfile.mkdtemp()
os.environ["CT_UNIT_CEILING_FILE"] = os.path.join(tmp, "unit_ceiling")
import mem_gate as mg

failed = 0


def check(name, want, got):
    global failed
    if want != got:
        failed += 1
        print(f"FAIL {name}: want {want!r}, got {got!r}")
    else:
        print(f"ok   {name}")


# --- the idle time column
check("idle: none and . are 0", (0, 0), (mg.idle_minutes("none"), mg.idle_minutes(".")))
check("idle: minutes, h:mm, d+hh:mm", (5, 65, 2 * 1440 + 180), (mg.idle_minutes("5"), mg.idle_minutes("1:05"), mg.idle_minutes("2+03:00")))
check("idle: junk is None", (None, None, None, None), (mg.idle_minutes(""), mg.idle_minutes(None), mg.idle_minutes("abc"), mg.idle_minutes("2+05")))

HEAD = " USERNAME              SESSIONNAME        ID  STATE   IDLE TIME  LOGON TIME\n"


def quser(idle, state="Active", name="console", mark=">"):
    return HEAD + f"{mark}micro                 {name:<18} 1  {state:<6} {idle:>9}  12/5/2026 9:00 AM\n"


check("quser: active within the minute", 0, mg.console_idle_minutes(quser("none")))
check("quser: 5 min", 5, mg.console_idle_minutes(quser("5")))
check("quser: 1:05", 65, mg.console_idle_minutes(quser("1:05")))
check("quser: 2+03:00", 3060, mg.console_idle_minutes(quser("2+03:00")))
check("quser: unmarked line (another session asks)", 7, mg.console_idle_minutes(quser("7", mark=" ")))
check("quser: a disconnected console is unknown", None, mg.console_idle_minutes(quser("12", state="Disc")))
check("quser: an rdp session is not the console", None, mg.console_idle_minutes(quser("30", name="rdp-tcp#4")))
check("quser: console among others", 20,
      mg.console_idle_minutes(quser("none", name="rdp-tcp#4") + "".join(quser("20").splitlines(True)[1:])))
check("quser: empty, None and an error are unknown", (None, None, None),
      (mg.console_idle_minutes(""), mg.console_idle_minutes(None), mg.console_idle_minutes("No User exists for *\n")))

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
       mg.ceiling_step(20, 9000, 10, faults=mg.FAULTS_DOWN + 1, away=True),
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
quser_out = [quser("15")]
busy_why = [None]
mg._win_quser = lambda host: quser_out[0]
mg._desktop_busy_why = lambda host: busy_why[0]
free = [1200]
mg._win_free = lambda host: free[0]
mg.RETURN_WAIT = 0
ctl = mg.CeilingController("micro@h", None, "")
ctl.running = 20
check("ctl: idle 15, nothing busy: away, one line", (True, False), ctl._check_away())
check("ctl: the away line says why", True, any(l.startswith("owner away (15 min idle") for l in ctl.lines))
ctl.lines = []
quser_out[0] = ""
check("ctl: one unreadable probe while away holds", (True, False), ctl._check_away())
check("ctl: two in a row count as back", (False, True), ctl._check_away())
check("ctl: back says the desktop did not answer", "no answer from the desktop", ctl.back)
quser_out[0] = quser("15")
check("ctl: away again", (True, False), ctl._check_away())
quser_out[0] = quser("none")
check("ctl: input is back at once", (False, True), ctl._check_away())
check("ctl: back says input", "keyboard or mouse used", ctl.back)
quser_out[0] = quser("15")
ctl._check_away()
busy_why[0] = "game: starting (D:\\llm\\game-pending)"
check("ctl: a pending game is back", (False, True), ctl._check_away())
check("ctl: back says the game", "game: starting (D:\\llm\\game-pending)", ctl.back)
busy_why[0] = None
quser_out[0] = quser("none")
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

sys.exit(1 if failed else 0)
