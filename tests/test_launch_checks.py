#!/usr/bin/env python3
# Does the burn's launch window find a clues-only puzzle's file, and read it only as the record it is?
#
#     python3 tests/test_launch_checks.py
#
# A puzzle held as its clues alone (clues_only/<series>/<id>.json) is queued for a cold solve. Its path
# is that file when puzzles/ has none (else pool_launch skipped it, "no puzzle file in this tree"), and
# the checks that read a full puzzle's entries (misfiled, gridcut, quickset) do not run on it. An id
# with neither file gets an empty path.
import os
import sys
import tempfile
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import annotate_check
import clue_answer_fit
import clues_only
import clue_bag
import grid_halfturn
import launch_checks
import prereset_plan
import puzzle_paths
import quick_set_held
import unit_queue
from _check import got_want_below_repr as check, fails


class Idle:
    def __init__(self, name):
        pass

    def running(self, key):
        return False


asked = []


def refuser(name):
    def ask(*args, **kw):
        asked.append(name)
        return "refused"
    return ask


with tempfile.TemporaryDirectory() as tmp:
    filed = Path(tmp) / "filed.json"
    filed.write_text('{"id": "nation-1", "entries": []}', encoding="utf-8")
    held = Path(tmp) / "held.json"
    held.write_text('{"id": "nation-2"}', encoding="utf-8")
    puzzle_paths.find = lambda pid: filed if pid == "nation-1" else None
    clues_only.find = lambda pid, root=None: held if pid == "nation-2" else None
    clues_only.read = lambda pid, root=None: None
    unit_queue.Ledger = Idle
    clue_answer_fit.reviewed_ok = lambda: set()
    clue_answer_fit.neighbour_loader = lambda *a, **k: None
    clue_answer_fit.misfiled = refuser("misfiled")
    grid_halfturn.held = refuser("gridcut")
    quick_set_held.held = refuser("quickset")

    rows = list(launch_checks.lines_for(["nation-1", "nation-2", "nation-3"]))
    paths = {pid: why for pid, kind, why in rows if kind == "path"}
    check("a filed puzzle's path is its puzzles/ file", paths["nation-1"], str(filed))
    check("a clues-only id's path is its clues_only file", paths["nation-2"], str(held))
    check("an id with neither file has an empty path", paths["nation-3"], "")
    check("misfiled, gridcut and quickset ask of the filed puzzle only",
          sorted((pid, kind) for pid, kind, _ in rows if kind != "path"),
          [("nation-1", "gridcut"), ("nation-1", "misfiled"), ("nation-1", "quickset")])
    check("those checks were never run on the clues-only record", asked.count("gridcut"), 1)

    # The burn's window: every question off one read of the rows, and one that cannot be answered fails the window
    # (the shell then asks the single-id tools, the cold hold failing closed), never leaves an answer out.
    reads = []
    prereset_plan.fresh_rows_of = lambda ids: reads.append(ids) or {"nation-1": {"id": "nation-1"}}
    prereset_plan.cold_rows = lambda ids, rows=None: list(rows.values())
    prereset_plan.cold_held_many = lambda ids, rows: ["nation-2"]
    clue_bag.tail_ids = lambda ids, rows: [i for i in ids if i in rows]
    annotate_check.nothing_due_id = lambda pid: int(pid == "nation-3")
    said = [(pid, kind) for pid, kind, _ in launch_checks.burn_lines(["nation-1", "nation-2", "nation-3"])]
    check("the hold, the tails and what is done, before the checks", said[:3],
          [("nation-1", "tail"), ("nation-2", "cold"), ("nation-3", "done")])
    check("the checks follow", sorted(said[3:]), sorted((pid, kind) for pid, kind, _ in rows))
    check("the rows are read once", len(reads), 1)

    def broken(ids, rows):
        raise OSError("no index")
    prereset_plan.cold_held_many = broken
    try:
        failed = list(launch_checks.burn_lines(["nation-1"]))
    except OSError:
        failed = "raised"
    check("a hold that cannot be asked fails the whole window", failed, "raised")

sys.exit(1 if fails else 0)
