#!/usr/bin/env python3
# The composite actions the fetch and state jobs share (.github/actions): every call can
# run (the checkout holds the action, its inputs are known), a cache is saved under the
# prefix its job restores (a changed prefix starts the next run cold), and a missing seed
# asset fails blog-chain and only warns the fetchers.
#
#     python3 tests/test_ci_actions.py
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from _check import detailed_got as check, fails
from _workflow import REPO, expanded

WORKFLOWS = sorted(p.name for p in (REPO / ".github" / "workflows").glob("*.yml"))


def calls(name, action):
    """[(job, step)] of workflow `name` that call local action `action`."""
    jobs = yaml.safe_load((REPO / ".github" / "workflows" / name).read_text(encoding="utf-8"))["jobs"]
    return [(job, step) for job in jobs.values() for step in job.get("steps", [])
            if step.get("uses") == f"./.github/actions/{action}"]


SHARED = ("seed-cache", "publish-cache", "save-state")
for name in WORKFLOWS:
    expanded(name)  # raises on an input an action lacks, or a required one not given
    jobs = yaml.safe_load((REPO / ".github" / "workflows" / name).read_text(encoding="utf-8"))["jobs"]
    for job in jobs.values():
        steps = job.get("steps", [])
        if not any(s.get("uses") == f"./.github/actions/{a}" for s in steps for a in SHARED):
            continue
        for step in steps:
            sparse = step.get("with", {}).get("sparse-checkout")
            if sparse:  # a local action is read from the checkout
                check(f"{name}: the sparse checkout holds the actions", bool({".github", ".github/actions"} & set(sparse.split())), sparse)

seen = {}
for name in WORKFLOWS:
    for action in ("publish-cache", "save-state"):
        for job, step in calls(name, action):
            seen[action] = seen.get(action, 0) + 1
            with_ = step["with"]
            restores = [s["with"] for s in job["steps"] if s.get("uses", "").startswith("actions/cache/restore@")]
            if action == "save-state":
                key, path = with_["prefix"] + "${{ github.run_id }}", with_["path"]
            else:
                key, path = with_["key"], with_["folder"].replace("${{ env.CACHE_DIR }}", job["env"]["CACHE_DIR"])
            same = [r for r in restores if r["key"] == key]
            check(f"{name}: {key} is saved as it is restored", len(same) == 1, [r["key"] for r in restores])
            if same:
                check(f"{name}: {key} restores by its prefix", same[0]["restore-keys"].strip() + "${{ github.run_id }}" == key)
                check(f"{name}: {key} is saved from the restored paths", same[0]["path"].split() == path.split(), path)
            if with_.get("prune") not in (None, "newest", "superseded"):
                check(f"{name}: the prune deletes what was saved", key == with_["prune"] + "${{ github.run_id }}", with_["prune"])
check("the three fetchers publish", seen.get("publish-cache") == 3, seen)
check("and the state of ratings, blog-chain, ft-chain, blog-facts and daily-units' two is saved", seen.get("save-state") == 6, seen)

# A seed asset that is not there: the step itself, run with a gh that finds none.
SEED = yaml.safe_load((REPO / ".github/actions/seed-cache/action.yml").read_text(encoding="utf-8"))["runs"]["steps"][0]["run"]


def seed_without_asset(required, unless=""):
    with tempfile.TemporaryDirectory() as tmp:
        gh = Path(tmp) / "gh"
        gh.write_text("#!/bin/bash\nexit 0\n")
        gh.chmod(0o755)
        env = {"PATH": f"{tmp}:{os.environ['PATH']}", "GITHUB_REPOSITORY": "o/r", "GITHUB_OUTPUT": f"{tmp}/out",
               "ASSET": "x-seed.tgz", "FOLDER": f"{tmp}/cache", "REQUIRED": required, "UNLESS": unless}
        done = subprocess.run(["bash", "-eo", "pipefail", "-c", SEED], env=env, capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout.strip()


got = seed_without_asset("true")
check("a required seed that is missing fails", got == (1, "::error::no seed asset x-seed.tgz"), got)
got = seed_without_asset("false")
check("any other warns and goes on", got == (0, "::warning::no seed asset x-seed.tgz; starting from an empty cache"), got)
got = seed_without_asset("true", "/")
check("a folder already there seeds nothing", got == (0, ""), got)

wanted = {"blog-chain.yml": [True, True], "ft-chain.yml": [True], "blog-fetch.yml": [False], "fifteensquared-fetch.yml": [False],
          "telegraph-bucket.yml": [False], "daily-units.yml": [False], "burn-facts.yml": [False], "cross-check.yml": [True] * 4}
got = {name: [step["with"].get("required", False) for _, step in calls(name, "seed-cache")] for name in WORKFLOWS}
check("the chains and the cross-check require their seeds, the fetchers do not", {k: v for k, v in got.items() if v} == wanted, got)

sys.exit(1 if fails else 0)
