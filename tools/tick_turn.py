#!/usr/bin/env python3
"""Exit 0 when a scheduled tick may start now, PUT_OFF (3) when this machine is too starved for it to finish. Any other
status is this script failing, and the tick starts.

    python3 tools/tick_turn.py STAMP      # tools/nightly_worktree.sh, for a job that sets CT_TICK=1

A tick (tools/gale_inbox.sh, corpus_queue.sh, acquire_books.sh) is some seconds of processor time under a limit of
ten or fifteen minutes on the clock. 2026-12-27: with ~100 processes on 6 cores three ticks were killed at their limits
in ten minutes, one having had 6 s of a core in 565 s, and each kill threw its work away and made the next tick
due at once. So a tick first asks for what it needs: TRY_CPU seconds of processor at its own priority. One that takes
over TRY_WALL seconds to get them, or a machine stalled on memory (mem_gate.calm), leaves the work for the next tick,
before the tree's setup.

Never for good: STAMP is made by the first tick put off and removed by one that starts, and once it is PUT_OFF_MAX old
(less EARLY) the tick starts whatever the load, so work that never gets its turn still ends in the runner's time limit and its alarm."""
import sys
import time
from pathlib import Path

import mem_gate

#: 0.1 s of processor inside 2 s is a twentieth of a core: 30 s of work in a 600 s limit.
TRY_CPU = 0.1
TRY_WALL = 2.0
PUT_OFF_MAX = 2 * 3600
#: How early a tick may count as PUT_OFF_MAX old: a timer's ticks ask some seconds after it fires, never the same
#: number, so an hourly job's second tick after the one put off could fall just short and wait a third hour.
EARLY = 300
PUT_OFF = 3


def share_got(cpu=time.process_time, wall=time.monotonic):
    """Whether this process gets TRY_CPU of processor within TRY_WALL."""
    began, until = cpu(), wall() + TRY_WALL
    while cpu() - began < TRY_CPU:
        if wall() >= until:
            return False
    return True


def why_not(share=share_got, calm=mem_gate.calm):
    """What the machine is short of, or None."""
    if not calm():
        return "memory"
    return None if share() else "processor time"


def turn(stamp, now=None, short=why_not, out=sys.stdout):
    """Whether the tick starts. The first one put off is said, not each."""
    now = time.time() if now is None else now
    stamp = Path(stamp)
    why = short()
    try:
        waited = now - stamp.stat().st_mtime
    except FileNotFoundError:
        waited = None
    if why and waited is None:
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.touch()
        print(f"{time.strftime('%F %H:%M')} the machine is short of {why}: this tick and the next leave their work until "
              f"it is not, {PUT_OFF_MAX // 3600} h at most", file=out)
        return False
    if why and waited < PUT_OFF_MAX - EARLY:
        return False
    if waited is not None:
        print(f"{time.strftime('%F %H:%M')} the tick starts, first put off {waited / 60:.0f} min ago"
              + (f" and still short of {why}" if why else ""), file=out)
        stamp.unlink(missing_ok=True)
    return True


if __name__ == "__main__":
    sys.exit(0 if turn(sys.argv[1]) else PUT_OFF)
