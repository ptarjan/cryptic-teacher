#!/usr/bin/env python3
"""Move a puzzle filed under the wrong number (and day) to the right one.

    python3 tools/renumber_puzzle.py OLD_ID NEW_ID [--date YYYY-MM-DD]
    e.g. python3 tools/renumber_puzzle.py ftcryptic-8534 ftcryptic-8533 --date 1994-08-16

git-moves the file into NEW_ID's place (the year folder of --date, else of the puzzle's date), sets its id, number
and date, and stages it with the renamed_ids.json row and every side list's rows (tools/renamed_ids.py --stage).
A puzzle out of a book goes to the paper's own number the same way (book-31044 listener-3098): its `source` is
then the paper's (provenance.stamp), with no book block. Hints, answers and solutions are the file's own and go with it. It refuses a NEW_ID that is filed: in a chain,
free the number first and COMMIT that move before the next, so git sees each as a rename.

    python3 tools/renumber_puzzle.py --swap A B   # each of two filed under the other's number and day

A swap exchanges the two puzzles' ids, numbers and dates and their side lists' rows. Both ids stay live, so it
adds no renamed_ids.json row.
"""
import argparse
import datetime
import json
import sys

import gitio
import json_merge
import provenance
import puzzle_schema
import renamed_ids
import series

ROOT = renamed_ids.ROOT


def filed(pid):
    """The repo path of puzzle `pid` in HEAD or the index, else None. Reads the series folder's listing only."""
    name = series.parse_id(pid)[0]
    listed = gitio.out("ls-files", "--", f"puzzles/{name}/*/{pid}.json", repo=ROOT).split()
    return listed[0] if listed else None


def moved(puzzle, new, day):
    """`puzzle` under the id `new` and the date `day`: one out of a book that goes to a paper has the source of that paper's."""
    was, (name, number) = series.parse_id(puzzle["id"])[0], series.parse_id(new)
    if was != name and not (provenance.is_book(was) and not provenance.is_book(name)):
        raise SystemExit("renumber_puzzle: moves a number within one series, or a book's puzzle to its paper")
    puzzle = {**puzzle, "id": new, "number": number, "date": day}
    if was == name:
        return puzzle
    puzzle.pop("year", None)   # the book's, where the paper has a day
    return provenance.stamp(puzzle, puzzle["source"]["acquiredBy"])


def renumber(old, new, date=None):
    """Stage the move of `old` to `new`; returns the new path."""
    source = filed(old)
    if not source:
        raise SystemExit(f"renumber_puzzle: {old} is not filed")
    if filed(new):
        raise SystemExit(f"renumber_puzzle: {new} is filed; move it first and commit that")
    name = series.parse_id(new)[0]
    path = ROOT / source
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    day = date or puzzle.get("date")
    if not day:
        raise SystemExit(f"renumber_puzzle: {old} has no date: give --date")
    datetime.date.fromisoformat(day)
    puzzle = moved(puzzle, new, day)
    target = f"puzzles/{name}/{day[:4]}/{new}.json"
    (ROOT / target).parent.mkdir(parents=True, exist_ok=True)
    gitio.out("mv", "--sparse", source, target, repo=ROOT)
    json_merge.write_atomic(ROOT / target, json_merge.puzzle_text(puzzle_schema.order(puzzle)))
    gitio.out("add", "--sparse", "--", target, repo=ROOT)
    if renamed_ids.main(["--stage"]):
        raise SystemExit("renumber_puzzle: renamed_ids --stage failed")
    return target


def swap_rows(a, b, data):
    """Exchange the side lists' rows of ids `a` and `b` under `data`, by way of an id no puzzle has; returns the
    paths changed."""
    held = f"{series.parse_id(a)[0]}-999999999"
    changed = [path for pair in ((a, held), (b, a), (held, b)) for path in renamed_ids.carry([pair], data)]
    return sorted(set(changed))


def swap(a, b):
    """Stage the exchange of `a` and `b`; returns their paths."""
    paths = [filed(a), filed(b)]
    if not all(paths) or series.parse_id(a)[0] != series.parse_id(b)[0]:
        raise SystemExit("renumber_puzzle: --swap takes two filed puzzles of one series")
    one, two = (json.loads((ROOT / path).read_text(encoding="utf-8")) for path in paths)
    places = [{key: puzzle[key] for key in ("id", "number", "date")} for puzzle in (one, two)]
    for path, puzzle, place in zip(paths, (two, one), places):
        puzzle.update(place)
        json_merge.write_atomic(ROOT / path, json_merge.puzzle_text(puzzle_schema.order(puzzle)))
    # The spare id's own shard is written and emptied on the way: git refuses a path it neither has nor finds.
    changed = [path for path in swap_rows(a, b, renamed_ids.MAP.parent)
               if path.exists() or gitio.out("ls-files", "--", str(path), repo=ROOT)]
    gitio.out("add", "--sparse", "--", *paths, *map(str, changed), repo=ROOT)
    return paths


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--date")
    ap.add_argument("--swap", action="store_true")
    args = ap.parse_args(argv)
    if args.swap:
        if args.date:
            ap.error("--swap exchanges the dates")
        print(*swap(args.old, args.new))
    else:
        print(renumber(args.old, args.new, args.date))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
