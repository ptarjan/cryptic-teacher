#!/usr/bin/env python3
"""Bring a CI fetch cache's seed asset up to the cache as it stands.

    refresh_seed.py fifteensquared-seed.tgz /tmp/cryptic-downloads/fifteensquared

A fetch workflow (fifteensquared-fetch.yml, blog-fetch.yml, telegraph-bucket.yml) keeps
its raw fetch cache in actions/cache, and when the cache has been evicted (the repository's
10 GB of caches is shared with the site build, whose caches are large) it starts again from
the seed asset <name>-seed.tgz of the draft release ci-cache-seeds. A seed that never moves
falls further behind with every eviction: the run after one refetches everything fetched
since the seed was made and uploads it again as "new" for cache-sync to sort out. So a run
that had to seed calls this once its fetch is done, and the next eviction starts from here.

The seed is a working copy for the runners, not the archive: the media disk is that, and
cache-sync keeps every copy CI ever uploaded there. The asset is replaced by the cache that
grew out of it, never removed first: the new copy is uploaded beside it as next-<name>, the
old one deleted, and the new one renamed. The seed steps accept next-<name> too, so a
refresh stopped between the delete and the rename still seeds the next run, and the next
refresh finishes the rename. A refresh that fails leaves a seed in place and warns; it
never fails the job. Needs GH_TOKEN and GITHUB_REPOSITORY, as `gh` does.
"""
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

TAG = "ci-cache-seeds"


def api(*args):
    out = subprocess.run(["gh", "api", *args], capture_output=True, text=True, check=True).stdout
    return json.loads(out) if out.strip() else None


def seed_release(releases):
    """The ci-cache-seeds release out of a /releases listing, or None."""
    return next((r for r in releases if r["tag_name"] == TAG), None)


def upload(release, name, path):
    """Upload `path` as the asset `name` of `release`. -> the new asset."""
    url = release["upload_url"].split("{", 1)[0] + "?name=" + name
    req = urllib.request.Request(url, data=path.read_bytes(), method="POST", headers={
        "Authorization": f"Bearer {os.environ['GH_TOKEN']}", "Content-Type": "application/gzip",
        "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=600) as reply:
        return json.load(reply)


def refresh(name, cache_dir):
    repo = os.environ["GITHUB_REPOSITORY"]
    release = seed_release(api(f"repos/{repo}/releases?per_page=100") or [])
    if release is None:
        print(f"::warning::no {TAG} release; {name} not refreshed")
        return
    staged = f"next-{name}"
    names = {a["name"] for a in release["assets"]}
    for a in release["assets"]:
        if a["name"] == staged:  # left by a refresh that stopped halfway
            if name in names:
                api("-X", "DELETE", f"repos/{repo}/releases/assets/{a['id']}")
            else:  # it stopped between the delete and the rename: finish that first
                api("-X", "PATCH", f"repos/{repo}/releases/assets/{a['id']}", "-f", f"name={name}")
                release = seed_release(api(f"repos/{repo}/releases?per_page=100") or [])
    with tempfile.TemporaryDirectory() as tmp:
        tgz = Path(tmp) / name
        with tarfile.open(tgz, "w:gz") as tar:
            tar.add(cache_dir, arcname=".")
        new = upload(release, staged, tgz)
        size = tgz.stat().st_size
    for a in release["assets"]:
        if a["name"] == name:
            api("-X", "DELETE", f"repos/{repo}/releases/assets/{a['id']}")
    api("-X", "PATCH", f"repos/{repo}/releases/assets/{new['id']}", "-f", f"name={name}")
    print(f"{name} refreshed from {cache_dir} ({size} bytes)")


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        refresh(argv[1], argv[2])
    except (subprocess.CalledProcessError, OSError, KeyError, ValueError) as err:
        detail = getattr(err, "stderr", "") or err
        print(f"::warning::{argv[1]} not refreshed, the old seed stays: {detail}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
