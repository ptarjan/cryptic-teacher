#!/usr/bin/env python3
"""End a pages.yml run whose build has died without ending, so that the deploys behind it go.

    python3 tools/free_pages.py OWNER/REPO [--look]     # --look: say what it would do, end nothing

One build runs at a time and a newer one waits for it to end. On 2026-12-31 (run 52983669061) the runner stopped in the
middle of a step: GitHub marked that step cancelled and the few after it skipped, never began the next, and went on
showing the job as in progress. Nothing deployed for 33 minutes, until the run was cancelled by hand; its 90-minute cap
was all that would have ended it.

A runner that lives always has a step in progress. So a build with steps done, steps to come and none in progress, for
IDLE_S since the last one ended, is dead. The run is force-cancelled (an ordinary cancel asks the runner, which is not
there), and the run waiting in the group starts of itself; when none waits, dispatch_pages.py starts one if it is due.

It has to run outside pages.yml, whose own steps die with the runner: pages-watch.yml runs it. Exits 0 whatever it
finds, and 1 when a dead run could not be ended. Needs GH_TOKEN with actions: write.
"""
import datetime
import sys
import time

import dispatch_pages
import gitio
import last_deploy
from drop_superseded import build_job
from wait_for_build import run_jobs

#: Between two steps of a live job there is a second or so, and the jobs API is a few behind. Far above both.
IDLE_S = 180
#: How long the cancelled run is given to end, before asking whether a new one is due.
END_S = 60


def idle_for(jobs, now):
    """Seconds since the build's last step ended, if it has steps to come and none in progress; else None."""
    build = build_job(jobs)
    if not build or build.get("status") != "in_progress":
        return None
    steps = build.get("steps") or []
    ended = [s["completed_at"] for s in steps if s.get("status") == "completed" and s.get("completed_at")]
    if not ended or all(s.get("status") == "completed" for s in steps) or any(s.get("status") == "in_progress" for s in steps):
        return None
    last = max(datetime.datetime.fromisoformat(at.replace("Z", "+00:00")) for at in ended)
    return (now - last).total_seconds()


def dead(jobs, now):
    quiet = idle_for(jobs, now)
    return quiet is not None and quiet >= IDLE_S


def started_runs(repo):
    """The runs whose build may be running. A run says `queued` while its build runs, when another of its jobs waits for a
    runner. Asked for by status: a busy hour's replaced runs fill the newest page of the list, and an old one is off it."""
    return [run for status in ("in_progress", "queued") for run in last_deploy.gh(
        f"repos/{repo}/actions/workflows/{dispatch_pages.WORKFLOW}/runs?status={status}&per_page=30")["workflow_runs"]]


def ended(repo, run_id, wait=time.sleep):
    """Whether the run ends within END_S."""
    for _ in range(END_S // 5):
        if last_deploy.gh(f"repos/{repo}/actions/runs/{run_id}")["status"] == "completed":
            return True
        wait(5)
    return False


def main(argv):
    repo, look = argv[0], argv[1:] == ["--look"]
    code = 0
    for run in started_runs(repo):
        jobs = run_jobs(repo, run["id"], run["run_attempt"])
        if not dead(jobs, datetime.datetime.now(datetime.UTC)):
            print(f"run {run['id']}: its build is alive, or not started, or over")
            continue
        print(f"::warning title=A build died::run {run['id']} has had no step in progress for {IDLE_S}s: "
              f"{'it would be' if look else 'it is'} force-cancelled")
        if look:
            continue
        done = gitio.gh(["api", "-X", "POST", f"repos/{repo}/actions/runs/{run['id']}/force-cancel"])
        if done.returncode:
            print(f"::error::run {run['id']} could not be ended: {done.stderr.strip()}")
            code = 1
        elif ended(repo, run["id"]):
            dispatch_pages.main([repo])
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
