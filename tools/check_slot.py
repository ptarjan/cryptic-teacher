"""How many annotation checks run at once where memory is limited.

A check (annotate_check.py, annotate_bag.py) loads ~150 MB and starts
apply_annotations.py, ~110 MB more. On 12-04 the box slowed, checks outlived the
command that started them, each session started another, and 53 of them held the
room over its limit until nothing finished.

Imported FIRST by those two scripts, before anything heavy: run as the program, a
check waits here (a few MB) for one of `slots()` lock files, whose number follows
the cgroup's memory limit. Without a limit (CI, a Mac) nothing is held.

  * One check of a file at a time: a second waits for the first, then runs on what
    it left (annotate_bag skips the puzzles already clean).
  * A child of a check takes no slot (HELD in its environment), so it cannot wait
    on its own parent. The kernel drops a lock when its process ends.
  * In a burn session (CT_TASK_PUZZLE) a check whose parent has gone ends: at once
    while it waits, else at the next `leave_if_orphaned()`, which is only called
    between puzzles, never in the middle of a write.
  * What the burn's own shell and its few landings (prereset_backfill.sh pool_land) run (SERIAL) is not held.
"""
import fcntl
import os
import sys
import time
import zlib

CHECK_KB = 280 * 1024  # a check and its apply_annotations child, 12-04
SHARE = 5              # checks get 1/SHARE of the limit; the sessions get the rest
HELD = "CT_CHECK_SLOT"
POLL_S = 0.5
SERIAL = {"--unhinted", "--nothing-due", "--nothing-due-many", "--reread", "--help", "-h", "help"}
PARENT = os.getppid()
_locks = []  # open files; closing one would free its lock


def limit_kb(root="/sys/fs/cgroup", selfcg="/proc/self/cgroup"):
    """The tightest memory.high or memory.max over this process's cgroup, None without one."""
    try:
        with open(selfcg) as f:
            rel = next((l.split(":", 2)[2].strip().strip("/") for l in f if l.startswith("0::")), None)
    except OSError:
        return None
    if rel is None:
        return None
    parts, found = [p for p in rel.split("/") if p], []
    for n in range(len(parts) + 1):
        for name in ("memory.high", "memory.max"):
            try:
                with open(os.path.join(root, *parts[:n], name)) as f:
                    text = f.read().strip()
            except OSError:
                continue
            if text.isdigit():
                found.append((planned_max(int(text)) if name == "memory.max" else int(text)) // 1024)
    return min(found) if found else None


def planned_max(limit):
    """How much of a memory.max to plan for. Past it the kernel kills a process rather than
    slowing it, and the room's other sessions grow too, so a fifth stays free."""
    return limit * 4 // 5


def slots(limit):
    """Checks that may run at once under `limit` kB; 0 (no cap) without a limit."""
    return max(2, limit // SHARE // CHECK_KB) if limit else 0


def reserve_kb():
    """Memory the burn's width leaves for the checks (prereset_plan.mem_cap)."""
    return slots(limit_kb()) * CHECK_KB


def leave_if_orphaned():
    """End a burn session's check whose command has gone: nobody reads its report."""
    if os.environ.get("CT_TASK_PUZZLE") and os.getppid() != PARENT:
        print("check ended: the command that started it is gone. Run it again.", flush=True)
        sys.exit(3)


def _lock(path):
    """Whether this process now holds `path`'s lock."""
    f = open(path, "a")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return False
    _locks.append(f)
    return True


def _wait(paths):
    while not any(_lock(p) for p in paths):
        leave_if_orphaned()
        time.sleep(POLL_S)


def key(script, args):
    """What this command checks, "" when it checks no one file, None when it takes no slot."""
    if not args or args[0] in SERIAL or args[1:2] == ["--withdraw"]:
        return None
    if script == "annotate_bag.py":
        return os.path.basename(args[1]) if args[0] == "check" and len(args) > 1 else ""
    return "" if args[0].startswith("-") else args[0]


def enter(script, args):
    """Hold a slot for the rest of this process (see the module doc)."""
    what = key(script, args)
    n = slots(limit_kb())
    if what is None or not n or os.environ.get(HELD):
        return
    folder = f"/tmp/ct-check-slots-{os.getuid()}"
    try:
        os.makedirs(folder, exist_ok=True)
        # The file's own lock first: a slot is never held while waiting for another check.
        if what:
            tree = os.path.dirname(os.path.abspath(__file__))
            _wait([f"{folder}/file-{zlib.crc32(f'{tree}/{what}'.encode()):08x}"])
        _wait([f"{folder}/slot-{i}" for i in range(n)])
    except OSError:
        return  # no lock folder: the check matters more than the cap
    os.environ[HELD] = "1"
    leave_if_orphaned()


def as_program():
    """enter() for the check sys.argv says is running as the program (tools/check_chain.py sets it in a fork)."""
    script = os.path.basename(sys.argv[0]) if sys.argv else ""
    if script in ("annotate_check.py", "annotate_bag.py"):
        enter(script, sys.argv[1:])


as_program()
