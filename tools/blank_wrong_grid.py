#!/usr/bin/env python3
"""Blank the answers of a puzzle filed with another puzzle's grid, and pin that grid.

    python3 tools/blank_wrong_grid.py ID [ID ...] --reason "why"   # --reason applies to each

The clues stay (they are the puzzle's own); every answer goes and solutions.origin is "unsolved", as
d6db0423d8 did for 12 files. The wrong answers are recorded in tools/data/wrong_grids.json
(clue_answer_fit.pinned_misfit), so no filer or write (puzzle_integrity.check_new_misfit) puts them back.

apply_solution does the same to a held set its whole-grid fill shows to be another puzzle's
(apply_solution.foreign_grid), through blank_puzzle and pin here.
"""
import argparse
import json
import sys
from pathlib import Path

import clue_answer_fit
import shims
import json_merge
import puzzle_paths
import sharded_table
from groups import entry_id


def blank_puzzle(puzzle):
    """Take every answer off `puzzle`, in place, and call it unsolved. Returns {entry id: answer} removed."""
    wrong = {entry_id(e): e["solution"] for e in puzzle["entries"] if e.get("solution")}
    for e in puzzle["entries"]:
        e.pop("solution", None)
    if isinstance(puzzle.get("openGrid"), dict):
        puzzle["openGrid"].pop("words", None)       # a running text's (open_grid.sum_faults)
    puzzle["solutions"] = {**(puzzle.get("solutions") or {}), "origin": "unsolved"}
    return wrong


def pin(pid, reason, answers):
    """Record `answers` ({entry id: answer}) as a wrong grid's for `pid`, beside any already pinned.
    Returns the row `pid` had (None: none), for unpin."""
    held = clue_answer_fit.pins().get(pid)
    _write(pid, {"reason": reason, "answers": {**(held or {}).get("answers", {}), **answers}})
    return held


def unpin(pid, held):
    """Put `pid`'s row back as pin() found it."""
    _write(pid, held)


def _write(pid, row):
    path = clue_answer_fit.PINS_FILE
    sharded_table.update(path.stem, {pid: row}, path.parent)


def blank(pid, reason):
    path = puzzle_paths.find(pid)
    puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
    wrong = blank_puzzle(puzzle)
    if wrong:
        pin(pid, reason, wrong)
    json_merge.save_puzzle(path, puzzle)
    shims.write_shim(Path(path), puzzle)
    return len(wrong)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--reason", required=True)
    args = ap.parse_args(argv)
    for pid in args.ids:
        print(pid, blank(pid, args.reason))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
