#!/usr/bin/env python3
# Do the plan's stage timers (tools/plan_stages.py) leave every answer as it was, count each outermost call once, say nothing
# of a quick plan, and put every function back?
#
#     python3 tests/test_plan_stages.py
#
# A fake module and a fake clock; nothing outside this process is touched.
import functools
import os
import sys
import types
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path

import plan_stages

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")


ticks = [0.0]


def clock():
    return ticks[0]


def make():
    mod = types.ModuleType("fake_fa")

    def inner(x, scale=1):
        ticks[0] += 2.0 * scale
        return x + 1

    def outer(x, **kw):
        ticks[0] += 1.0
        return mod.inner(x, **kw) * 2

    def fact(n):
        ticks[0] += 1.0
        return 1 if n < 2 else n * mod.fact(n - 1)

    @functools.lru_cache(maxsize=None)
    def cached(x):
        ticks[0] += 100.0
        return x

    mod.inner, mod.outer, mod.fact, mod.cached, mod.NOT_A_FUNCTION = inner, outer, fact, cached, 7
    return mod, (inner, outer, fact, cached)


os.environ.pop("CT_PLAN_STAGES", None)
mod, (inner, outer, fact, cached) = make()
st = plan_stages.Stages(clock=clock)
st.install(mod, ("inner", "outer", "fact", "cached", "NOT_A_FUNCTION", "missing"))
check("a plain function is rebound, a cached one, a constant and a missing name are left", (False, True, True, False, True),
      (mod.inner is inner, mod.cached is cached, mod.NOT_A_FUNCTION == 7, mod.outer is outer, not hasattr(mod, "missing")))
check("answers and keyword arguments pass through", (8, 6), (mod.outer(3, scale=3), mod.fact(3)))
check("the outer call took 7 s with its inner one's 6 s inside (the stages overlap)", (7.0, 6.0), (st.secs["outer"], st.secs["inner"]))
check("a recursive stage is counted once for its outermost call (3 s) and by every call", (3.0, 3), (st.secs["fact"], st.calls["fact"]))
check("a quick plan says nothing", "", st.line("p", 5.0))
line = st.line("p", 90.0)
check("a slow one names its paper, its total and the stages that took a second or more, the largest first",
      True, line.startswith("plan stages p: 90s; outer 7s x1, inner 6s x1, fact 3s x3"))
st.stop()
check("stop puts every function back", (True, True, True), (mod.inner is inner, mod.outer is outer, mod.fact is fact))
st.stop()
check("... and again does nothing", True, mod.outer is outer)

# A module that wraps the same function twice is wrapped once.
mod2, _ = make()
st2 = plan_stages.Stages(clock=clock)
st2.install(mod2, ("inner",))
first = mod2.inner
st2.install(mod2, ("inner",))
check("a function already timed is not wrapped again", True, mod2.inner is first)

# start(): off by the switch, and a module of the wrong shape is no crash
fake_fa = types.ModuleType("fake_fa2")
fake_fa.fix_reasons = types.ModuleType("fake_reasons")
fake_fa.fix_reasons.due = lambda row: None
got = plan_stages.start(fake_fa)
check("start wraps fa's stages that exist and the registry's due", (True, True), (got is not None, getattr(fake_fa.fix_reasons.due, "stage_timed", False)))
got.stop()
os.environ["CT_PLAN_STAGES"] = "0"
check("CT_PLAN_STAGES=0 starts nothing", None, plan_stages.start(fake_fa))
os.environ.pop("CT_PLAN_STAGES")
check("a module without a registry is no crash: nothing is left wrapped", None, plan_stages.start(types.ModuleType("bare")))

print("test_plan_stages: " + ("failed" if fails else "all passed"))
sys.exit(1 if fails else 0)
