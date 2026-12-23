#!/usr/bin/env python3
"""The "small footprint" setting: a machine with little disk and about 6 GB of
memory runs the same jobs in less of both.

    python3 tools/footprint.py on            # exit 0 when this machine has it on
    python3 tools/footprint.py burn          # the burn's cap on runs now; nothing when off
    python3 tools/footprint.py short [PATH]  # exit 0 when on and the disk is under the floor
    python3 tools/footprint.py turn SECS PID # exit 0 when a side job may run as process PID: always when off

Per machine, in the untracked file tools/local_config.py reads
(~/.config/cryptic-teacher/local.json), default off:

    {"small_footprint": true}

with, optionally, each read only while it is on:

    "small_footprint_unit_trees": 1    daily unit trees (6 when off)
    "small_footprint_burn_width": 4    most runs of the burn's pool at once
    "small_footprint_free_gb": 5       floor of free space on the job trees' disk

With it off (false, or the key absent) every job behaves as without it. The
file is read at each use, so switching it needs no push and no restart: the
next queue tick and the burn's next look see it. CT_SMALL_FOOTPRINT=1|0 wins
over the file.

What it changes:
  * transcripts: a job session that has finished and can no longer be resumed
    has its page images cut within minutes (tools/transcript_prune.py
    --finished, started by each queue tick and the burn), not a day later.
  * daily units (tools/daily_units.py): one tree, the short units first, a
    backfill with work left resting between runs; with more than one tree,
    model runs and backfills together leave one free.
  * job trees share their puzzle files with the main checkout
    (tools/link_tree.py), so a tree is 0.15 GB, not 4.3; where they cannot, the
    job stops and says so.
  * the side jobs, coverage and the Gale inbox (tools/coverage.sh,
    tools/gale_inbox.sh), run one at a time, and start only with SIDE_FREE of
    memory available (`turn`); what does not get its turn is skipped quietly.
  * the burn: at most small_footprint_burn_width runs, its two side lanes one
    run each. A run is 230 MB (prereset_plan.RUN_RSS_KB, 387 MB at its peak),
    so 4 + 2 is about 2.3 GB at peak, beside the re-plan (0.7-1.7 GB) and one
    daily unit (~0.6 GB); the planner's memory cap still lowers it further.
  * the floor: under it no job tree is made (tools/nightly_worktree.sh,
    unit_queue.take_slot) and the burn starts no run. Runs in flight finish,
    and jobs whose tree exists still run.
"""
import fcntl
import json
import os
import shutil
import sys
import time
from pathlib import Path

import local_config


def on():
    return bool(local_config.get("small_footprint"))


def unit_trees():
    """The daily queue's trees, None when off."""
    return max(1, local_config.get("small_footprint_unit_trees")) if on() else None


def burn_width():
    """The most runs of the burn's pool, None when off."""
    return max(1, local_config.get("small_footprint_burn_width")) if on() else None


def tree_root():
    import tree_sweep
    return Path(tree_sweep.worktree_root())


def free_bytes(path):
    """Free space where `path` is. In a container whose disk is a file on the
    host's (local_config host_disk_file), no more than the host has left: df
    there counts room the host may not have. A host figure that cannot be read
    counts as none, so a floor holds rather than vanishes. Other disks (a
    mounted share) answer for themselves."""
    free = shutil.disk_usage(path).free
    host = local_config.path("host_disk_file")
    try:
        if not host or os.stat(path).st_dev != os.stat(os.path.dirname(host)).st_dev:
            return free
        with open(host) as f:
            return min(free, int(float(json.load(f)["free_gb"]) * 10 ** 9))
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def disk_short(path=None):
    """True when on and the disk holding `path` (the job trees) has less free
    than the floor."""
    if not on():
        return False
    path = Path(path) if path else tree_root()
    while not path.exists() and path != path.parent:
        path = path.parent
    return free_bytes(path) < local_config.get("small_footprint_free_gb") * 1024 ** 3


#: What a side job wants available before it starts: its own memory and what the
#: runs beside it may still grow by. On 4.9 GB, with the burn at its ceiling and
#: a daily unit (above), that is there only between the burn's peaks.
SIDE_FREE = int(1.2 * 1024 ** 3)


def turn(wait, pid, record=None, room=None):
    """Whether the side job running as process `pid` may go on: at once when
    off, else once no other side job runs and SIDE_FREE is available, asked for
    up to `wait` seconds. The turn is the record "pid start-time", which ends
    with the process, however that ends."""
    if not on():
        return True
    import mem_gate
    record = record or Path.home() / ".cache" / "cryptic-teacher" / "side-job.turn"
    room = room or (lambda: mem_gate.room(0, floor=SIDE_FREE - mem_gate.UNIT))   # it adds a UNIT to the floor
    record.parent.mkdir(parents=True, exist_ok=True)
    until = time.monotonic() + wait
    while True:
        with open(record, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            holder = f.read().split()
            free = len(holder) != 2 or _started(holder[0]) != holder[1]
            if free and room():
                f.truncate(0)
                f.write(f"{pid} {_started(pid)}")
                return True
        if time.monotonic() >= until:
            return False
        time.sleep(min(15, max(0.1, until - time.monotonic())))


def _started(pid):
    """When process `pid` started, in the kernel's ticks; "" when there is none."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return ""


def main(argv):
    if argv == ["on"]:
        return 0 if on() else 1
    if argv == ["burn"]:
        if on():
            print(0 if disk_short() else burn_width())
        return 0
    if argv[:1] == ["short"] and len(argv) <= 2:
        return 0 if disk_short(*argv[1:]) else 1
    if argv[:1] == ["turn"] and len(argv) == 3:
        return 0 if turn(float(argv[1]), int(argv[2])) else 1
    print("usage: footprint.py on|burn|short [PATH]|turn SECS PID", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
