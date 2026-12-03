#!/usr/bin/env python3
"""Blank the answers of a puzzle filed with another puzzle's grid, and pin that grid.

    python3 tools/blank_wrong_grid.py ID [ID ...] --reason "why"   # --reason applies to each

The clues stay (they are the puzzle's own); every answer goes and solutions.origin is "unsolved", as
d6db0423d8 did for 12 files. The wrong answers are recorded in tools/data/wrong_grids.json
(clue_answer_fit.pinned_misfit), so no filer or write (puzzle_integrity.check_new_misfit) puts them back.
"""
import argparse
import json
import sys
from pathlib import Path

import clue_answer_fit
import fetch_puzzle
import puzzle_paths


def blank(pid, reason, pins):
    path = puzzle_paths.find(pid)
    puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
    wrong = {f"{e['number']}-{e['direction']}": e["solution"] for e in puzzle["entries"] if e.get("solution")}
    if wrong:
        pins[pid] = {"reason": reason, "answers": wrong}
    for e in puzzle["entries"]:
        e.pop("solution", None)
    puzzle["solutions"] = {**(puzzle.get("solutions") or {}), "origin": "unsolved"}
    Path(path).write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    fetch_puzzle.write_shim(Path(path), puzzle)
    return len(wrong)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--reason", required=True)
    args = ap.parse_args(argv)
    pins = clue_answer_fit.pins()
    for pid in args.ids:
        print(pid, blank(pid, args.reason, pins))
    clue_answer_fit.PINS_FILE.write_text(json.dumps(pins, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
