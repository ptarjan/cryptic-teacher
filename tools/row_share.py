#!/usr/bin/env python3
"""Share one tests.yml run's freshly made index rows between its jobs.

    python3 tools/row_share.py wait REPO RUN_ID ATTEMPT SHARD   # until no other `pages` job is making rows
    python3 tools/row_share.py take DIR                         # put DIR's rows-*.sqlite in the row store

A change to the code an index row reaches makes every row cold (~100k puzzle
files, up to 16 minutes of a runner), and all 14 jobs that build the index
used to make all of them. Now each of the `pages` jobs makes its slice
(`fetch_puzzle.py --warm-rows i/n` with row_cache.MADE_ENV set), uploads it,
and takes the others'; the test shards take them all.

`wait` waits only for a job that has a runner and has not yet reached the end
of its upload step. Such a job waits for nobody before it uploads, so this
cannot deadlock; a job still queued is not waited for, and its rows are made
here instead. Nothing here can make a row wrong or fail a job: a row that did
not arrive is made by the reindex that follows.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

#: The upload step's name in tests.yml's `pages` job.
UPLOAD = "Hand over this shard's rows"
#: The longest wait: about what one job needs to make every row itself.
MAX_WAIT = 600
POLL = 15


def making(jobs, shard):
    """The names of the other running `pages` jobs whose upload step has not ended."""
    out = []
    for j in jobs:
        if not j["name"].startswith("pages ") or j["name"] == f"pages {shard}" or j["status"] != "in_progress":
            continue
        step = next((s for s in j.get("steps") or [] if s["name"] == UPLOAD), None)
        if step is None or step["status"] != "completed":
            out.append(j["name"])
    return sorted(out)


def jobs_of(repo, run_id, attempt):
    out = subprocess.run(["gh", "api", "--paginate", "--jq", ".jobs[] | tojson",
                          f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100"],
                         capture_output=True, text=True, timeout=60, check=True).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def wait(repo, run_id, attempt, shard):
    end = time.monotonic() + MAX_WAIT
    while True:
        try:
            left = making(jobs_of(repo, run_id, attempt), shard)
        except (OSError, subprocess.SubprocessError, ValueError) as err:
            print(f"row_share: cannot read the run's jobs ({err!r}); not waiting")
            return
        if not left:
            print("row_share: no other job is making rows")
            return
        if time.monotonic() > end:
            print(f"row_share: waited {MAX_WAIT}s for {', '.join(left)}; going on without")
            return
        time.sleep(POLL)


def take(folder):
    import row_cache
    stores = sorted(Path(folder).glob("rows-*.sqlite"))
    for p in stores:
        print(f"row_share: {row_cache.take(p)} rows from {p.name}")
    if not stores:
        print("row_share: no rows were made in this run")


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "wait":
        wait(*sys.argv[2:])
    elif len(sys.argv) == 3 and sys.argv[1] == "take":
        take(sys.argv[2])
    else:
        sys.exit(__doc__)
