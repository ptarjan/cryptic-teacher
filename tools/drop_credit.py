"""A dropped copy waits for its credit.

    python3 tools/drop_credit.py PARENT ONTO COMMIT TREE

A puzzle folded into its original is two changes: the original gains the print
in `source.reprintedIn`, and the copy is deleted. They are separate commits,
so a push that leaves the original out (a conflict, a red check) must leave
the deletion out too, or the print is credited nowhere and the copy's hints are
gone (12-27: six Canberra copies). tools/push_puzzle_commit.sh asks this of
each commit that deletes a puzzle: TREE is COMMIT replayed onto ONTO. Prints
TREE with every such deletion, and its rows of tools/data/, as ONTO has them,
and exits 0; exits 3 with nothing printed when that leaves no puzzle change of
COMMIT's to publish.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

import gitio
import reapply_annotation

git = gitio.out
HELD_ALL = 3


def credits(source, pid):
    """Whether the puzzle file `source` (bytes, or None) credits the print `pid` in its source.reprintedIn."""
    if source is None:
        return False
    series, _, number = pid.rpartition("-")
    held = (json.loads(source).get("source") or {}).get("reprintedIn") or ()
    return any(r.get("series") == series and str(r.get("number")) == number for r in held)


def puzzle_id(path):
    return os.path.basename(path)[:-5]


def orphaned(wanted, got, changed, deleted, repo=None):
    """{deleted puzzle path: the path that should credit it} for each of `deleted` that a file of `changed` credits at
    `wanted` (the run's own version) and not at `got` (what is going out)."""
    files = [p for p in changed if p.startswith("puzzles/") and p.endswith(".json") and p not in deleted]
    if not deleted or not files:
        return {}
    was = gitio.blobs([f"{wanted}:{p}" for p in files], repo=repo)
    now = gitio.blobs([f"{got}:{p}" for p in files], repo=repo)
    out = {}
    for gone in deleted:
        pid = puzzle_id(gone)
        for path, want, have in zip(files, was, now):
            if credits(want, pid) and not credits(have, pid):
                out[gone] = path
    return out


def names(*args):
    return [p for p in git(*args).split("\n") if p]


def main(argv):
    parent, onto, commit, tree = argv
    deleted = names("diff-tree", "-r", "--no-renames", "--diff-filter=D", "--name-only", parent, commit,
                    "--", "puzzles/")
    # Everything the run changed up to this commit: the credit is usually an earlier commit than the drop.
    since = git("merge-base", "origin/master", commit).strip()
    changed = names("diff-tree", "-r", "--no-renames", "--name-only", since, commit, "--", "puzzles/")
    held = orphaned(commit, tree, changed, deleted)
    if not held:
        print(tree)
        return 0
    for gone, path in held.items():
        print(f"drop_credit: {gone} is kept: {path} does not credit it in what is being pushed", file=sys.stderr)
    own = names("diff-tree", "-r", "--no-renames", "--name-only", parent, commit, "--", "puzzles/")
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": os.path.join(tmp, "index")}
        git("read-tree", tree, env=env)
        for gone in held:
            entry = git("ls-tree", onto, "--", gone).split()
            if entry:
                git("update-index", "--add", "--cacheinfo", f"{entry[0]},{entry[2]},{gone}", env=env)
        kept = git("write-tree", env=env).strip()
    if all(git("rev-parse", "--verify", "-q", f"{kept}:{p}", check=False)
           == git("rev-parse", "--verify", "-q", f"{onto}:{p}", check=False) for p in own):
        return HELD_ALL
    pids = {puzzle_id(p) for pair in held.items() for p in pair}
    rows = reapply_annotation.origin_rows(parent, onto, commit, kept, lambda k: k.split("/", 1)[0] in pids)
    print(reapply_annotation.with_files(kept, rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
