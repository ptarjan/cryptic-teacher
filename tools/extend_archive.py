#!/usr/bin/env python3
"""Keep the annotation queue deeper than a week of burning drains it.

    python3 tools/extend_archive.py             # top the queue up if it is short
    python3 tools/extend_archive.py --dry-run   # say what it would fetch, fetch nothing
    python3 tools/extend_archive.py --target 80 # override the measured target
                                             # (an empty queue is always walked)
    python3 tools/extend_archive.py --all       # walk every source to its floor

Every run first asks each series' source for its No 1 while we lack it
(tools/first_issue.py): a walk backwards stops where its source runs out, and a
first issue is often far below that.

The papers publish four or five puzzles a day between them; a busy week of the
pre-reset burn annotates far more than that. Left alone the queue therefore
empties, and a burn with nothing to annotate spends the rest of its
quota on nothing at all — the one outcome the whole job exists to avoid. The
archives go back years, so the fix is to walk backwards.

TARGET IS MEASURED, NOT CHOSEN. It is how many puzzles the burn annotated in
the last seven days: those an "Annotate" commit first touched then, so a bulk
sweep or an import that brought its hints with it counts for nothing. A queue at
least that deep is left alone. When the week annotated nothing or next to
nothing (a pause), a queue with anything in it is still left alone and an empty
one is walked.

--all IS A DIFFERENT JOB WEARING THE SAME MACHINERY. The top-up above is paced
by demand; --all ignores the target and keeps walking until every source has
gone a whole chunk without producing anything, which is what an archive ending
looks like from here. It exists because a publisher's archive is not ours and
can go away — the Observer's did, in April 2025, and everything below Everyman
No. 4097 went with it. Fetching is cheap, un-fetching is impossible.

THE QUEUE IS THE BURN'S OWN: tools/prereset_plan.py's queued_now(), cold solves
included, read from index.json (the burn brings that up to date just before).
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import prereset_plan
from backlog_burndown import events

# One call each, round-robin, so a source that has run out of archive costs one
# chunk and not the whole top-up. Ordered by how much the app wants them: the
# Guardian cryptic is the flagship series, the Quiptic is the beginner tier the
# tutorial points at, then the Independent pair, Everyman and the Telegraph.
SOURCES = [
    ("cryptic", ["python3", "tools/fetch_puzzle.py", "--extend", "{n}", "cryptic"]),
    ("quiptic", ["python3", "tools/fetch_puzzle.py", "--extend", "{n}", "quiptic"]),
    ("independent", ["python3", "tools/fetch_independent.py", "--extend", "{n}"]),
    ("indysunday", ["python3", "tools/fetch_independent.py", "--extend-sundays", "{n}"]),
    ("everyman", ["python3", "tools/fetch_observer.py", "--extend", "{n}"]),
    # The bucket is the primary source from 2015: the holes bigdave44.com's
    # partial hints left, and its rebuilt grids refiled as printed.
    ("telegraph", ["python3", "tools/fetch_telegraph.py", "--holes", "{n}", "--reindex"]),
]
CHUNK = 20
WINDOW_DAYS = 7


def index_rows():
    """index.json's rows, re-read each time because the fetchers reindex as they go."""
    try:
        return json.load(open("puzzles/index.json"))["puzzles"]
    except FileNotFoundError:
        raise SystemExit("extend_archive: puzzles/index.json is missing; run "
                         "python3 tools/fetch_puzzle.py --reindex-from-deploy")


def queued():
    """How many puzzles the burn has waiting (prereset_plan.queued_now)."""
    return len(prereset_plan.queued_now(index_rows()))


def held():
    """Every puzzle in the corpus — the measure of whether a round did anything.

    queued() is the right thing to fetch TOWARDS and the wrong thing to judge a
    round by: it counts only what is still un-annotated, so a round that lands
    beside a burn finishing three puzzles reads as having fetched nothing, and
    the source gets dropped with archive still left in it.
    """
    return len(index_rows())


def commit(name):
    """Land each round as it lands.

    A walk to the floor runs for hours and writes thousands of files. Left
    uncommitted they are swept into whatever the nightly job commits next, all
    at once, under a message about something else. Not pushed: one push per
    round would be one CI build per round. One commit per puzzle
    (tools/commit_puzzles.sh).
    """
    subprocess.run(["git", "add", "-A", "puzzles"], check=True)
    subprocess.run([str(Path(__file__).with_name("commit_puzzles.sh")),
                    f"archive: extend {name}"], check=True)


def annotated_at():
    """{id: when an "Annotate" commit first touched it}. events() is told of no
    puzzle flagged annotated: that would date the ones no such commit touched to
    their last rewrite, and every bulk sweep would read as burn throughput."""
    return events({p["id"] for p in index_rows()}, set())[1]


def capacity(done, now=None):
    """How many puzzles were annotated in the last WINDOW_DAYS days."""
    since = (time.time() if now is None else now) - WINDOW_DAYS * 86400
    return sum(1 for t in done.values() if t >= since)


def floor(target):
    """The queue depth to fetch up to: the target, and never nothing."""
    return max(target, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, help="queue depth to top up to")
    ap.add_argument("--chunk", type=int, default=CHUNK, help="puzzles per source per round")
    ap.add_argument("--all", action="store_true",
                    help="ignore the target; walk every source to its floor")
    ap.add_argument("--commit", action="store_true",
                    help="commit each round that fetched something")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    first = ["python3", "tools/first_issue.py"] + (["--dry-run"] if args.dry_run else [])
    subprocess.run(first)
    if args.commit and not args.dry_run:
        commit("first issues")

    have = queued()
    if args.all:
        print(f"walking every source to its floor — {held()} puzzles held, "
              f"{have} of them waiting to be annotated")
    else:
        if args.target is not None:
            target, why = args.target, "--target"
        else:
            target = capacity(annotated_at())
            why = f"annotated in the last {WINDOW_DAYS} days"
        print(f"queue {have}, target {target} ({why})")
        if have >= floor(target):
            return 0
    if args.dry_run:
        how_far = "to its floor" if args.all else f"{floor(target) - have} deeper"
        print(f"would walk each of these {how_far}: "
              + ", ".join(s for s, _ in SOURCES))
        return 0

    # A source that returns nothing has hit the end of its archive, so it is
    # dropped for the rest of the run: asking it again would pay the same
    # requests for the same nothing. Not remembered across runs — an archive
    # that 404s today may be a publisher having a bad afternoon.
    alive = list(SOURCES)
    while alive and (args.all or have < floor(target)):
        for source in list(alive):
            name, cmd = source
            print(f"--- extending {name} by {args.chunk}")
            before = held()
            # Background work: the repo's own throttle (tools/low_cpu.sh), so the
            # fetchers never take a core from other rooms' workers.
            rc = subprocess.run(["tools/low_cpu.sh"] + [a.format(n=args.chunk) for a in cmd]).returncode
            if rc != 0 or held() == before:
                print(f"    {name} added nothing — dropping it for this run")
                alive.remove(source)
            elif args.commit:
                commit(name)
            have = queued()
            if not args.all and have >= floor(target):
                break
    print(f"{held()} puzzles held, queue {have}"
          + ("" if args.all else f" (target {target})"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
