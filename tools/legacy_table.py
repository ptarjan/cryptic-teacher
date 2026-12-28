#!/usr/bin/env python3
"""A commit still editing a ledger's file that origin has since cut into others.

    python3 tools/legacy_table.py PARENT COMMIT CTREE PATH...
    python3 tools/legacy_table.py --rehome COMMIT TREE   # a replay that merged clean
    python3 tools/legacy_table.py --fold-stray NAME   # this tree's leftover one file

A burn tree on code from before tools/sharded_table.py sharded a table commits its rows
to tools/data/<name>.json. Once origin has deleted that file the replay (git merge-tree)
is a modify/delete conflict. Dropping the file would lose the commit's rows, so they are
folded in: the rows the commit added or changed against PARENT, and the keys it removed,
are applied to the shards of CTREE (the conflicted tree, which holds origin's shards), and
the one file is removed. Prints the new tree. Fails, printing nothing, when a PATH is not
a sharded table's file. A shard cut finer (sharded_table.PART) and so left without rows is
deleted the same way, and a commit still editing it is folded the same way.

A shard cut finer that keeps some rows (part 0, "telegraph-02") conflicts with nothing: an old
commit's rows for the other parts merge into it clean, in the wrong file (12-21: telegraph-13609,
telegraph-13654). So push_puzzle_commit.sh sends every replayed tree touching these tables through
--rehome, which prints the tree with those rows in the files their ids pick.
"""
import json
import os
import re
import sys
import tempfile

import gitio
import sharded_table
from json_merge import dump_lines


TABLE_DIRS = [f"tools/data/{n}/" for n in sharded_table.SHARDED]


def git(*args, env=None, **how):
    return gitio.out(*args, env={**os.environ, **(env or {})}, **how)


def rows_of(rev, rel):
    r = gitio.run("show", f"{rev}:{rel}")
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else {}


def table_of_legacy(path):
    m = re.fullmatch(r"tools/data/(\w+?)(?:/[\w-]+)?\.json", path)
    return m.group(1) if m and sharded_table.sharded(m.group(1)) else None


def resolve(parent, commit, ctree, paths):
    names = [table_of_legacy(p) for p in paths]
    if not paths or None in names:
        return None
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
    return write_rows(ctree, held)


def write_rows(tree, held):
    """TREE with each file of HELD {path: rows} written, or removed when it has no rows."""
    env = {"GIT_INDEX_FILE": os.path.join(tempfile.mkdtemp(), "index")}
    git("read-tree", tree, env=env)
    for rel, rows in held.items():
        if rows:
            sha = git("hash-object", "-w", "--stdin", input=dump_lines(rows)).strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{sha},{rel}", env=env)
        else:
            git("update-index", "--force-remove", "--", rel, env=env)
    return git("write-tree", env=env).strip()


def rehome(commit, tree):
    """TREE, COMMIT's replay, with no row of a table file COMMIT touched outside the shard its id
    picks: rows COMMIT changed or removed are changed or removed there. Any other misfiled row
    is an old copy, dropped, where its own shard has the key, and else moves there: a tree on the old
    rule pushed it, and this is the only copy."""
    held = {}
    touched = git("diff-tree", "--no-commit-id", "--name-only", "-r", f"{commit}^", commit, "--", *TABLE_DIRS).split()
    for path in touched:
        folder = os.path.dirname(path)

        def rel_of(key):
            return f"{folder}/{sharded_table.shard_of(key)}.json"

        old, new = rows_of(f"{commit}^", path), rows_of(commit, path)
        if path not in held:
            held[path] = rows_of(tree, path)
        for k in {**old, **new}:
            rel = rel_of(k)
            if rel == path or old.get(k) == new.get(k):
                continue
            if rel not in held:
                held[rel] = rows_of(tree, rel)
            if k in new:
                held[rel][k] = new[k]
            else:
                held[rel].pop(k, None)
        for k in [k for k in held[path] if rel_of(k) != path]:
            row, rel = held[path].pop(k), rel_of(k)
            if old.get(k) != new.get(k):
                continue   # COMMIT's own, dealt with above
            if rel not in held:
                held[rel] = rows_of(tree, rel)
            held[rel].setdefault(k, row)
    changed = {rel: rows for rel, rows in held.items() if rows != rows_of(tree, rel)}
    return write_rows(tree, changed) if changed else tree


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
    if sys.argv[1] == "--rehome":
        print(rehome(*sys.argv[2:4]))
        raise SystemExit(0)
    tree = resolve(*sys.argv[1:4], sys.argv[4:])
    if tree is None:
        raise SystemExit(1)
    print(tree)
