#!/usr/bin/env python3
# Do the burn's short commands read only what their one puzzle needs?
#
#     python3 tests/test_home_reads.py
#
# Each is started hundreds of times an hour on the home server. An answer must be the same as
# when the whole corpus, ledger or folder was read for it.
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import _path  # puts tools/ on sys.path
import code_reach
import ocr_remote
import provenance
import puzzle_integrity
import puzzle_paths
import row_cache
import scan_queue
import sharded_table
import solve_feedback
import solve_misses

tmp = Path(tempfile.mkdtemp())
NAME = "source_clue_wrong"


def whole(changed, data):
    """What update() writes when it reads every shard."""
    held = {p: sharded_table._read(p) for p in sharded_table.files(NAME, data)}
    rows = {k: v for part in held.values() for k, v in part.items()}
    rows.update(changed)
    sharded_table._save(NAME, {k: v for k, v in rows.items() if v is not None}, data, held)


def texts(data):
    return {p.name: p.read_text(encoding="utf-8") for p in sharded_table.files(NAME, data)}


# --- update() reads and writes the changed keys' shards alone, and says what the whole read said ---
start = {f"{pid}/{i}-across": ["a", "b", "why"]
         for pid in ("times-18749", "times-1", "azed-82", "times-18700") for i in (1, 5)}
for changed in ({"times-18749/1-across": None},                                   # one row of several
                {"azed-82/1-across": None, "azed-82/5-across": None},              # a shard's last rows: its file goes
                {"times-9999/3-down": ["x", "y", "z"], "azed-82/1-across": ["x", "y", "z"]},   # a new shard, a changed row
                {"times-1/1-across": ["a", "b", "why"]},                           # nothing changes
                {"times-1/9-down": None}):                                         # a key held nowhere
    one, two = Path(tempfile.mkdtemp(dir=tmp)), Path(tempfile.mkdtemp(dir=tmp))
    for d in (one, two):
        sharded_table.save(NAME, start, d)
    sharded_table.update(NAME, changed, one)
    whole(changed, two)
    assert texts(one) == texts(two), changed
data = Path(tempfile.mkdtemp(dir=tmp))
sharded_table.save(NAME, start, data)
other = sharded_table.folder(NAME, data) / f"{sharded_table.shard_of('azed-82')}.json"
other.write_text("not JSON")
written = sharded_table.update(NAME, {"times-18749/1-across": None}, data)
assert [p.name for p in written] == [f"{sharded_table.shard_of('times-18749')}.json"], written
assert other.read_text() == "not JSON", "another puzzle's shard is not read"
# A row an older rule left in another file is found and dropped, as it was.
data = Path(tempfile.mkdtemp(dir=tmp))
sharded_table.save(NAME, start, data)
stray = sharded_table.folder(NAME, data) / f"{sharded_table.shard_of('times-1')}.json"
stray.write_text(json.dumps({**sharded_table._read(stray), "times-18999/1-across": ["a", "b", "c"]}))
sharded_table.update(NAME, {"times-18999/1-across": None}, data)
assert "times-18999/1-across" not in sharded_table.load(NAME, data)

# --- listing() without a pass for the deleted files: a file gone from the disk is not listed ---
repo = Path(tempfile.mkdtemp(dir=tmp))
folder = repo / "puzzles" / "times" / "2020"
folder.mkdir(parents=True)
for n in ("times-1", "times-2", "times-3"):
    (folder / f"{n}.json").write_text(json.dumps({"id": n}))
(repo / "puzzles" / "times" / "2020-extra").mkdir()
(repo / "puzzles" / "times" / "2020-extra" / "times-5.json").write_text("{}")


def git(*args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)


git("init", "-q")
git("add", "-A")
git("commit", "-qm", "base")
(folder / "times-1.json").unlink()                       # tracked and gone
(folder / "times-2.json").write_text('{"id": "times-2", "edited": 1}')
(folder / "times-4.json").write_text("{}")               # not yet tracked
git("rm", "-q", "--cached", "puzzles/times/2020/times-3.json")   # out of the index, still here
real, puzzle_paths.PUZZLE_DIR = puzzle_paths.PUZZLE_DIR, repo / "puzzles"
try:
    listed = puzzle_integrity.listing()
    names = puzzle_integrity.published(listed)
