"""fa.solved_spill / solved_unspill: a read that ends deferred for the model (its first pass) leaves the readings it holds, and the finishing
pass, a process of its own, takes them back instead of reading each window's grid anew. Same answers, the same file and crop file left as
the recomputation leaves them; stale readings are read anew; spills are bounded and swept. read_solution and page are stubbed: pure."""
import collections
import contextlib
import json
import os
import tempfile
import time
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


tmp = Path(tempfile.mkdtemp())
fa.CROPS = tmp / "crops"
d = tmp / "1933-05-17"
d.mkdir()
(d / "leaf_0001.jpg").write_bytes(b"x" * 10)
sol = {"dir": d, "leaf": 1, "box": (0, 0, 10, 10), "number": 7}
calls = []


def read_solution(img, sol, grid, above=False, lean=False, enums=None):
    calls.append(dict(enums or {}))
    crop = fa.solution_crop(sol, sol["number"])
    crop.parent.mkdir(parents=True, exist_ok=True)
    crop.write_bytes(b"png:" + json.dumps(sorted(map(str, (enums or {}).items()))).encode())
    return {"1-across": "".join(sorted(str(v) for v in (enums or {}).values())) or "A"}, {"blocks": 1.0}


stale = {"on": False}
fa._SOLVED_CODE[:] = ["code"]
fa.page = lambda d, leaf: None
fa.read_solution = read_solution
fa.reframed = lambda img, sol, grid, above, lean, enums, answers, stats: (answers, stats)
fa.few_unsure = lambda answers, stats, grid: (answers, stats)
for name in ("ranked_stale", "blurred_stale", "lettered_stale", "printed_stale", "guessed_stale", "clash_stale", "reframe_stale",
             "latticed_stale", "raw_stale", "softy_stale", "second_vote_stale", "joint_stale", "strip_stale", "matched_stale",
             "fitted_stale", "owned_stale", "own_window_stale"):
    setattr(fa, name, lambda *a, **k: stale["on"])
grid = ["..", ".."]
a_enums, b_enums, c_enums = {(1, "across"): "5"}, {(1, "across"): "6"}, {(1, "across"): "7"}
crop = fa.solution_crop(sol, 7)
file = fa.CROPS / "solution_reads" / "1933-05-17_7.json"

# The first pass: three windows read, the file holds the last one's.
fa._SOLVED_HELD.clear()
first = {n: fa.solved(sol, grid, enums=e) for n, e in (("a", a_enums), ("b", b_enums), ("c", c_enums))}
same("first pass: three reads", 3, len(calls))
fa.solved_spill()
spilled = sorted(p.name for p in fa.solved_spill_dir().iterdir())
same("three readings spilled, each by file and key", 3, len(spilled))
same("the spill names the puzzle's file", True, all(n.startswith("1933-05-17_7.") for n in spilled))

# What a recomputation of window a leaves, for comparison: a fresh process with nothing spilled.
for p in fa.solved_spill_dir().iterdir():
    p.rename(p.with_name(p.name + ".kept"))
fa._SOLVED_HELD.clear()
del calls[:]
recomputed = fa.solved(sol, grid, enums=a_enums)
same("recomputation reads", 1, len(calls))
want_file, want_crop = file.read_text(), crop.read_bytes()
for p in fa.solved_spill_dir().iterdir():
    if p.name.endswith(".kept"):
        p.rename(p.with_name(p.name[:-len(".kept")]))

# The finishing pass: another process (nothing held), the file holds window c's reading from the first pass.
fa._SOLVED_HELD.clear()
del calls[:]
fa.solved(sol, grid, enums=c_enums)  # puts the file as the first pass left it (served by the file or the spill)
file.write_text(json.dumps({"key": "other"}))
crop.write_bytes(b"png:somethingelse")
got_a = fa.solved(sol, grid, enums=a_enums)
same("finishing pass: window a is not read again", [], calls)
same("the reading is the one the recomputation gives", recomputed, got_a)
same("the file is left as the recomputation leaves it", want_file, file.read_text())
same("the crop file is left as the recomputation leaves it", want_crop, crop.read_bytes())
got_b = fa.solved(sol, grid, enums=b_enums)
same("window b too", ([], first["b"]), (calls, got_b))
left = sorted(p.name for p in fa.solved_spill_dir().iterdir())
same("a spill taken back is gone", 0, len([n for n in left if n.endswith(".json")]))

