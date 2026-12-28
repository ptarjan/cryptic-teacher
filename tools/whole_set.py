#!/usr/bin/env python3
"""One pass over most of the puzzle set at a time on this host.

    with whole_set.turn("the cross-check"):   # the part that loads the set, never the whole job
        ...
    python3 tools/whole_set.py path           # for a shell: the slot's file ("" where there is no slot tool)
    python3 tools/whole_set.py wait FD NAME [MOST]   # wait for the turn on FD, that file opened by the shell (whole_set_turn)

Some jobs load most of the set, hundreds of MB each: the burn's re-plan, backlog and list of held puzzles
(prereset_backfill.sh), what it asks of whose the queue is (cloud_lane.sh; its pick reads less and does not wait), the Gale downloader's
plan (gale_fetch.py), the cross-check (cross_validate.py all), the search for reprints (carry_reprint_answers.py) and an index made off the
deploy's (index_build.py). Side by side on 2026-12-27 they left 313 MB of 15 GB free, every task stalled a third of the
time.

The slot is the household's (tools/hostslots.py, kind "whole-set", one of them): a flock on its file, so the kernel
frees it when the holder and whatever it handed the descriptor to are gone, a kill -9 included, and
`hostslots.py status --kind whole-set` names who has it. Where the household is not checked out (CI), or its tool
fails, nothing waits: the pass matters more than the cap.

The rules that keep it from stopping anything:
  * Nobody holds it while waiting on another who needs it. The downloader's planning child takes it, not the parent;
    a shell takes it in the background subshell that plans, not in the pool.
  * With the slot, a pass waits for free memory at most MEMORY_S, then goes ahead.
  * A unit that holds a tree others wait for asks with `put_off`: with no turn in PUT_OFF_S it ends there, its work left
    for the next tick (budget.stop). 2026-12-27: one waited 90 minutes with the machine's only tree, five behind it.
  * A wait is no part of a time limit: it moves CT_DEADLINE on, and tools/unit_queue.py adds it to the unit's limit
    (budget.queued).
"""
import contextlib
import ctypes
import gc
import importlib.util
import os
import sys
import threading
import time
from pathlib import Path

import budget
import local_config

KIND = "whole-set"
POLL_S = 1.0
#: The longest a pass that has the slot waits for memory: longer, and it would keep the others from theirs.
MEMORY_S = int(os.environ.get("CT_WHOLE_SET_MEMORY_S") or 120)
#: The longest a unit of the queue keeps its tree while it waits for the turn (`put_off`).
PUT_OFF_S = float(os.environ.get("CT_WHOLE_SET_PUT_OFF_S") or 600)


def tool():
    """The household's hostslots module, or None."""
    path = Path(local_config.path("household_dir")) / "tools" / "hostslots.py"
    try:
        spec = importlib.util.spec_from_file_location("hostslots", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:  # any fault of another repo's file: no slot, not no pass
        return None


def slot_file(slots):
    """The slot's lock file, its folder made."""
    folder = slots.slot_dir()
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{KIND}-0.lock"


def say(text):
    print(f"whole-set turn: {text}", file=sys.stderr, flush=True)


def wait(fd, name, slots, wanted=lambda: True, sleep=time.sleep, most=None, put_off=False):
    """Return once `fd`, the slot's file open, has its lock and there is memory (or MEMORY_S has passed). Exits 1 when
    `wanted()` says that nobody waits for this pass any more. `most`: go ahead without the turn after so many seconds, for
    a pass that other work stands still for. `put_off`: in a unit of the queue, stop the unit after PUT_OFF_S without it."""
    import fcntl  # not on the OCR desktop (Windows), which imports what imports this
    began, had, told = time.monotonic(), None, False
    before = budget.queued()
    while True:
        if had is None:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                had = time.monotonic()
                slots.record_holder(fd, [name])
            except BlockingIOError:
                why = f"behind {slots.describe(slots.holders(KIND, 1))}"
        if had is not None:
            why = slots.memory_short()
            if not why or time.monotonic() - had >= MEMORY_S:
                break
        if not told:
            say(f"{name} waits: {why}")
            told = True
        if had is None and most is not None and time.monotonic() - began >= most:
            break
        if had is None and put_off and os.environ.get("UNIT_QUEUED") and time.monotonic() - began >= PUT_OFF_S:
            budget.stop(f"{name} had no turn in {PUT_OFF_S:.0f}s; the next run asks again")
        sleep(POLL_S)
        budget.count_queue(before + time.monotonic() - began)
        if not wanted():
            sys.exit(1)
    waited = time.monotonic() - began
    if told:
        say(f"{name} begins after {waited:.0f}s" + (f", though {why}" if why else ""))
    if budget.deadline() and not os.environ.get("UNIT_QUEUED"):   # a unit's is moved by its count, for its every step
        os.environ["CT_DEADLINE"] = str(budget.deadline() + waited)


@contextlib.contextmanager
def turn(name, wanted=lambda: True, most_held=None, most=None, put_off=False):
    """The slot for the block. Freed at its end for any child still alive too (LOCK_UN, not only a close).
    `most_held`: freed after so many seconds though the block goes on, for a pass at the lowest priority: 17 s of work
    held it for 10 to 30 minutes on a busy host (2026-12-27), and passes of more weight stood behind it."""
    slots, fd, early = tool(), None, None
    try:
        if slots is not None:
            fd = os.open(slot_file(slots), os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o666)
            wait(fd, name, slots, wanted, most=most, put_off=put_off)
            if most_held is not None:
                import fcntl
                early = threading.Timer(most_held, fcntl.flock, (fd, fcntl.LOCK_UN))
                early.daemon = True
                early.start()
    except Exception as err:  # as tool(): a broken gate stops no pass
        say(f"{name} goes on without it: {err!r}")
    try:
        yield
    finally:
        if early is not None:
            early.cancel()
            early.join()  # never on a descriptor closed below
        if fd is not None:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)


def give_back():
    """Hand the memory freed so far back to the system: Python and glibc keep it otherwise (one blog's records, read and
    dropped, left 120 MB with the process, 33 MB after this)."""
    gc.collect()
    with contextlib.suppress(OSError, AttributeError):  # no glibc: nothing to ask
        ctypes.CDLL(None).malloc_trim(0)


def main(argv):
    slots = tool()
    if argv == ["path"]:
        if slots is not None:
            print(slot_file(slots))
        return 0
    if len(argv) in (3, 4) and argv[0] == "wait":
        if slots is not None:
            wait(int(argv[1]), argv[2], slots, most=float(argv[3]) if argv[3:] else None)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
