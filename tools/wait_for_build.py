#!/usr/bin/env python3
"""Wait for a pages.yml run's annotation check, before its build job deploys.

    python3 tools/wait_for_build.py REPO RUN_ID [ATTEMPT]

Writes ready=true to $GITHUB_OUTPUT once validate and, in a full check, every
annotate shard have succeeded, ready=false when one of them failed, and exits 0
either way: the failing job is the run's red, and this only decides whether to
ship. The requeue job (which pushes the allowance raises the shards flagged) is
not waited for: the site's content does not depend on it.
"""
import json
import os
import subprocess
import sys
import time

#: The last build step the deployed site depends on (tools/stop_unshippable.py
#: leaves a build that has passed it alone).
READY_STEP = "Wait for the site checks"
POLL_SECONDS = 2
#: The annotate matrix's size in pages.yml (tests/test_wait_for_build.py holds the two together).
SHARDS = 16


def run_jobs(repo, run_id, attempt):
    out = subprocess.run(["gh", "api", "--paginate", "--jq", ".jobs[] | tojson",
                          f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100"],
                         capture_output=True, text=True, check=True).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def verdict(job):
    """True (the site is ready), False (it never will be), None (still going)
    for a build job as the jobs API shows it."""
    if job is None:
        return None
    for step in job.get("steps") or ():
        if step.get("name") == READY_STEP and step.get("conclusion") == "success":
            return True
    if job.get("status") == "completed":
        return False
    return None


def check_verdict(jobs):
    """True (the annotation check passed), False (it failed), None (still going)
    for the run's jobs. An incremental check is validate alone, and lists one
    skipped annotate job; a full one has SHARDS of them. A job not listed yet
    counts as still going, not as passed."""
    validate = next((j for j in jobs if j.get("name") == "validate"), None)
    if not validate or validate.get("status") != "completed":
        return None
    if validate.get("conclusion") != "success":
        return False
    done = [j.get("conclusion") for j in jobs
            if j.get("name", "").startswith("annotate") and j.get("status") == "completed"]
    if done == ["skipped"]:
        return True
    if any(c != "success" for c in done):
        return False
    return True if len(done) >= SHARDS else None


def main(argv):
    repo, run_id = argv[0], argv[1]
    attempt = argv[2] if len(argv) > 2 else "1"
    while True:
        try:
            got = check_verdict(run_jobs(repo, run_id, attempt))
        except (subprocess.CalledProcessError, ValueError) as err:  # a blip of the API
            print(f"jobs API: {err!r}; trying again")
            got = None
        if got is not None:
            break
        time.sleep(POLL_SECONDS)
    print(f"the annotation check {'passed' if got else 'failed: not deploying'}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"ready={'true' if got else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
