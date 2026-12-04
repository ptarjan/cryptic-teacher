#!/usr/bin/env python3
"""Rows one job made are found, not made again, by a job that takes them
(row_cache.MADE_ENV, row_cache.take), and a `pages` job waits only for a
running job that has yet to upload its rows (tools/row_share.py).

    python3 tests/test_row_share.py
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["CT_JOBS"] = "1"
import _path  # puts tools/ on sys.path
import code_reach
import puzzle_paths
import row_cache
import row_share
import shape_queue

fails = []


def check(what, got, want):
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


tmp = Path(tempfile.mkdtemp())
puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
row_cache._blobs = lambda paths, listed=None: {p: p.read_text() for p in paths}
row_cache._blob_sha = lambda p: p.read_text()
code_reach.key = lambda *a, **k: "code"
row_cache._data_salt = lambda *a, **k: ""
files = []
for n in ["a-1", "b-2", "c-3", "d-4"]:
    f = puzzle_paths.PUZZLE_DIR / "2020" / f"{n}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(n)
    files.append(f)
made = []


def parse(path):
    made.append(path.stem)
    return path.stem


def run(store, paths):
    row_cache.STORE = tmp / store
    made.clear()
    return row_cache.cached_map("row_cache", parse, paths), sorted(made)


# Two jobs, each with a store of its own, make half the rows each.
out = tmp / "out"
out.mkdir()
for i in (0, 1):
    os.environ[row_cache.MADE_ENV] = str(out / f"rows-{i}.sqlite")
    run(f"job{i}.sqlite", files[i::2])
del os.environ[row_cache.MADE_ENV]
row_cache.STORE = tmp / "job2.sqlite"
row_share.take(out)
check("a job that took both halves makes no row", run("job2.sqlite", files), (["a-1", "b-2", "c-3", "d-4"], []))
files[1].write_text("b-2 edited")
check("a taken row is not used for a file that changed", run("job2.sqlite", files)[1], ["b-2"])
row_share.take(tmp / "nothing")  # a run whose rows were all stored uploads none


def job(name, status, upload=None):
    return {"name": name, "status": status,
            "steps": [] if upload is None else [{"name": row_share.UPLOAD, "status": upload}]}


jobs = [job("pages 0", "in_progress", "queued"),       # this job
        job("pages 1", "in_progress", "in_progress"),  # uploading
        job("pages 2", "in_progress"),                 # just started: no steps listed yet
        job("pages 3", "in_progress", "completed"),    # uploaded, or skipped with warm rows
        job("pages 4", "queued"),                      # no runner: waiting for it could deadlock
        job("pages 5", "completed", "queued"),         # died before its upload
        job("generated files are current", "in_progress")]
check("only a running job with its upload ahead is waited for", row_share.making(jobs, "0"), ["pages 1", "pages 2"])

root = Path(__file__).resolve().parent.parent
check("the upload step is in tests.yml by the name waited for",
      (root / ".github/workflows/tests.yml").read_text(encoding="utf-8").count(f"- name: {row_share.UPLOAD}\n"), 1)

# A corpus-wide pass stats the repair queue's shards once, not once a puzzle.
shape_queue.PATH = tmp / "queue"
shape_queue.PATH.mkdir()
(shape_queue.PATH / "times-1.json").write_text('[{"id": "times-1#1a", "reason": "x"}]')
stats, stamp = [], shape_queue.stamp
shape_queue.stamp = lambda: stats.append(1) or stamp()
with shape_queue.steady():
    got = [shape_queue.listed_ids("times-1") for _ in range(5)]
check("the queue answers inside steady()", got, [(("1a", "x"),)] * 5)
check("and its files are looked at once", len(stats), 1)
(shape_queue.PATH / "times-1.json").write_text("[]")
check("after steady() an edit is seen", shape_queue.listed_ids("times-1"), ())

for f in fails:
    print("FAIL", f)
print("row sharing: " + ("FAILED" if fails else "ok"))
sys.exit(bool(fails))
