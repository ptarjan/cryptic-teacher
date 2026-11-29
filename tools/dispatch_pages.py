#!/usr/bin/env python3
"""Start pages.yml for the burn's puzzle pushes, once, when it is due.

    python3 tools/dispatch_pages.py OWNER/REPO [THIS_RUN_ID]

The burn's puzzle-only pushes do not start pages.yml (its push trigger
ignores their paths, as tests.yml's does). Their puzzles go live through
this: check.yml runs it on each such push, and pages.yml's last job runs it
when a run that shipped ends. It starts a run (workflow_dispatch, which
GITHUB_TOKEN may do) only when

  - master is ahead of the live commit (tools/last_deploy.py), and
  - no other run of pages.yml is unfinished: that run either builds master or
    newer, or ends with this same question, so a second one would only wait in
    the build's concurrency group to be replaced and shown cancelled.

validate checks every puzzle changed since the live commit, so one run covers
however many pushes landed. The reason is printed. A lookup that fails starts
the run: the build is the authority, and a call that cannot tell must not
leave puzzles unshipped.
"""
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
        return False, f"run {others[0]} has not finished; it ships master or asks again when it ends"
    deployed = last_deploy.deployed_by_run(repo) or last_deploy.last_deployed(repo)
    head = last_deploy.master_head(repo)
    if deployed == head:
        return False, f"master {head[:7]} is live"
    return True, f"master {head[:7]} is ahead of the live {deployed[:7] or 'site'}"


def main(argv):
    if len(argv) not in (1, 2):
        print(__doc__)
        return 2
    try:
        go, why = decide(argv[0], argv[1] if len(argv) == 2 else "")
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError, KeyError) as exc:
        go, why = True, f"could not tell ({exc}); starting a run"
    print(f"dispatch_pages: {'start' if go else 'skip'}: {why}")
    if go:
        subprocess.run(["gh", "workflow", "run", WORKFLOW, "--repo", argv[0], "--ref", "master"], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
