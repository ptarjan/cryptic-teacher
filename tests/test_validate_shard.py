#!/usr/bin/env python3
# The deploy's full annotation check runs as shards (`--shard i/n`), a runner
# each. Every puzzle must be checked by exactly one: the shards are disjoint,
# their union is the whole corpus, the split does not move between runs, and
# a malformed or mixed-up --shard is refused rather than checking nothing.
#
#     python3 tests/test_validate_shard.py
import os
import sys

os.chdir(os.path.join(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"), ".."))
sys.path[:0] = ["tools"]
import puzzle_paths, validate_annotations as va

paths = puzzle_paths.puzzle_files()
assert len(paths) > 1000, f"test_validate_shard: only {len(paths)} puzzles"
for n in (1, 4, 7):
    parts = [va.shard_slice(paths, (i, n)) for i in range(n)]
    seen = [p for part in parts for p in part]
    assert len(seen) == len(set(seen)), f"shards of {n} overlap"
    assert set(seen) == set(paths), f"shards of {n} do not cover every puzzle"
    if n > 1:
        assert all(len(part) > len(paths) // n // 2 for part in parts), f"shards of {n} are lopsided"
assert va.shard_slice(paths, (1, 4)) == va.shard_slice(list(paths), (1, 4)), "split is not stable"
assert va.shard_of("x", 4) == va.shard_of("x", 4)

assert va.take_shard_arg(["--shard", "2/4"]) == ([], (2, 4))
assert va.take_shard_arg(["--unscoped"]) == (["--unscoped"], None)
for bad in (["--shard"], ["--shard", "4/4"], ["--shard", "a/b"]):
    try:
        va.take_shard_arg(bad)
    except SystemExit:
        continue
    raise AssertionError(f"{bad} was accepted")
for argv in (["--shard", "0/4", "--tighten"], ["--shard", "0/4", "123"]):
    try:
        va.main(argv)
    except SystemExit:
        continue
    raise AssertionError(f"{argv} was accepted")
# The ratchet --tighten writes. A full run saw every puzzle; a run given ids saw
# only those, so it may only LOWER their allowances and leaves the rest alone.
fields = list(va.BACKLOG_MARKERS)
f0, f1 = fields[0], fields[1]
zero = {f: 0 for f in fields}
allowed = {f0: {"a-1": 5, "a-2": 3, "a-3": 2}, f1: {"a-1": 1}}   # the other fields have no list yet
seen = {"a-1": {**zero, f0: 2, f1: 4}, "a-2": {**zero, f0: 9}, "a-4": {**zero, f0: 7}}

full = va.ratchet_backlog(seen, allowed, True)
assert full[f0] == {"a-1": 2, "a-2": 3, "a-4": 7}, full[f0]   # min(); new puzzle recorded; unseen a-3 dropped
assert full[f1] == {"a-1": 1}
assert set(full) == set(fields), "a full run records every field"

part = va.ratchet_backlog(seen, allowed, False)
assert part[f0] == {"a-1": 2, "a-2": 3, "a-3": 2}, part[f0]   # lowered, never raised; a-3 kept verbatim; a-4 not added
assert part[f1] == {"a-1": 1}, part[f1]                       # observed 4 > allowed 1: the tighter cap stays
assert set(part) == {f0, f1}, "a scoped run adds no field the file lacks"
assert va.ratchet_backlog({"a-2": dict(zero)}, allowed, False)[f0] == {"a-1": 5, "a-3": 2}   # drained to 0: entry leaves

# One failing puzzle in a named --tighten must not stop the record for the sound
# ones, and its own ceilings must not move; a full --tighten that fails writes nothing.
import io
from contextlib import redirect_stdout
from pathlib import Path

good, bad = Path("good-1.json"), Path("bad-1.json")
reports = {good: ("", ("good-1", {**zero, f0: 1}), False), bad: ("bad-1: FAIL\n", ("bad-1", {**zero, f0: 0}), True)}
written = []
saved = (va.resolve_puzzle, va.check_all, va.load_backlog, va.write_backlog, va.puzzle_files)
va.resolve_puzzle = lambda a: Path(a + ".json")
va.check_all = lambda paths, corpus, allowed, requeue=(): iter([reports[p] for p in paths])
va.load_backlog = lambda: {f0: {"good-1": 3, "bad-1": 2}}
va.write_backlog = lambda observed, allowed, full: written.append((dict(observed), full))
va.puzzle_files = lambda: [good, bad]
try:
    out = io.StringIO()
    with redirect_stdout(out):
        code = va.main(["--tighten", "good-1", "bad-1"])
    assert code == 1, "a failing puzzle still fails the run"
    assert written == [({"good-1": reports[good][1][1]}, False)], written   # bad-1 left out, so its ceiling stays
    assert "left out, still failing (1): bad-1" in out.getvalue(), out.getvalue()
    written.clear()
    with redirect_stdout(io.StringIO()):
        va.main(["--tighten"])
    assert written == [], "a failing full --tighten records nothing"
finally:
    va.resolve_puzzle, va.check_all, va.load_backlog, va.write_backlog, va.puzzle_files = saved

# The full check's workers: every path's report, in order; and one that is killed (a runner out of memory) ends the check
# with an error, where a multiprocessing.Pool waited for its answers until the job's time was up.
import signal
from concurrent.futures.process import BrokenProcessPool

many = [Path(f"p-{i}.json") for i in range(va.POOL_MIN + 5)]
saved = va.check_one, os.environ.get("VALIDATE_JOBS")
os.environ["VALIDATE_JOBS"] = "2"
try:
    va.check_one = lambda path, corpus, allowed, requeue=(): (path.stem, None, False)
    assert [text for text, _, _ in va.check_all(many, [], {})] == [p.stem for p in many]
    va.check_one = lambda path, corpus, allowed, requeue=(): (
        os.kill(os.getpid(), signal.SIGKILL) if path == many[100] else (path.stem, None, False))
    try:
        list(va.check_all(many, [], {}))
    except BrokenProcessPool:
        pass
    else:
        raise AssertionError("a killed worker's puzzles were passed over")
finally:
    va.check_one = saved[0]
    os.environ.pop("VALIDATE_JOBS") if saved[1] is None else os.environ.update(VALIDATE_JOBS=saved[1])

print(f"test_validate_shard: ok ({len(paths)} puzzles)")
