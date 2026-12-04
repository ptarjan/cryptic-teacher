#!/usr/bin/env python3
"""Start pages.yml for the burn's puzzle pushes, once, when it is due.

    python3 tools/dispatch_pages.py OWNER/REPO [THIS_RUN_ID [--after-build]]

The burn's puzzle-only pushes do not start pages.yml (its push trigger
ignores their paths, as tests.yml's does). Their puzzles go live through
this: check.yml runs it on each such push, and pages.yml's build job runs it
after its deploy (--after-build). It starts a run (workflow_dispatch, which
GITHUB_TOKEN may do) only when

  - master is ahead of the live commit (tools/last_deploy.py) and of every
    run that has uploaded its site and is deploying it, and
  - no other run of pages.yml is still waiting or building: that run builds
    master or newer, or asks this same question after its deploy, so a second
    one would only wait in the concurrency group to be replaced and shown
    cancelled.

One run goes at a time, so a run started here begins when the current one ends.

One exception: a run that went through the full annotation check does not
count as live until its deploy lands, so nothing is started before that.

validate checks every puzzle changed since the live commit, so one run covers
however many pushes landed. The reason is printed. A lookup that fails starts
the run: the build is the authority, and a call that cannot tell must not
leave puzzles unshipped.
"""
import subprocess
import sys

import last_deploy

WORKFLOW = "pages.yml"
#: The last step of the build job the site depends on (pages.yml).
SITE_UP_STEP = "Wait for the site checks"


def unfinished_runs(repo):
    """This workflow's runs that are queued, waiting or running."""
    runs = last_deploy.gh(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?per_page=30&exclude_pull_requests=true")
    return [r for r in runs.get("workflow_runs", []) if r["status"] != "completed"]


def unfinished_others(repo, run_id):
    """Ids of this workflow's runs that are queued, waiting or running, other than run_id."""
    return [r["id"] for r in unfinished_runs(repo) if str(r["id"]) != str(run_id)]


def run_state(repo, run_id):
    """(site_up, deployed, full) of a run, off its jobs: its build has uploaded
    the site, its Pages deploy succeeded, its annotation check ran in full."""
    jobs = last_deploy.gh(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100").get("jobs", [])

    def steps(*wanted):
        return any(st["name"] in wanted and st.get("conclusion") == "success"
                   for job in jobs if job["name"] == "build" for st in job.get("steps") or ())

    full = any(job["name"].startswith("annotate") and job.get("conclusion") != "skipped" for job in jobs)
    return steps(SITE_UP_STEP), steps("Deploy to Pages", "Deploy to Pages (retry)"), full


def decide(repo, run_id, after_build=False):
    """(go, reason). after_build: called from run_id's own build job, after its deploy steps."""
    shipping = []   # head shas of runs whose site is up and whose deploy has not landed
    for run in unfinished_runs(repo):
        mine = str(run["id"]) == str(run_id)
        if mine and not after_build:
            continue
        site_up, deployed, full = run_state(repo, run["id"])
        if not site_up and not mine:
            return False, f"run {run['id']} is still building; it ships master or asks again after its deploy"
        if deployed:
            continue
        if full:
            return False, f"run {run['id']} is deploying after a full check; the next run starts when it is live"
        shipping.append(run["head_sha"])
    deployed = last_deploy.deployed_by_run(repo) or last_deploy.last_deployed(repo)
    head = last_deploy.master_head(repo)
    if deployed == head:
        return False, f"master {head[:7]} is live"
    if head in shipping:
        return False, f"master {head[:7]} is being deployed by a run that has built it"
    return True, f"master {head[:7]} is ahead of the live {deployed[:7] or 'site'}"


def main(argv):
    after_build = argv[2:] == ["--after-build"]
    if len(argv) not in (1, 2) and not (after_build and len(argv) == 3):
        print(__doc__)
        return 2
    try:
        go, why = decide(argv[0], argv[1] if len(argv) >= 2 else "", after_build)
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError, KeyError) as exc:
        go, why = True, f"could not tell ({exc}); starting a run"
    print(f"dispatch_pages: {'start' if go else 'skip'}: {why}")
    if go:
        subprocess.run(["gh", "workflow", "run", WORKFLOW, "--repo", argv[0], "--ref", "master"], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
