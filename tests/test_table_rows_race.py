#!/usr/bin/env python3
# A row filed in a shared correction table stays there whatever a sibling writes.
#
#     python3 tests/test_table_rows_race.py
#
# The burn runs many puzzles in one tree, each filing rows of source_clue_wrong,
# source_answer_wrong, setter_error and blog_disagree. A writer that read a table, and wrote it
# back whole, took out the rows filed in between, in its own shard and every other
# (12-10: times-23246, 20193, 22276, 24375: filed, then "clue changed under an annotation").
# tests/test_annotate_filed_rows.py holds annotate_check's own filing to it.
import _path  # puts tools/ on sys.path
import json
import multiprocessing
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import discard_clue_rows
import json_merge
import merge_held_rows
import own_rows
import sharded_table
from _check import indented as check, fails

TOOLS = Path(sharded_table.__file__).resolve().parent


ROW = ["as served", "as printed", "why"]
#: What a sibling files meanwhile: one in the writer's shard, one in another.
SIBLING = {"times-20127/1-across": ROW, "times-22317/7-down": ROW}


def seed(data):
    sharded_table.save("source_clue_wrong", {"times-20193/3-down": ROW, "times-20100/1-across": ROW}, data)


def held(data, name="source_clue_wrong"):
    return set(sharded_table.load(name, data))


def file_many(name, data, start, n):
    start.wait()
    for i in range(10):
        sharded_table.update(name, {f"times-{20000 + 400 * n + i}/1-across": ROW}, data)


with tempfile.TemporaryDirectory() as tmp:
    # Every process files ten rows at once, in a sharded table and a one-file one.
    for name in ("source_clue_wrong", "setter_error"):
        ctx = multiprocessing.get_context("fork")
        start = ctx.Barrier(6)
        procs = [ctx.Process(target=file_many, args=(name, Path(tmp), start, n)) for n in range(6)]
        for p in procs:
            p.start()
        for p in procs:
            p.join()
        check(f"six puzzles filing at once in {name} lose no row", len(held(tmp, name)) == 60)

with tempfile.TemporaryDirectory() as tmp:
    seed(tmp)
    sharded_table.update("source_clue_wrong", {"times-20193/3-down": None, **SIBLING}, tmp)
    check("update() drops a row given as None and leaves the others",
          held(tmp) == {"times-20100/1-across", *SIBLING})
    check("changes() is what turns one table into another",
          sharded_table.changes({"a": 1, "b": 2, "c": 3}, {"a": 1, "b": 4, "d": 5}) == {"c": None, "b": 4, "d": 5})

# A discarded run's rows go; a row filed while they were being judged does not.
with tempfile.TemporaryDirectory() as tmp:
    seed(tmp)
    real = discard_clue_rows.shown_texts

    def shown_texts(pid):
        sharded_table.update("source_clue_wrong", SIBLING, tmp)
        return {}
    discard_clue_rows.shown_texts = shown_texts
    try:
        gone = discard_clue_rows.drop_unshown("times-20193", tmp)
    finally:
        discard_clue_rows.shown_texts = real
    check("a discard takes its own puzzle's row and no sibling's",
          gone == ["3-down"] and held(tmp) == {"times-20100/1-across", *SIBLING})

with tempfile.TemporaryDirectory() as tmp:
    tree = Path(tmp)
    data = tree / "tools" / "data"
    shard = f"tools/data/source_clue_wrong/{sharded_table.shard_of('times-20193')}.json"

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=tree, check=True,
                       capture_output=True)
    sharded_table.save("source_clue_wrong", {"times-20100/1-across": ROW}, data)
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "base")

    # own_rows revert: a sibling filing while it works waits its turn.
    seed(data)
    threads = []
    real = own_rows._head, own_rows.TOOLS, own_rows.FETCHER, own_rows.splice, own_rows.git, own_rows._lists

    def head(rel):
        if rel == shard:
            threads.append(threading.Thread(target=sharded_table.update, args=("source_clue_wrong", SIBLING, data)))
            threads[-1].start()
            threads[-1].join(0.5)   # done by then only when nothing holds it off
        return real[0](rel)
    own_rows._head, own_rows.TOOLS, own_rows.FETCHER = head, tree / "tools", Path(__file__)
    own_rows.splice, own_rows._lists = (lambda base, donor, pid: base), (lambda *pids: ())
    own_rows.git = lambda *args, **kw: "{}"   # source_rows.py's and setter_error.json's text at HEAD
    (data / "setter_error.json").write_text("{}")
    (data / "wrong_grids.json").write_text("{}")
    try:
        own_rows.revert("times-20193")
    finally:
        own_rows._head, own_rows.TOOLS, own_rows.FETCHER, own_rows.splice, own_rows.git, own_rows._lists = real
    for t in threads:
        t.join()
    check("a revert takes its own puzzle's row and no sibling's",
          len(threads) == 1 and held(data) == {"times-20100/1-across", *SIBLING})

    # The sync's merge of origin's rows into a copy the runs go on filing in.
    sharded_table.save("source_clue_wrong", {"times-20100/1-across": ROW, "times-20200/2-down": ROW}, data)
    git("commit", "-qam", "origin's new row")
    sharded_table.save("source_clue_wrong", {"times-20100/1-across": ROW, "times-20193/3-down": ROW}, data)
    real, merges = merge_held_rows.three_way, []

    def three_way(path, head, work):
        merged = real(path, head, work)
        if not merges:
            sharded_table.update("source_clue_wrong", SIBLING, data)
        merges.append(path)
        return merged
    merge_held_rows.three_way = three_way
    was, cwd, sharded_table.DATA = sharded_table.DATA, os.getcwd(), data
    os.chdir(tree)
    try:
        merge_held_rows.merge_file(shard)
    finally:
        os.chdir(cwd)
        sharded_table.DATA = was
        merge_held_rows.three_way = real
    check("a row filed while a sync merges its shard stays, and the merge is done over it",
          len(merges) == 2 and held(data) == {"times-20100/1-across", "times-20200/2-down", "times-20193/3-down", *SIBLING})

