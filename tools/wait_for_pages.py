#!/usr/bin/env python3
"""Wait for tests.yml's render jobs to have uploaded their pages.

    python3 tools/wait_for_pages.py REPO RUN_ID ATTEMPT N

tests.yml renders the site's puzzle pages once, in N `pages` jobs (shard i of
N each), and uploads each shard's pages as the artifact pages-i. A test shard
that reads the pages starts its own setup at once and waits here for the
artifacts, so the wait is only what the render takes beyond that setup.

Exits 0 when all N artifacts exist. Exits 1, naming the job, when a `pages`
job ended without its artifact (failed, cancelled or skipped: a shard that
waited for it would otherwise wait out its whole timeout), and exits 1
after TIMEOUT_SECONDS naming the shards still missing, which is a render job
that never got a runner.
"""
import json
import subprocess
import sys
import time

POLL_SECONDS = 10
TIMEOUT_SECONDS = 25 * 60


def gh(path, jq):
    out = subprocess.run(["gh", "api", "--paginate", "--jq", jq, path],
                         capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise RuntimeError(out.stderr.strip()[:300])
    return [json.loads(line) for line in out.stdout.splitlines() if line.strip()]


def look(repo, run_id, attempt, n):
    """(missing shard numbers, a message when a render job ended without its artifact)."""
    names = set(gh(f"repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100", ".artifacts[] | .name | tojson"))
    missing = [i for i in range(n) if f"pages-{i}" not in names]
    if not missing:
        return [], None
    jobs = gh(f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100", ".jobs[] | tojson")
    for job in jobs:
        if job["name"].startswith("pages ") and job["status"] == "completed" and job["conclusion"] != "success":
            return missing, f"{job['name']} ended {job['conclusion']} without its artifact"
    return missing, None


def main(argv):
    repo, run_id, attempt, n = argv[0], argv[1], argv[2], int(argv[3])
    started = time.monotonic()
    while True:
        try:
            missing, dead = look(repo, run_id, attempt, n)
        except (RuntimeError, subprocess.TimeoutExpired, ValueError) as err:
            missing, dead = [None], None
            print(f"jobs API: {err}; looking again", flush=True)
        if not missing:
            print(f"all {n} page shards uploaded after {time.monotonic() - started:.0f}s of waiting")
            return 0
        if dead:
            print(f"::error::{dead}")
            return 1
        if time.monotonic() - started > TIMEOUT_SECONDS:
            print(f"::error::page shards {missing} not uploaded after {TIMEOUT_SECONDS // 60} min: "
                  "a render job has no runner, or is stuck")
            return 1
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
