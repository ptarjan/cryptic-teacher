#!/usr/bin/env python3
"""A commit still editing a ledger's file that origin has since cut into others.

    python3 tools/legacy_table.py PARENT COMMIT CTREE PATH...
    python3 tools/legacy_table.py --fold-stray NAME   # this tree's leftover one file

A burn tree on code from before tools/sharded_table.py sharded a table commits its rows
to tools/data/<name>.json. Once origin has deleted that file the replay (git merge-tree)
is a modify/delete conflict. Dropping the file would lose the commit's rows, so they are
folded in: the rows the commit added or changed against PARENT, and the keys it removed,
are applied to the shards of CTREE (the conflicted tree, which holds origin's shards), and
the one file is removed. Prints the new tree. Fails, printing nothing, when a PATH is not
a sharded table's file. A shard cut finer (sharded_table.PART) and so left without rows is
deleted the same way, and a commit still editing it is folded the same way.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import sharded_table
from json_merge import dump_lines


def git(*args, env=None, stdin=None, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True, input=stdin, check=check,
                       env={**os.environ, **(env or {})})
    return r.stdout


def rows_of(rev, rel):
    r = subprocess.run(["git", "show", f"{rev}:{rel}"], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else {}


def table_of_legacy(path):
    m = re.fullmatch(r"tools/data/(\w+?)(?:/[\w-]+)?\.json", path)
    return m.group(1) if m and sharded_table.sharded(m.group(1)) else None


def resolve(parent, commit, ctree, paths):
    names = [table_of_legacy(p) for p in paths]
    if not paths or None in names:
        return None
    idx = os.path.join(tempfile.mkdtemp(), "index")
    env = {"GIT_INDEX_FILE": idx}
    git("read-tree", ctree, env=env)
    held = {p: {} for p in paths}   # {file: its rows now}: a deleted PATH starts empty, whatever CTREE kept of it
    for path, name in zip(paths, names):
        old, new = rows_of(parent, path), rows_of(commit, path)
        changed = {k: v for k, v in new.items() if old.get(k) != v}
        for k in [*changed, *(k for k in old if k not in new)]:
            rel = f"tools/data/{name}/{sharded_table.shard_of(k)}.json"
            if rel not in held:
                held[rel] = rows_of(ctree, rel)
            if k in changed:
                held[rel][k] = changed[k]
            else:
                held[rel].pop(k, None)
    for rel, rows in held.items():
        if rows:
            sha = git("hash-object", "-w", "--stdin", stdin=dump_lines(rows)).strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{sha},{rel}", env=env)
        else:
            git("update-index", "--force-remove", "--", rel, env=env)
    return git("write-tree", env=env).strip()


def fold_stray(name):
    """The rows a run filed in this tree's one file of `name` after its last committed
    version, put into the tree's shards. The caller then removes the file."""
    rel = f"tools/data/{name}.json"
    stray = sharded_table.DATA / f"{name}.json"
    if not sharded_table.sharded(name) or not stray.is_file():
        return
    gone = git("log", "-1", "--format=%H", "--diff-filter=D", "--", rel).strip()
    base = rows_of(f"{gone}^", rel) if gone else {}
    if not base:
        return
    filed = {k: v for k, v in json.loads(stray.read_text(encoding="utf-8")).items() if base.get(k) != v}
    rows = sharded_table.load(name)
    new = {k: v for k, v in filed.items() if k not in rows}
    if new:
        sharded_table.update(name, new)
        print(f"legacy_table: {len(new)} rows of a stray {rel} moved into its shards")


if __name__ == "__main__":
    if sys.argv[1] == "--fold-stray":
        fold_stray(sys.argv[2])
        raise SystemExit(0)
    tree = resolve(*sys.argv[1:4], sys.argv[4:])
    if tree is None:
        raise SystemExit(1)
    print(tree)
