"""fa.solved: the reading of a window read again in this process (a page's second pass over its windows, the chosen window's read with its
picks) is not made twice though the file holds another window's: a held reading comes back as the file's would, the file and the crop file
left as the recomputation leaves them, and a reading the stale checks refuse is read anew. Recognisers and page are stubbed: pure."""
import collections
import json
import tempfile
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
    # the picture that wins differs with the window's enumerations: the crop file says which
    calls.append(dict(enums or {}))
    crop = fa.solution_crop(sol, sol["number"])
    crop.parent.mkdir(parents=True, exist_ok=True)
    crop.write_bytes(b"png:" + json.dumps(sorted(map(str, (enums or {}).items()))).encode())
    return {"1-across": "A" * len(calls)}, {"blocks": 1.0}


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
fa._SOLVED_HELD.clear()
grid = ["..", ".."]
a_enums, b_enums = {(1, "across"): "5"}, {(1, "across"): "6"}
crop = fa.solution_crop(sol, 7)
file = fa.CROPS / "solution_reads" / "1933-05-17_7.json"

first_a = fa.solved(sol, grid, enums=a_enums)
first_b = fa.solved(sol, grid, enums=b_enums)
same("two windows' enumerations are two reads", 2, len(calls))
same("the file holds the last window's reading", json.loads(file.read_text())["answers"], first_b[0])
crop_b = crop.read_bytes()
again_b = fa.solved(sol, grid, enums=b_enums)
same("the file's own window is read from the file", (2, first_b), (len(calls), again_b))
again_a = fa.solved(sol, grid, enums=a_enums)
same("the window read before is not read twice", 2, len(calls))
same("it gives the reading the first read gave", first_a, again_a)
same("the file is left as the recomputation leaves it", json.loads(file.read_text())["answers"], first_a[0])
same("the crop file is left as the recomputation leaves it", b"png:" + json.dumps(sorted(map(str, a_enums.items()))).encode(), crop.read_bytes())
same("another window's crop file was another picture", True, crop.read_bytes() != crop_b)
stale["on"] = True
fa.solved(sol, grid, enums=b_enums)
same("a held reading the checks call stale is read anew", 3, len(calls))
stale["on"] = False
# a reading held for another key (grid) is not this one's
fa.solved(sol, ["..", ".#"], enums=a_enums)
same("another grid is another reading", 4, len(calls))
# the held readings are bounded
for i in range(fa.SOLVED_HELD_KEEP + 5):
    fa.solved(sol, grid, enums={(1, "across"): str(10 + i)})
same("held readings are bounded", True, len(fa._SOLVED_HELD) <= fa.SOLVED_HELD_KEEP)
print("ok" if not fails else f"{fails} FAILED")
raise SystemExit(1 if fails else 0)
