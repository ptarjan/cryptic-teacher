#!/usr/bin/env python3
"""A commit editing a ledger shard that origin has since cut finer keeps its rows
(tools/legacy_table.py), and every shard is PART puzzle numbers wide."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import legacy_table
import sharded_table

ROOT = Path(__file__).resolve().parent.parent

fails = 0


def same(what, got, want):
    global fails
    if got != want:
        fails += 1
        print(f"FAIL {what}: got {got!r}, want {want!r}")


same("part 0 keeps the bucket's name", sharded_table.shard_of("telegraph-10007/1-down"), "telegraph-02")
same("a later part is numbered", sharded_table.shard_of("telegraph-13336/1-down"), "telegraph-02-13")
same("times buckets are 1000 wide", sharded_table.shard_of("times-18749/3-down"), "times-18-2")

os.chdir(tempfile.mkdtemp())
for k in ("AUTHOR", "COMMITTER"):
    os.environ[f"GIT_{k}_NAME"] = os.environ[f"GIT_{k}_EMAIL"] = "t"


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()


def commit(files):
    """A commit holding just `files` {path: rows}."""
    git("rm", "-rq", "--cached", "--ignore-unmatch", ".")
    for path, rows in files.items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(rows))
        git("add", path)
    return git("commit-tree", git("write-tree"), "-m", "x")


git("init", "-q")
D = "tools/data/source_clue_wrong/"
OLD = D + "telegraph-02.json"
A, B, C, NEW1, NEW2 = ("telegraph-13300/1-down", "telegraph-13301/1-down", "telegraph-13600/1-down",
                       "telegraph-13302/1-down", "telegraph-10001/1-down")
base = {A: ["a"], B: ["b"], C: ["c"]}
parent = commit({OLD: base})
edit = {A: ["a2"], C: ["c"], NEW1: ["n1"], NEW2: ["n2"]}      # A changed, B dropped, two added
mine = commit({OLD: edit})
# What the replay leaves: origin's finer shards, and the commit's own copy of the deleted file.
ctree = commit({OLD: edit, D + "telegraph-02-13.json": {A: ["a"], B: ["b"]}, D + "telegraph-02-14.json": {C: ["c"]}})
tree = legacy_table.resolve(parent, mine, ctree, [OLD])
got = {p: json.loads(git("show", f"{tree}:{p}")) for p in git("ls-tree", "-r", "--name-only", tree).splitlines()}
same("each row is in the shard its id picks", got,
     {OLD: {NEW2: ["n2"]}, D + "telegraph-02-13.json": {A: ["a2"], NEW1: ["n1"]}, D + "telegraph-02-14.json": {C: ["c"]}})
same("a file of no sharded table is refused", legacy_table.resolve(parent, mine, ctree, ["tools/data/other/x.json"]), None)

# The same edit where origin's part 0 still has rows, so the replay merged clean into it (12-21, telegraph-13609).
mine = git("commit-tree", f"{mine}^{{tree}}", "-p", parent, "-m", "x")
clean = commit({OLD: {**edit, "telegraph-10002/1-down": ["o"]}, D + "telegraph-02-13.json": {A: ["a"], B: ["b"]},
                D + "telegraph-02-14.json": {C: ["newer"]}})
tree = legacy_table.rehome(mine, clean)
got = {p: json.loads(git("show", f"{tree}:{p}")) for p in git("ls-tree", "-r", "--name-only", tree).splitlines()}
same("a clean replay's rows go to their own shards, an unchanged one dropped", got,
     {OLD: {"telegraph-10002/1-down": ["o"], NEW2: ["n2"]}, D + "telegraph-02-13.json": {A: ["a2"], NEW1: ["n1"]},
      D + "telegraph-02-14.json": {C: ["newer"]}})
same("a tree with nothing misfiled is kept as it is", legacy_table.rehome(mine, tree), git("rev-parse", tree))

print("legacy_table: all checks passed" if not fails else f"legacy_table: {fails} FAILED")
sys.exit(1 if fails else 0)
