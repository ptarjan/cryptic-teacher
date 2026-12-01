#!/usr/bin/env python3
"""Keep the annotation queue deeper than a week of burning can drain it.

    python3 tools/extend_archive.py             # top the queue up if it is short
    python3 tools/extend_archive.py --dry-run   # say what it would fetch, fetch nothing
    python3 tools/extend_archive.py --target 80 # override the measured target
    python3 tools/extend_archive.py --all       # walk every source to its floor

Every run first asks each series' source for its No 1 while we lack it
(tools/first_issue.py): a walk backwards stops where its source runs out, and a
first issue is often far below that.

The papers publish four or five puzzles a day between them; a good week of the
pre-reset burn annotates far more than that. Left alone the queue therefore
empties, and a burn with nothing to annotate spends the rest of its
quota on nothing at all — the one outcome the whole job exists to avoid. The
archives go back years, so the fix is to walk backwards.

TARGET IS MEASURED, NOT CHOSEN. It is the most puzzles this job has cleared in
any seven-day stretch of the last two months: the queue only has to be deeper
than the best run it has ever had. A number typed in here would be wrong the
first time the burn got faster, and wrong in the expensive direction.

--all IS A DIFFERENT JOB WEARING THE SAME MACHINERY. The top-up above is paced
by demand; --all ignores the target and keeps walking until every source has
gone a whole chunk without producing anything, which is what an archive ending
looks like from here. It exists because a publisher's archive is not ours and
can go away — the Observer's did, in April 2025, and everything below Everyman
No. 4097 went with it. Fetching is cheap, un-fetching is impossible.

BACKLOG IS COUNTED FROM GIT, NOT FROM index.json. That file's `annotated` flags
are rewritten only by the republish step at the END of a run, so mid-run it
reads high by everything annotated since — and reading the backlog as deeper
than it is means not fetching, which is exactly the failure this guards.
tools/backlog_burndown.py already reconstructs the truth from history.
"""
import argparse
import bisect
import json
import subprocess
import sys
import time
from pathlib import Path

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
WINDOW_DAYS = 60


def annotated_ids():
    """Every puzzle id that is already annotated, however it got that way."""
    try:
        idx = json.load(open("puzzles/index.json"))["puzzles"]
    except FileNotFoundError:
        raise SystemExit("extend_archive: puzzles/index.json is missing; run "
                         "python3 tools/fetch_puzzle.py --reindex-from-deploy")
    live = {p["id"] for p in idx if p.get("hasSolutions")}
    flagged = {p["id"] for p in idx if p["annotated"]}
    _, done = events(live, flagged)
    return done


def backlog(done):
    """Un-annotated puzzles with solutions — what the queue will actually hold.

    Re-read from index.json each round because the fetchers reindex as they go.
    `done` is passed in rather than recomputed: nothing here annotates anything,
    so the set cannot move while we fetch, and walking the git log per round
    would cost more than the fetches.
    """
    idx = json.load(open("puzzles/index.json"))["puzzles"]
    return sum(1 for p in idx if p.get("hasSolutions") and p["id"] not in done)


def held():
    """Every puzzle in the corpus — the measure of whether a round did anything.

    backlog() is the right thing to fetch TOWARDS and the wrong thing to judge a
    round by: it counts only what is still un-annotated, so a round that lands
    beside a burn finishing three puzzles reads as having fetched nothing, and
    the source gets dropped with archive still left in it.
    """
    return len(json.load(open("puzzles/index.json"))["puzzles"])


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


def capacity(done):
    """The most puzzles annotated in any seven days of the last two months."""
    now = time.time()
    stamps = sorted(t for t in done.values() if now - t <= WINDOW_DAYS * 86400)
    return max((bisect.bisect_right(stamps, t + 7 * 86400) - i
                for i, t in enumerate(stamps)), default=0)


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

    done = annotated_ids()
    have = backlog(done)
    target = args.target if args.target is not None else capacity(done)
    if args.all:
        print(f"walking every source to its floor — {held()} puzzles held, "
              f"{have} of them waiting to be annotated")
    else:
        if not target:
            print("nothing annotated in the last two months — no measured demand, "
                  "not fetching")
            return 0
        print(f"queue {have}, target {target} "
              f"(best week in the last {WINDOW_DAYS} days)")
        if have >= target:
            return 0
    if args.dry_run:
        how_far = "to its floor" if args.all else f"{target - have} deeper"
        print(f"would walk each of these {how_far}: "
              + ", ".join(s for s, _ in SOURCES))
        return 0

    # A source that returns nothing has hit the end of its archive, so it is
    # dropped for the rest of the run: asking it again would pay the same
    # requests for the same nothing. Not remembered across runs — an archive
    # that 404s today may be a publisher having a bad afternoon.
    alive = list(SOURCES)
    while alive and (args.all or have < target):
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
            have = backlog(done)
            if not args.all and have >= target:
                break
    print(f"{held()} puzzles held, queue {have}"
          + ("" if args.all else f" (target {target})"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
