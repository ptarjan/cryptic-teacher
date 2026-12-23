#!/usr/bin/env python3
"""The "small footprint" setting: a machine with little disk and about 6 GB of
memory runs the same jobs in less of both.

    python3 tools/footprint.py on            # exit 0 when this machine has it on
    python3 tools/footprint.py burn          # the burn's cap on runs now; nothing when off
    python3 tools/footprint.py short [PATH]  # exit 0 when on and the disk is under the floor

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
  * the coverage and Gale inbox jobs (tools/coverage.sh, tools/gale_inbox.sh)
    end at once, making no tree.
  * the burn: at most small_footprint_burn_width runs, its two side lanes one
    run each. A run is 230 MB (prereset_plan.RUN_RSS_KB, 387 MB at its peak),
    so 4 + 2 is about 2.3 GB at peak, beside the re-plan (0.7-1.7 GB) and one
    daily unit (~0.6 GB); the planner's memory cap still lowers it further.
  * the floor: under it no job tree is made (tools/nightly_worktree.sh,
    unit_queue.take_slot) and the burn starts no run. Runs in flight finish,
    and jobs whose tree exists still run.
"""
import shutil
import sys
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


def disk_short(path=None):
    """True when on and the disk holding `path` (the job trees) has less free
    than the floor."""
    if not on():
        return False
    path = Path(path) if path else tree_root()
    while not path.exists() and path != path.parent:
        path = path.parent
    return shutil.disk_usage(path).free < local_config.get("small_footprint_free_gb") * 1024 ** 3


def main(argv):
    if argv == ["on"]:
        return 0 if on() else 1
    if argv == ["burn"]:
        if on():
            print(0 if disk_short() else burn_width())
        return 0
    if argv[:1] == ["short"] and len(argv) <= 2:
        return 0 if disk_short(*argv[1:]) else 1
    print("usage: footprint.py on|burn|short [PATH]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
