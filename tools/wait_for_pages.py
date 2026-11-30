#!/usr/bin/env python3
"""Check that tests.yml's render jobs uploaded their pages.

    python3 tools/wait_for_pages.py REPO RUN_ID ATTEMPT N

tests.yml renders the site's puzzle pages once, in N `pages` jobs (shard i of
N each), and uploads each shard's pages as the artifact pages-i. The `test`
job `needs` the render jobs, so every one of them has ended when this runs:
there is nothing to wait for, and no test shard holds a runner a render job
could be queued for. (Shards that started beside the renders and polled for
their artifacts could fill the account's concurrent-job cap and starve them.)

Exits 0 when all N artifacts exist. Otherwise exits 1, naming each `pages`
job that ended without its artifact and how it ended.
"""
import json
import subprocess
import sys


def gh(path, jq):
    out = subprocess.run(["gh", "api", "--paginate", "--jq", jq, path],
                         capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise RuntimeError(out.stderr.strip()[:300])
    return [json.loads(line) for line in out.stdout.splitlines() if line.strip()]


def look(repo, run_id, attempt, n):
    """(missing shard numbers, a message per `pages` job that did not succeed)."""
    names = set(gh(f"repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100", ".artifacts[] | .name | tojson"))
    missing = [i for i in range(n) if f"pages-{i}" not in names]
    if not missing:
        return [], []
    jobs = gh(f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100", ".jobs[] | tojson")
    bad = [f"{j['name']} ended {j['conclusion'] or j['status']} without its artifact"
           for j in jobs if j["name"].startswith("pages ") and j["conclusion"] != "success"]
    return missing, bad


def main(argv):
    repo, run_id, attempt, n = argv[0], argv[1], argv[2], int(argv[3])
    missing, bad = look(repo, run_id, attempt, n)
    if not missing:
        print(f"all {n} page shards uploaded")
        return 0
    for message in bad or [f"page shards {missing} have no artifact"]:
        print(f"::error::{message}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