# A reading the stale checks refuse is read anew, as one held in this process is.
fa._SOLVED_HELD.clear()
del calls[:]
fa.solved_spill()  # nothing held: no spill
fa._SOLVED_HELD[(str(file), "x")] = ("{}", None)
fa._SOLVED_HELD.clear()
fa.solved(sol, grid, enums=a_enums)
n0 = len(calls)
fa.solved_spill()
fa._SOLVED_HELD.clear()
stale["on"] = True
fa.solved(sol, grid, enums=a_enums)
same("a spilled reading the checks call stale is read anew", n0 + 1, len(calls))
stale["on"] = False
# Another grid is another key: the spill does not serve it.
fa._SOLVED_HELD.clear()
n1 = len(calls)
fa.solved(sol, ["..", ".#"], enums=a_enums)
same("another grid is another reading", n1 + 1, len(calls))

# A torn or foreign spill file is no reading.
fa._SOLVED_HELD.clear()
for p in fa.solved_spill_dir().iterdir():
    p.write_text("{not json")
n2 = len(calls)
fa.solved(sol, grid, enums=b_enums)
same("an unreadable spill is read anew", n2 + 1, len(calls))

# Bounded: held readings stay within SOLVED_HELD_KEEP when many spills are taken back; spills unused for SOLVED_SPILL_AGE are swept.
fa._SOLVED_HELD.clear()
for i in range(fa.SOLVED_HELD_KEEP + 5):
    fa.solved(sol, grid, enums={(1, "across"): str(20 + i)})
fa.solved_spill()
same("spills are at most the held readings", True, len(list(fa.solved_spill_dir().glob("*.json"))) <= fa.SOLVED_HELD_KEEP)
old = fa.solved_spill_dir() / "old.json"
old.write_text("{}")
os.utime(old, (time.time() - fa.SOLVED_SPILL_AGE - 60,) * 2)
fa.solved_spill()
same("an unused spill is swept", False, old.exists())
fa._SOLVED_HELD.clear()
for i in range(fa.SOLVED_HELD_KEEP + 5):
    fa.solved(sol, grid, enums={(1, "across"): str(20 + i)})
same("held readings stay bounded", True, len(fa._SOLVED_HELD) <= fa.SOLVED_HELD_KEEP)

# read_unit spills when the process went without the model (deferred), also when the run raises, and not otherwise.
ran, spilled_at = [], []
fa.ledger_of = lambda cache, paper, ledger=None: "ledger"
fa.scan_queue.held = lambda *a, **k: False
fa.scan_queue.source_lock = lambda ledger, rel: contextlib.nullcontext(True)
fa.solved_spill = lambda: spilled_at.append(len(ran))


boom = {"on": False}


def run(*a, **k):
    ran.append(1)
    if boom["on"]:
        raise RuntimeError("boom")


fa._run = run
missed = {"on": False}
fa.vlm.missed = lambda: missed["on"]
paper = collections.namedtuple("P", "key")("p")
fa.read_unit(paper, "e/1")
same("a read that never went without the model leaves no spill", [], spilled_at)
missed["on"] = True
fa.read_unit(paper, "e/1")
same("a read deferred for the model spills once its run is over", [2], spilled_at)
boom["on"] = True
try:
    fa.read_unit(paper, "e/1")
    same("the run's error reaches the caller", True, False)
except RuntimeError:
    same("a run that raises spills too", [2, 3], spilled_at)
print("ok" if not fails else f"{fails} FAILED")
raise SystemExit(1 if fails else 0)
