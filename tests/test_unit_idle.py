#!/usr/bin/env python3
# Does unit_queue.why_run let the books and daily ticks skip their worktree
# setup only when the tick would start nothing: a SELF_PLANNING queue (books)
# with nothing due, or any queue while the memory or CPU gate holds every unit
# back; never a queue whose shell plans the tick (daily) past the gates; and a
# full tick at least every FULL_EVERY?
#
#     python3 tests/test_unit_idle.py
#
# A fake queue and state in a temp dir; no network.
import os
import shutil
import subprocess
import sys
import types
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
tmp = Path(tempfile.mkdtemp())
try:
    (tmp / "q").mkdir()
    (tmp / "q" / "fake_idle_units.py").write_text('''\
from unit_queue import Unit
LIMITS = {}
LOG = "fake.log"
SELF_PLANNING = True
DUE = []
def plan(ledger, now):
    return [Unit(key=k, argv=["true"], timeout=5, every=3600) for k in DUE]
''')
    (tmp / "q" / "fake_shell_units.py").write_text('''\
from unit_queue import Unit
LIMITS = {}
LOG = "fake.log"
def plan(ledger, now):
    return [Unit(key="x", argv=["true"], timeout=5)]
''')
    os.environ["UNIT_QUEUE_STATE"] = str(tmp / "state")
    os.environ["UNIT_QUEUE_PATH"] = str(tmp / "q")
    sys.path[:0] = [str(tmp / "q"), str(REPO / "tools")]

    import unit_queue as u
    import fake_idle_units as fi

    fails = 0

    def check(what, want, got):
        global fails
        print(("ok   " if want == got else "FAIL ") + what
              + ("" if want == got else f": expected {want!r}, got {got!r}"))
        fails += want != got

    u.QUEUES.update(idle="fake_idle_units", shell="fake_shell_units")
    u.STATE.mkdir(parents=True, exist_ok=True)
    u.MEM_READER = lambda: None            # memory unknown: room
    u.LOAD_READER = lambda: 0.0
    now = 1_000_000_000.0

    def stamp(q, ago):
        p = u.STATE / f"{q}.full_tick"
        p.write_text("")
        os.utime(p, (now - ago, now - ago))

    check("no full tick yet: run", "no full tick yet", u.why_run("idle", now))
    stamp("idle", 60)
    check("nothing due: skip", None, u.why_run("idle", now))
    fi.DUE[:] = ["read:x"]
    check("a unit due: run", "read:x is due", u.why_run("idle", now))
    fi.DUE[:] = []
    stamp("idle", u.FULL_EVERY)
    check("full tick an hour old: run", f"no full tick in {u.FULL_EVERY}s", u.why_run("idle", now))
    stamp("idle", 60)
    u.LOAD_READER = lambda: 1e6
    fi.DUE[:] = ["read:x"]
    check("host over its CPU gate, a unit due: skip (tick would start nothing)", None, u.why_run("idle", now))
    u.LOAD_READER = lambda: 0.0
    u.MEM_READER = lambda: 0
    check("host out of memory, a unit due: skip", None, u.why_run("idle", now))
    u.MEM_READER = lambda: None
    stamp("shell", 60)
    check("shell-planned queue, gates open: run", "its tick plans in the shell", u.why_run("shell", now))
    u.LOAD_READER = lambda: 1e6
    check("shell-planned queue, over the CPU gate: skip", None, u.why_run("shell", now))
    u.LOAD_READER = lambda: 0.0
    fi.DUE[:] = []
    (u.STATE / "idle.full_tick").touch()
    check("idle() says 0 to skip", 0, u.idle("idle"))
    (u.STATE / "shell.full_tick").unlink()
    check("idle() says 1 to run", 1, u.idle("shell"))
    check("idle() stamped the full tick", True, (u.STATE / "shell.full_tick").exists())
    import book_units
    check("books plan from the ledger and book_queue alone", True, book_units.SELF_PLANNING)
    book_units.listed = lambda *_: (0, ["mended", "read"])
    book_units.book_mends.since = lambda b: "2030-01-01T00:00:00+00:00" if b == "mended" else ""
    _read = types.SimpleNamespace(last_start={f"read:{b}": {"at": 1893000000.0} for b in ("mended", "read")})
    check("a book mended since its last read is due at once, one read since waits its day", [0, None],
          [x.every for x in book_units.plan(_read, now)])
    if fails:
        sys.exit(1)
finally:
    shutil.rmtree(tmp, ignore_errors=True)



def tick(script, idle_rc):
    """(rc, what ran) of one tick of tools/<script> in a scratch tree where unit_queue.py's `idle` exits `idle_rc`; the
    worktree's setup is a stub that notes it was reached and ends the run with 7."""
    with tempfile.TemporaryDirectory() as tmp:
        tools, bin_, ran = Path(tmp, "tools"), Path(tmp, "bin"), Path(tmp, "ran")
        tools.mkdir()
        bin_.mkdir()
        shutil.copy(REPO / "tools" / script, tools)
        (tools / "yield_cpu.sh").write_text("")
        (tools / "nightly_worktree.sh").write_text(f"echo worktree >> {ran}\nexit 7\n")
        (bin_ / "python3").write_text(f"""#!/bin/sh
case "$1 $2" in
  *"/unit_queue.py idle") echo idle >> {ran}; exit {idle_rc} ;;
  *"/unit_queue.py tick") for _ in $(seq 100); do [ {idle_rc} = 0 ] || grep -q worktree {ran} && break; sleep 0.1; done
    echo tick >> {ran}; exit 0 ;;
  "-c "*) exec {sys.executable} "$@" ;;
esac
exit 1
""")
        (bin_ / "python3").chmod(0o755)
        env = {k: v for k, v in os.environ.items() if k not in ("CT_IN_WORKTREE", "UNIT_QUEUE_DRY")}
        done = subprocess.run(["bash", str(tools / script)], cwd=tmp, capture_output=True, text=True, timeout=60,
                              env={**env, "PATH": f"{bin_}:{env['PATH']}"})
        return done.returncode, ran.read_text().split() if ran.exists() else []


got = {rc: tick("acquire_books.sh", rc) for rc in (0, 1)}
if got != {0: (0, ["idle"]), 1: (7, ["idle", "worktree"])}:
    print(f"FAIL acquire_books.sh lacks the idle guard: {got}")
    sys.exit(1)
print("ok   acquire_books.sh asks idle before its worktree")
# The daily tick always plans, in the checkout it starts from; the worktree is its puzzle choice's, a process beside it.
got = {rc: tick("daily_update.sh", rc) for rc in (0, 1)}
if (got[0], got[1][0], got[1][1][:1], sorted(got[1][1])) != ((0, ["idle", "tick"]), 0, ["idle"], ["idle", "tick", "worktree"]):
    print(f"FAIL daily_update.sh's tick: {got}")
    sys.exit(1)
print("ok   daily_update.sh plans at every tick and chooses puzzles beside it")
