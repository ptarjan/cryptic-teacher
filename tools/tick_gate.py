#!/usr/bin/env python3
"""Decide whether a scheduled tick of pages.yml has anything to do.

    python3 tools/tick_gate.py OWNER/REPO RUN_ID      # writes go=true|false to $GITHUB_OUTPUT

The burn's puzzle-only pushes do not start pages.yml (its push trigger ignores
their paths, as tests.yml's does). Their puzzles go live on the schedule
instead: each tick builds and deploys master when it is ahead of the live
commit (tools/last_deploy.py), and validate checks every puzzle changed since
that commit, however many pushes it spans. So a burst of pushes is one build,
started on a cadence a build can finish within, and not a stream of runs each
replaced by the next before it took a runner.

A tick says go=false, and every job after it is skipped, when

  - another run of this workflow has not finished: it is building the commit
    the next tick would, or newer, and a second one would only wait in the
    build's concurrency group to be replaced. The next tick looks again; or
  - master is not ahead of the live commit: nothing to ship.

The reason is printed. A lookup that fails is go=true: the build is the
authority, and a tick that cannot tell must not skip a deploy.
"""
import os
import subprocess
import sys

import last_deploy

WORKFLOW = "pages.yml"


def unfinished_others(repo, run_id):
    """Ids of this workflow's runs that are queued, waiting or running, other than run_id."""
    runs = last_deploy.gh(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?per_page=30&exclude_pull_requests=true")
    return [r["id"] for r in runs.get("workflow_runs", [])
            if r["status"] != "completed" and str(r["id"]) != str(run_id)]


def decide(repo, run_id):
    """(go, reason)."""
    others = unfinished_others(repo, run_id)
    if others:
        return False, f"run {others[0]} has not finished; the next tick looks again"
    deployed = last_deploy.deployed_by_run(repo) or last_deploy.last_deployed(repo)
    head = last_deploy.master_head(repo)
    if deployed == head:
        return False, f"master {head[:7]} is live"
    return True, f"master {head[:7]} is ahead of the live {deployed[:7] or 'site'}"


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        go, why = decide(*argv)
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError, KeyError) as exc:
        go, why = True, f"could not tell ({exc}); building"
    print(f"tick: {'build' if go else 'skip'}: {why}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(f"go={'true' if go else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
