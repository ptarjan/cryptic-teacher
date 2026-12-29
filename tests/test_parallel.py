#!/usr/bin/env python3
# Does tools/parallel.py size its pool to the box? CT_JOBS wins; a process at
# nice 0 (the deploy's build) takes every core; a niced one (the daily units,
# the corpus job) takes only the cores the load leaves idle, down to one, and
# pmap then runs serially with no fork; and pmap's results are the serial
# loop's either way.
#
#     python3 tests/test_parallel.py
import gc
import os
import subprocess
import sys
import time

import _path  # puts tools/ on sys.path
os.environ.pop("CT_JOBS", None)

import parallel as par
from _check import silent_noted_want_got as check, fails

cores = os.cpu_count() or 1
niced = os.nice(0) > 0
par.LOAD_READER = lambda: 0.0
check("an idle box: every core, niced or not", cores, par.workers())
par.LOAD_READER = lambda: 1e6
check("a loaded box: every core at nice 0, one when niced", 1 if niced else cores, par.workers())
os.environ["CT_JOBS"] = "3"
check("CT_JOBS wins over the load", 3, par.workers())
del os.environ["CT_JOBS"]

if os.fork() == 0:  # the niced half, in a child so this process keeps its niceness
    os.nice(19)
    par.LOAD_READER = lambda: max(0, cores - 2) + 0.5
    want = max(1, cores - max(0, cores - 2) - 1)
    got = par.workers()
    par.LOAD_READER = lambda: 1e6
    serial = par.pmap(abs, range(-300, 0), chunksize=4)
    os._exit(0 if got == want and serial == [abs(x) for x in range(-300, 0)] else 1)
_, status = os.wait()
check("niced: the idle cores (load rounded up), and a serial pmap's results", 0, os.waitstatus_to_exitcode(status))
check("pmap matches the serial loop", [x * x for x in range(500)], par.pmap(abs, [x * x for x in range(500)], chunksize=8))


# aside(): the answer of a process of its own, and what it raised; a caller waiting on one that was killed is told.
os.environ["CT_JOBS"] = "2"
wait = par.aside(lambda n: (os.getpid(), list(range(n))), 200000)
pid, out = wait()
check("aside runs beside the caller and gives the whole answer", (True, 200000), (pid != os.getpid(), len(out)))


def refuse():
    raise SystemExit("no paper may be named")


for name, fn, want in (("a refusal", refuse, "SystemExit no paper may be named"),
                       ("a death", lambda: os._exit(9), "RuntimeError <lambda> ended with no answer (exit 9)")):
    wait = par.aside(fn)
    try:
        got = wait()
    except BaseException as err:
        got = f"{type(err).__name__} {err}"
    check(f"aside passes on {name}", want, got)

# pmap(): one item refused, or its worker killed, ends the map with word of it, not a wait for the rest.
def one_bad(x):
    if x == 1:
        raise SystemExit("page 1 names one paper")
    time.sleep(0 if x < 8 else 60)


def one_killed(x):
    if x == 1:
        os._exit(9)


for name, fn, want in (("a refusal", one_bad, "SystemExit page 1 names one paper"),
                       ("a worker's death", one_killed, "RuntimeError a worker of one_killed died (exit 9)")):
    began = time.monotonic()
    try:
        got = par.pmap(fn, range(16), chunksize=4)
    except BaseException as err:
        got = f"{type(err).__name__} {err}"
    check(f"pmap passes on {name}, at once", (want, True), (got, time.monotonic() - began < 30))

# The page build itself: refused while a part of it is being made beside it, whose long answer is never read.
REFUSED = f"""
import sys
sys.path[:0] = {sys.path!r}
import build_seo_pages, page_build
page_build.puzzles = lambda: []
page_build.pages_of_index = lambda stubs, check: "x" * 10_000_000
def refuse():
    raise SystemExit("index.html names one paper")
page_build.page_cache.load = refuse
sys.argv = ["build_seo_pages.py"]
build_seo_pages.main()
"""
try:
    ran = subprocess.run([sys.executable, "-c", REFUSED], capture_output=True, text=True, timeout=120)
    got = ran.returncode, ran.stderr.strip().splitlines()[-1]
except subprocess.TimeoutExpired:
    got = "still running"
check("a page build that refuses ends, saying why", (1, "index.html names one paper"), got)

os.environ["CT_JOBS"] = "1"
check("one core: aside runs in this process", os.getpid(), par.aside(os.getpid)())
gc.disable()  # as index_build.reindex runs: a serial map must still free its garbage
check("one core: the collector is on while items are made", [True] * 3, par.pmap(lambda x: gc.isenabled(), range(3)))
check("and off again after, as the caller had it", False, gc.isenabled())
gc.enable()
del os.environ["CT_JOBS"]

if fails:
    print("\n".join("FAIL: " + f for f in fails))
    raise SystemExit(1)
print("parallel: ok")
