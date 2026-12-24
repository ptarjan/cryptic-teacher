#!/usr/bin/env python3
# Does a clue list find the grid on file that prints its lengths, is that grid taken only when the answers
# cross in it, and does a refused solve stay unbought until there is a grid to show it?
#
#     python3 tests/test_known_grids.py
import json
import os
import tempfile
from pathlib import Path

tmp = Path(tempfile.mkdtemp())
os.environ["FAILED_INPUTS_FILE"] = str(tmp / "ledger.json")

import _path  # puts tools/ on sys.path
import clues_only
import failed_inputs
import known_grids as kg
import reconstruct_grid
import solve_feedback
import solve_packet

GRID = ("...", ".#.", "...")
WORDS = {"across": ["CAT", "TEN"], "down": ["COT", "TIN"]}


def record(across=(3, 3), down=(3, 3), pid="book-999999"):
    light = lambda n, i: {"clue": {"text": f"Clue {i} here", **({"enumeration": str(n)} if n else {})},
                          **({"length": n} if n else {})}
    return {"id": pid, "dimensions": {"cols": 3, "rows": 3},
            "clues": {"across": [light(n, i) for i, n in enumerate(across)], "down": [light(n, i) for i, n in enumerate(down)]}}


# --- a line of the library is its grid, the half of an upside-down-same one and the whole of any other
for grid in (GRID, ("..#", "...", "..."), ("#.", "..", ".#")):
    assert kg.decode(kg.encode(grid), len(grid[0]), len(grid)) == grid, grid
# --- the lengths are the ones the numbering gives
for grid in (GRID, ("#.#...", "......", "...#.#")):
    lights = reconstruct_grid.lights_from_grid(grid)
    want = tuple(tuple(n for _, d, n in sorted(lights) if d == way) for way in ("across", "down"))
    assert kg.lengths_of(grid) == want, (kg.lengths_of(grid), want)

kg.DIR = tmp / "grids"
kg.DIR.mkdir()


def library(*grids):
    (kg.DIR / "3x3.txt").write_text("".join(kg.encode(g) + "\n" for g in grids))
    kg._library.cache_clear()


searched = []
clues_only._search = lambda *a, **k: searched.append(a) or (None, "the search found no grid")
library(GRID)

# --- answers that cross in the known grid take it with no search; ones that clash never do
assert clues_only.derive_grid(record(), WORDS) == (list(GRID), None) and not searched
wrong = {"across": ["CAT", "TEN"], "down": ["COT", "TIP"]}
grid, why = clues_only.derive_grid(record(), wrong)
assert grid is None and "no grid" in why and searched, (grid, why)
assert kg.clashes(GRID, wrong) == [(1, 2, 1, 2)]
assert kg.clashes(GRID, {"across": ["CAT"], "down": ["COT", "TIN"]}) is None, "a missing answer is no fit"
lines, found = solve_feedback._clashes(record(), wrong)
assert found and "TEN" in lines[0] and "TIP" in lines[0], lines

# --- a count the page lost may be any length; two grids that share the lengths name neither
assert kg.for_record(record(across=(3, None))) == GRID
assert kg.for_record(record(across=(3, 2))) is None
twin = ("...", "...", "...")
assert len(kg.matches((3, None, None), (3, 3, 3), 3, 3)) == 0
library(GRID, twin)
assert kg.for_record(record()) == GRID, "the twin prints other lengths"

# --- the solver is shown the grid and its crossings, and nothing of the kind without one
packet = solve_packet.clues_only_packet(record())
assert "  .#." in packet and "crosses 1=D1.1 3=D2.1" in packet, packet
assert "crosses" not in solve_packet.clues_only_packet(record(across=(2, 2)))

# --- page text read into the list is found by the grid the list has without it
stray = record()
stray["clues"]["down"].insert(1, {"clue": {"text": "hotels"}})
assert clues_only.stray_light(stray) == ("down", 1)
assert clues_only.stray_light(record()) is None
assert clues_only.stray_light(record(across=(3, None))) is None, "a clue that lost its count is a clue"
stray["clues"]["down"][1]["clue"]["text"] = "Small falcon that did wonders for Arthur"
assert clues_only.stray_light(stray) is None, "a clue that lost its count"
stray["clues"]["down"][1]["clue"]["text"] = "See 4"
assert clues_only.stray_light(stray) is None

# --- a solve no grid held is due again for a grid it was not shown, and for no code change
clues_only.read = lambda pid, root=None: record() if pid == "book-999999" else None
failed_inputs.input_hash = lambda pid, held=None: "same"
failed_inputs.committed = lambda pid: None
row = {"puzzle": "same", "code": "old", "date": "2026-01-01",
       "reason": "no single grid holds these answers: the search ran out of budget"}
assert failed_inputs.due("solve", "book-999999", row), "a grid on file it was never shown"
assert not failed_inputs.due("solve", "book-999999", {**row, "grid": kg.encode(GRID)}), "it was shown that grid"
library()
assert not failed_inputs.due("solve", "book-999999", row), "changed code alone buys no second solve"
assert failed_inputs.due("solve", "book-999999", {**row, "puzzle": "other"}), "its clues changed"
library(GRID)
failed_inputs.main.__globals__["sys"].argv = ["failed_inputs.py", "record", "solve", "book-999999", "--judged",
                                              "--reason", row["reason"]]
failed_inputs.main()
assert json.loads((tmp / "ledger.json").read_text())["solve"]["book-999999"]["grid"] == kg.encode(GRID)
print("known grids: all checks passed")
