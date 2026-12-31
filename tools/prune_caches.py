#!/usr/bin/env python3
"""Delete the Actions caches a newer one supersedes, so the repository's 10 GB cap holds.

    prune_caches.py newest KEY_PREFIX   # keep the newest cache whose key starts with KEY_PREFIX
    prune_caches.py families [PREFIX].. # keep the newest of each family (the key up to its 40-hex sha),
                                        # with PREFIXes only of the families that start with one
    prune_caches.py superseded KEY      # right after saving KEY: drop the family's older entries

Every restore takes the newest entry of its family, so the older ones only fill the cap.
A family is the key up to the commit sha it ends in (`seo-pages-<fingerprint>-<sha>`), or
up to the run id it ends in (`fetchers-state-<run id>`); the `ci-results` families are never
touched. A failed delete is reported and skipped: pruning never fails the job. Needs GH_TOKEN
and GITHUB_REPOSITORY, as `gh` does.

Why `superseded` exists. GitHub's 10 GB allowance is enforced by evicting the least recently
used entries. One build's saves are ~5.7 GB, saved under a new key per commit, so until the
build's last step deleted the older generation the repository held ~11.5 GB, and GitHub
evicted the entries touched least often: the small caches a daily or six-hourly workflow
restores (fetchers-state, fifteensquared, the blogs' posts, the ratings and blog-chain
states, smoke-night), which then ran cold. `superseded` runs the moment a save lands, so the
older generation is gone before the next family's upload begins and the peak is one
generation plus the largest entry, ~8 GB.

A row store (`row-cache-<sha>`, the deploy's) is the one save that may go itself. A push that moves the rows' code has
tests.yml save them at once (`row-cache-index-<sha>`), and the deploy of a commit before it, still running, saved the
old code's rows after: every restore takes the newest, so the next pushes made all ~111,000 index rows again (400 s
for 100, 2026-12-22 21:07). `superseded` deletes a store it has just saved when one of a later commit is there.

Three guards, because a deleted entry cannot be had back:
  * `superseded` deletes nothing unless KEY itself is listed (a save that failed or was
    skipped leaves the older entry as the only copy);
  * it keeps KEY and the newest of the family (a slower save of an older commit may land
    after a newer one), so at most two stay;
  * an entry restored within the last GRACE_SECONDS stays: a run starting up may still be
    downloading it. The end-of-run `families` prune, or the next save's, takes it then.
"""
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime

import gitio

KEEP_FAMILIES = ("ci-results",)
#: The largest entry (og-all, 2.2 GB) downloads in well under a minute. The build saves each family
#: 99 to 240 s after it restored the older entry (2026-12-16), so 300 s spared every one of them,
#: both generations stood at once (10.6 GB) and the small caches were evicted all the same.
GRACE_SECONDS = 90


def listing(*args):
    out = gitio.gh(["cache", "list", "-R", os.environ["GITHUB_REPOSITORY"], "--sort", "created_at", "--order", "desc",
                    "--json", "id,key,lastAccessedAt", *args], check=True).stdout
    return json.loads(out or "[]")


def family(key):
    """The key without what makes it one generation: its commit sha, else its run id (and attempt)."""
    fam = re.sub(r"[0-9a-f]{40}.*", "", key)
    return fam if fam != key else re.sub(r"-\d{9,}(-\d+)*$", "-", key)


def idle(cache, now, grace=GRACE_SECONDS):
    """True when nothing has restored `cache` in the last `grace` seconds (or its time is unknown)."""
    at = cache.get("lastAccessedAt")
    if not at:
        return True
    return (now - datetime.fromisoformat(at.replace("Z", "+00:00"))).total_seconds() >= grace


def stale_of_prefix(prefix, now=None):
    """Every cache under PREFIX but the newest (the listing is newest first); with `now`, not
    those restored in the last GRACE_SECONDS."""
    return [c["key"] for c in listing("--key", prefix, "--limit", "100")[1:] if now is None or idle(c, now)]


def stale_families(caches, now=None):
    """Every cache but the newest of its family, in `caches` order (newest first); with `now`,
    not those restored in the last GRACE_SECONDS."""
    seen = set()
    stale = []
    for c in caches:
        fam = family(c["key"])
        if fam.startswith(KEEP_FAMILIES):
            continue
        if fam in seen and (now is None or idle(c, now)):
            stale.append(c["key"])
        seen.add(fam)
    return stale


def superseded(caches, key, now):
    """The keys to delete once `key` is saved: its family's other entries but the newest, none
    when `key` is not among `caches` (newest first), and none restored in the last GRACE_SECONDS."""
    fam = family(key)
    if fam.startswith(KEEP_FAMILIES):
        return []
    members = [c for c in caches if family(c["key"]) == fam]
    if not any(c["key"] == key for c in members):
        return []
    keep = {key, members[0]["key"]}
    return [c["key"] for c in members if c["key"] not in keep and idle(c, now)]


#: The deploy's row stores, and the ones tests.yml saves of a commit that made every row again.
ROWS, ROWS_AHEAD = "row-cache-", "row-cache-index-"


def outrun(caches, key, committed):
    """Whether `key`, just saved, is a deploy's row store and one of a later commit's code is there already.
    `committed`: sha -> its commit time as ISO text, "" when unknown, which outruns nothing."""
    if family(key) != ROWS:
        return False
    mine = committed(key.removeprefix(ROWS))
    ahead = [c["key"].removeprefix(ROWS_AHEAD) for c in caches if family(c["key"]) == ROWS_AHEAD]
    return bool(mine) and any(committed(sha) > mine for sha in ahead)


def commit_time(sha):
    r = gitio.gh(["api", f"repos/{os.environ['GITHUB_REPOSITORY']}/commits/{sha}", "-q", ".commit.committer.date"])
    return r.stdout.strip() if r.returncode == 0 else ""


def delete(key):
    r = gitio.gh(["cache", "delete", key, "-R", os.environ["GITHUB_REPOSITORY"]])
    if r.returncode:
        print(f"prune_caches: could not delete {key}: {r.stderr.strip()}", file=sys.stderr)


def main(argv):
    try:
        now = datetime.now(UTC)
        if len(argv) == 3 and argv[1] == "newest":
            keys = stale_of_prefix(argv[2], now)
        elif len(argv) >= 2 and argv[1] == "families":
            asked = [("--key", prefix) for prefix in argv[2:]] or [()]
            keys = [key for only in asked for key in stale_families(listing(*only, "--limit", "200"), now)]
        elif len(argv) == 3 and argv[1] == "superseded":
            caches = listing("--key", family(argv[2]), "--limit", "100")
            keys = [argv[2]] if outrun(caches, argv[2], commit_time) else superseded(caches, argv[2], now)
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except subprocess.CalledProcessError as e:
        print(f"prune_caches: listing the caches failed: {e.stderr.strip()}", file=sys.stderr)
        return 0
    for key in keys:
        delete(key)
    print(f"prune_caches: deleted {len(keys)} superseded cache(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
