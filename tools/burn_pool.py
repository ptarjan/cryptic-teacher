#!/usr/bin/env python3
"""The queue of the burn's pool (tools/prereset_backfill.sh), as functions of what they are given.

    python3 tools/burn_pool.py merge PREFIX    # a re-plan's files: line 1 why its order was not taken, then the queue

pool_replan has the planner order a copy of the queue in the background, while the pool goes on launching from the old
order. What comes back is merged here into the queue as it is by then. The files, one id a line:

    PREFIX.queue   what is queued now
    PREFIX.going   what runs, lands, waits or is lent: not to be queued again
    PREFIX.in      what the planner was given
    PREFIX.out     its order, and PREFIX.rc its exit status
    PREFIX.wait    those that wait for their solution to be read again
    PREFIX.new     those the backlog has due that were not queued
"""
import sys
from pathlib import Path


def mismatch(given, planned, status):
    """Why the planner's order cannot replace the queue, "" when it can: it holds the ids it was given, each counted
    once, as a queue can hold an id twice and the planner lists it once."""
    if status != "0":
        return f"the planner exited {status}" if status else "the planner left no exit status"
    missing, extra = sorted(set(given) - set(planned)), sorted(set(planned) - set(given))
    if not missing and not extra:
        return ""
    return (f"{len(missing)} ids in went missing ({' '.join(missing)[:200]}), "
            f"{len(extra)} not queued came out ({' '.join(extra)[:200]})")


def merge_plan(queue, planned, waiting, new, going=(), taken=True):
    """The queue after a re-plan. `new` joins it, but for what is queued or `going` already. When the order is `taken`,
    what is still queued stands in the planner's order, each id once; what the planner did not list keeps its place
    after that, and `waiting` leaves (its ids come back through the backlog)."""
    have = {*queue, *going}
    queue = [*queue, *(i for i in dict.fromkeys(new) if i not in have)]
    if not taken:
        return queue
    left = set(queue)
    placed = dict.fromkeys(i for i in planned if i in left)
    gone = set(waiting) - set(placed)
    return [*placed, *(i for i in dict.fromkeys(queue) if i not in placed and i not in gone)]


def ids(path):
    return path.read_text(encoding="utf-8").split() if path.exists() else []


def main(argv):
    if len(argv) != 2 or argv[0] != "merge":
        sys.exit(__doc__.strip())
    f = {name: ids(Path(f"{argv[1]}.{name}")) for name in ("queue", "going", "in", "out", "rc", "wait", "new")}
    why = mismatch(f["in"], f["out"], " ".join(f["rc"]))
    print(why, *merge_plan(f["queue"], f["out"], f["wait"], f["new"], f["going"], taken=not why), sep="\n")


if __name__ == "__main__":
    main(sys.argv[1:])
