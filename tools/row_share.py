#!/usr/bin/env python3
"""Hand freshly made index rows from pages.yml's annotate shards to its build.

    python3 tools/row_share.py wait-checks REPO RUN_ID ATTEMPT  # the build: until the annotate shards have handed over
    python3 tools/row_share.py take DIR                         # put DIR's rows-*.sqlite in the row store

A change to the code an index row reaches makes every row cold (~100k puzzle
files, up to 16 minutes of a runner). Nothing here can make a row wrong or fail
a job: a row that did not arrive is made by the reindex that follows.

Each of the 16 `annotate` shards, once its check has passed and when the row store
saved by the last build lacks this code's rows (tools/cache_warmth.py), makes
1/16 of the rows (`--warm-rows i/16`, MADE_ENV) and uploads them as rows-i. The
build, which would make them in 12 serial slices (~17 min), waits for the
shards that have not yet uploaded, takes what came, and its slices make the
rest. The shards wait for nobody, so the build's wait cannot deadlock either;
it is bounded (MAX_WAIT) in any case.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

#: The upload step's name in pages.yml's `annotate` job.
UPLOAD = "Hand over this shard's rows"
#: The longest wait: about what one job needs to make every row itself.
MAX_WAIT = 600
POLL = 15


def jobs_of(repo, run_id, attempt):
    out = subprocess.run(["gh", "api", "--paginate", "--jq", ".jobs[] | tojson",
                          f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100"],
                         capture_output=True, text=True, timeout=60, check=True).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


#: The shard jobs of pages.yml's full check, and the job that chooses it.
CHECK_JOB = "validate"
SHARD_PREFIX = "annotate"
#: Polls to wait for the shard jobs to be listed once validate has ended: a
#: check that was not full lists them skipped, or (not yet) not at all.
LISTING_GRACE = 3


def awaited_checks(jobs):
    """(names the build still waits for, whether any annotate job is listed).

    The validate job until it has ended, since it decides whether there are
    shards; then each `annotate` job that has not ended and whose upload step
    has not completed. A shard still queued is waited for too: shards wait
    for nothing, so one queued behind a busy runner pool only delays the
    build by what MAX_WAIT bounds, where making its rows here would repeat
    work it then does."""
    out, listed = [], False
    for j in jobs:
        name = j["name"]
        if name == CHECK_JOB:
            if j["status"] != "completed":
                out.append(name)
        elif name.startswith(SHARD_PREFIX):
            listed = True
            if j["status"] == "completed":
                continue
            step = next((s for s in j.get("steps") or [] if s["name"] == UPLOAD), None)
            if step is None or step["status"] != "completed":
                out.append(name)
    return sorted(out), listed


def wait_checks(repo, run_id, attempt, read=jobs_of, sleep=time.sleep, clock=time.monotonic):
    """Wait until the run's annotate shards have handed over their rows (or
    ended without), for at most MAX_WAIT seconds. Never fails."""
    end = clock() + MAX_WAIT
    grace = LISTING_GRACE
    while True:
        try:
            left, listed = awaited_checks(read(repo, run_id, attempt))
        except (OSError, subprocess.SubprocessError, ValueError) as err:
            print(f"row_share: cannot read the run's jobs ({err!r}); not waiting")
            return
        if not left and not listed and grace > 0:
            grace -= 1  # validate is over and no shard is listed yet
            left = ["the annotate jobs' listing"]
        if not left:
            print("row_share: no annotate shard is making rows")
            return
        if clock() > end:
            print(f"row_share: waited {MAX_WAIT}s for {', '.join(left)}; going on without")
            return
        sleep(POLL)


def take(folder):
    import row_cache
    stores = sorted(Path(folder).glob("rows-*.sqlite"))
    for p in stores:
        print(f"row_share: {row_cache.take(p)} rows from {p.name}")
    if not stores:
        print("row_share: no rows were made in this run")


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "wait-checks":
        wait_checks(*sys.argv[2:])
    elif len(sys.argv) == 3 and sys.argv[1] == "take":
        take(sys.argv[2])
    else:
        sys.exit(__doc__)
