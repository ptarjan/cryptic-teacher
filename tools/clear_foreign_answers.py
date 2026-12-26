#!/usr/bin/env python3
"""Blank the answers a puzzle holds that are another puzzle's of its series at the same lights.

Run by hand, when puzzle_integrity.foreign_answers names lights to blank.

    python3 tools/clear_foreign_answers.py PLAN.json            # count only
    python3 tools/clear_foreign_answers.py PLAN.json --apply    # write

PLAN is a list of {"id", "owner", "lights": [{"direction", "x", "y", "length", "answer"}]}: the lights to blank in
each puzzle (puzzle_integrity.foreign_answers names them). A light is blanked only while it still holds the word the
plan names, and a file whose answers a person or a model gave (solutions.hand, .model, .blog) is left alone. Removal
only, through clear_weak_fills.clear (its annotation goes with it): no answer is ever written here. The written file
passes the same gate every write does.
"""
import json
import sys
from pathlib import Path

import puzzle_paths
from clear_weak_fills import clear
from fetch_puzzle import write_puzzle_file
from puzzle_io import read_puzzle_file
from groups import entry_id


def lights_to_clear(puzzle, lights):
    """The entry ids of `puzzle` the plan's `lights` name and that still hold the planned word."""
    sol = puzzle.get("solutions") or {}
    if any(k in sol for k in ("hand", "model", "blog")):
        return []
    want = {(l["direction"], l["x"], l["y"], l["length"]): l["answer"] for l in lights}
    out = []
    for e in puzzle["entries"]:
        pos = e.get("position") or {}
        if e.get("solution") and want.get((e.get("direction"), pos.get("x"), pos.get("y"), e.get("length"))) == e["solution"]:
            out.append(entry_id(e))
    return out


def main(argv):
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    plan = json.loads(Path(argv[0]).read_text())
    apply = "--apply" in argv[1:]
    done = removed = 0
    for item in plan:
        path = puzzle_paths.find(item["id"])
        if not path:
            continue
        puzzle = read_puzzle_file(path)
        ids = lights_to_clear(puzzle, item["lights"])
        if not ids:
            continue
        new, annotated = clear(puzzle, set(ids))
        done += 1
        removed += len(ids)
        print(f"{item['id']}: {len(ids)} lights of {item['owner']}'s{' (annotated: ' + ', '.join(annotated) + ')' if annotated else ''}")
        if apply:
            write_puzzle_file(path, new)
    print(f"clear_foreign_answers: {removed} answers of {done} puzzles {'cleared' if apply else 'to clear'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
