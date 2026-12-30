#!/usr/bin/env python3
"""Move a puzzle filed under the wrong number (and day) to the right one.

    python3 tools/renumber_puzzle.py OLD_ID NEW_ID [--date YYYY-MM-DD]
    e.g. python3 tools/renumber_puzzle.py ftcryptic-8534 ftcryptic-8533 --date 1994-08-16

git-moves the file into NEW_ID's place (the year folder of --date, else of the puzzle's date), sets its id, number
and date, and stages it with the renamed_ids.json row and every side list's rows (tools/renamed_ids.py --stage).
Hints, answers and solutions are the file's own and go with it. It refuses a NEW_ID that is filed: in a chain,
free the number first and COMMIT that move before the next, so git sees each as a rename.
"""
import argparse
import datetime
import json
import sys

import gitio
import json_merge
import puzzle_schema
import renamed_ids
import series

ROOT = renamed_ids.ROOT


def filed(pid):
    """The repo path of puzzle `pid` in HEAD or the index, else None. Reads the series folder's listing only."""
    name = series.parse_id(pid)[0]
    listed = gitio.out("ls-files", "--", f"puzzles/{name}/*/{pid}.json", repo=ROOT).split()
    return listed[0] if listed else None


def renumber(old, new, date=None):
    """Stage the move of `old` to `new`; returns the new path."""
    source = filed(old)
    if not source:
        raise SystemExit(f"renumber_puzzle: {old} is not filed")
    if filed(new):
        raise SystemExit(f"renumber_puzzle: {new} is filed; move it first and commit that")
    name, number = series.parse_id(new)
    if series.parse_id(old)[0] != name:
        raise SystemExit("renumber_puzzle: moves a number within one series")
    path = ROOT / source
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    day = date or puzzle["date"]
    datetime.date.fromisoformat(day)
    target = f"puzzles/{name}/{day[:4]}/{new}.json"
    (ROOT / target).parent.mkdir(parents=True, exist_ok=True)
    gitio.out("mv", "--sparse", source, target, repo=ROOT)
    puzzle.update(id=new, number=number, date=day)
    (ROOT / target).write_text(json_merge.puzzle_text(puzzle_schema.order(puzzle)), encoding="utf-8")
    gitio.out("add", "--sparse", "--", target, repo=ROOT)
    if renamed_ids.main(["--stage"]):
        raise SystemExit("renumber_puzzle: renamed_ids --stage failed")
    return target


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--date")
    args = ap.parse_args(argv)
    print(renumber(args.old, args.new, args.date))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