# The version a copy grew from is told from the one the sync moved off, no version parsed that cannot be nearer.
with tempfile.TemporaryDirectory() as d:
    real = merge_held_rows.moved_from, merge_held_rows.versions, merge_held_rows.parse, merge_held_rows.merged_there
    parsed, there = [], False

    def text(*ids):
        return json.dumps(dict.fromkeys(ids, 1))

    def grew_from(was, *versions):
        parsed.clear()
        merge_held_rows.moved_from = lambda path: was
        merge_held_rows.versions = lambda path, head: [head, *versions]
        merge_held_rows.parse = lambda t: (parsed.append(t), json.loads(t))[1]
        merge_held_rows.merged_there = lambda: there
        return merge_held_rows.common_version("x", text("a", "b", "c"), {"a": 1, "b": 1, "new": 1})
    try:
        old = [text("a", *map(str, range(n))) for n in range(9)]
        check("a copy with a row of its own grew from the version the sync moved off", grew_from(text("a", "b"), *old) == text("a", "b"))
        check("and no other is parsed", len(parsed) == 1)
        near = text("a", "b", "new")
        check("one that holds more of the copy is still found", grew_from(text("a", "b"), *old, near) == near)
        there = True
        check("none is read when the last sync's merge ended", grew_from(text("a", "b"), *old, near) == text("a", "b") and len(parsed) == 1)
        there = False
        check("with no such version the oldest of the nearest is", grew_from(None, text("a", "b"), text("a")) == text("a", "b"))
    finally:
        merge_held_rows.moved_from, merge_held_rows.versions, merge_held_rows.parse, merge_held_rows.merged_there = real

# What the last merge ended on is noted, and trusted while the tree has only had commits of its own since.
with tempfile.TemporaryDirectory() as d:
    cwd = os.getcwd()
    os.chdir(d)

    def run(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()

    def commit():
        run("commit", "-q", "--allow-empty", "-m", "x")
        run("update-ref", "ORIG_HEAD", "HEAD")
        merge_held_rows.merged_there.cache_clear()
        return run("rev-parse", "HEAD")
    try:
        run("init", "-q")
        run("update-ref", merge_held_rows.MASTER, commit())
        check("with no merge on record the versions are looked at", not merge_held_rows.merged_there())
        merge_held_rows.main([])
        check("after one the tree's last commit is trusted", merge_held_rows.merged_there())
        commit()
        check("the tree's own commits since do not change that", merge_held_rows.merged_there())
        run("update-ref", merge_held_rows.MASTER, commit())
        check("a move onto origin with no merge after it does", not merge_held_rows.merged_there())
        merge_held_rows.main([])
        check("until the next merge", merge_held_rows.merged_there())
    finally:
        os.chdir(cwd)

# A shard deleted or cut down in the tree by code that knew another layout comes back at the sync.
with tempfile.TemporaryDirectory() as d:
    tree, cwd, was = Path(d), os.getcwd(), sharded_table.DATA
    data = tree / "tools" / "data"
    rel = "tools/data/source_answer_wrong/tls-00-2.json"
    rows = {"tls-639/3-down": ROW, "tls-640/2-down": ROW}
    (tree / "puzzles").mkdir()
    for pid in ("tls-639", "tls-640"):
        (tree / "puzzles" / f"{pid}.json").write_text("{}\n")
    sharded_table.save("source_answer_wrong", rows, data)
    os.chdir(tree)
    sharded_table.DATA = data

    def run(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)

    def merged(left):
        """The shard after a sync over the tree's copy `left` (None: deleted)."""
        if left is None:
            (tree / rel).unlink()
        else:
            (tree / rel).write_text(json_merge.dump_lines(left))
        merge_held_rows.merge_file(rel)
        return sharded_table.load("source_answer_wrong", data)

    try:
        run("init", "-q")
        run("add", "-A")
        run("commit", "-qm", "base")
        check("a deleted shard comes back whole", merged(None) == rows)
        check("so do the rows a shard made anew lacks", merged({"tls-639/3-down": ROW}) == rows)
        (tree / "puzzles" / "tls-640.json").write_text('{"a": 1}\n')
        check("a row the run writing its puzzle dropped stays dropped",
              merged({"tls-639/3-down": ROW}) == {"tls-639/3-down": ROW})
        check("a deleted shard brings a busy puzzle's row back too", merged(None) == rows)
        (tree / "puzzles" / "tls-639.json").write_text('{"a": 1}\n')
        check("a shard whose every puzzle is being written stays deleted", merged(None) == {})
    finally:
        os.chdir(cwd)
        sharded_table.DATA = was

# save() puts back a whole table as it was read: no tool calls it.
callers = [p.name for p in sorted(TOOLS.glob("*.py")) if p.name != "sharded_table.py"
           and re.search(r"\bsharded_table\.save\(", p.read_text(encoding="utf-8"))]
check(f"every tool files rows through sharded_table.update {callers or ''}", not callers)

sys.exit(1 if fails else 0)