finally:
    puzzle_paths.PUZZLE_DIR = real
want = [f"puzzles/times/2020/times-{n}.json" for n in (2, 3, 4)] + ["puzzles/times/2020-extra/times-5.json"]
assert sorted(listed) == sorted(want), listed
assert all(sha == puzzle_integrity._blob_sha(repo / n) for n, sha in listed.items())
assert names == sorted(want, key=lambda n: n.split("/")) == want, names

# --- the data files a stored row's code reads are followed once for a state of tools/, not once a process ---
code_reach.STORE = tmp / "reach"
real_reach, asked = row_cache.reach_past_derived, []
row_cache.reach_past_derived = lambda *a: asked.append(a) or real_reach(*a)
real_tree, code_reach._tree = code_reach._tree, lambda fresh=False: "one state of tools"
first = row_cache.data_files("fetch_puzzle", {"index_row"})
assert first and all(p.is_file() and p.parent.name == "data" for p in first), first
assert row_cache.data_files("fetch_puzzle", {"index_row"}) == first and len(asked) == 1
code_reach._tree = lambda fresh=False: "tools after an edit"
assert row_cache.data_files("fetch_puzzle", {"index_row"}) == first and len(asked) == 2, "an edit asks again"
row_cache.reach_past_derived, code_reach._tree = real_reach, real_tree

# --- a landed puzzle's log is kept without a stat of every log held, and the old ones still go, once a day ---
logs = solve_misses.LOGS = tmp / "logs"
logs.mkdir()
src = tmp / "run.txt"
src.write_text("its words")
ages = time.time() - (solve_misses.LOG_DAYS + 1) * 86400
for n in ("times-1", "times-2"):
    (logs / f"{n}.log").write_text("old")
    os.utime(logs / f"{n}.log", (ages, ages))
    solve_misses.keep_log("times-3", src)
    assert (logs / f"{n}.log").exists() == (n == "times-2"), "the second look is not due yet"
os.utime(logs / ".pruned", (ages, ages))
solve_misses.keep_log("times-3", src)
assert not (logs / "times-2.log").exists() and (logs / "times-3.log").read_text() == "its words"

# --- whether a reread was asked for already is read off the lists, never off a join of them made again ---
clues = [("1-across", "A clue (3)")]
before = {"id": "times-1", "clues": scan_queue.clue_key(clues), "why": ["printedClue"], "requestedAt": "2026-10-01"}
scan_queue.REQUESTS = tmp / "requests.jsonl"
scan_queue.SHARED_REQUESTS = tmp / "shared.jsonl"
scan_queue._SHARED_KEPT.clear()
scan_queue.source_of = lambda pid: ("filer", f"page of {pid}", {})


def joined():
    raise AssertionError("the lists were joined")


scan_queue._joined = joined
scan_queue.SHARED_REQUESTS.write_text(json.dumps(before) + "\n")
channel = sorted(provenance.OCR_CHANNELS)[0]
for pid, new in (("times-1", False), ("times-2", True), ("times-2", False)):
    got = scan_queue.request_reread({"id": pid, "source": {"retrievedFrom": channel}}, clues, ["printedClue"], one=True)
    assert bool(got) == new, (pid, got)
assert [json.loads(line)["id"] for line in scan_queue.REQUESTS.read_text().splitlines()] == ["times-2"]

# --- the grid search behind a refused solve's note runs where the applier's does ---
seen = []
solve_feedback.mend = lambda *a, search=None: seen.append(search) or ""
solve_feedback.main(["solve_feedback.py", "mend", "book-1", "fill", "verdict"])
assert seen == [ocr_remote.reconstruct], seen
print("test_home_reads: all passed")
