"""A file made on a GitHub runner for the home server to read: the one commit of a branch of its own.

`publish(branch, path, message)` on the runner; `fetch(branch, name, kept)` at home. Nothing merges such a branch.
"""
import subprocess
import urllib.request
from pathlib import Path

import json_merge

REPO = Path(__file__).resolve().parent.parent


def _git(*args, data=None):
    return subprocess.run(["git", *args], cwd=REPO, input=data, capture_output=True, text=True, check=True).stdout


def publish(branch, path, message):
    """Push `path` as `branch`'s one commit, which has no parent: only the newest is wanted."""
    blob = _git("hash-object", "-w", str(Path(path).resolve())).strip()
    tree = _git("mktree", data=f"100644 blob {blob}\t{Path(path).name}\n").strip()
    commit = _git("commit-tree", tree, "-m", message).strip()
    _git("push", "-q", "--no-verify", "--force", "origin", f"{commit}:refs/heads/{branch}")


def fetch(branch, name, kept):
    """The bytes of `branch`'s file `name`, also written to `kept`. Over HTTP by the commit's name, so that no git
    object of it stays in the clone. Raises when it cannot be had."""
    said = _git("ls-remote", "origin", f"refs/heads/{branch}").split()
    if not said:
        raise OSError(f"no branch {branch}")
    slug = "/".join(_git("remote", "get-url", "origin").strip().removesuffix(".git").replace(":", "/").split("/")[-2:])
    with urllib.request.urlopen(f"https://raw.githubusercontent.com/{slug}/{said[0]}/{name}", timeout=60) as r:
        data = r.read()
    Path(kept).parent.mkdir(parents=True, exist_ok=True)
    json_merge.write_atomic(kept, data, sync=False)
    return data
