#!/usr/bin/env python3
"""Credit a held puzzle with another number it was printed under.

    python3 tools/credit_prints.py ROWS.tsv     # printed id, held id, print date on each line
    python3 tools/credit_prints.py --dry-run ROWS.tsv

For a newspaper page whose clues have been confirmed to be those of a puzzle held under another id
(a book's reprint of it, or the paper's own): the print goes on the held file as source.reprintedIn
(tools/reprints.py), so the site lists it at that number and date and coverage counts it held. A held
book is also recorded as the paper puzzle's twin (tools/book_twins.py). Nothing here compares clues:
the caller has. A printed id that is a file of its own, or already credited elsewhere, is refused.
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import book_twins
import puzzle_paths
import puzzle_schema
import reprints
import series as series_meta
from json_merge import puzzle_text, write_atomic


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("rows", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    rows = [line.split("\t") for line in a.rows.read_text(encoding="utf-8").splitlines() if line]
    # The held ids' series alone: a print already recorded on one of them is refused.
    held_series = {series_meta.parse_id(held)[0] for _, held, _ in rows}
    credited = reprints.print_dates([p for s in held_series for p in puzzle_paths.puzzle_files(s)], "credit-prints")
    done = refused = 0
    for printed, held, date in rows:
        series, number = series_meta.parse_id(printed)
        datetime.date.fromisoformat(date)
        path = puzzle_paths.find(held)
        why = ("is a file of its own" if puzzle_paths.find(printed) else f"{held} is not held" if path is None
               else "is credited already" if printed in credited else None)
        if why:
            print(f"{printed}: {why}", file=sys.stderr)
            refused += 1
            continue
        done += 1
        credited[printed] = date
        if a.dry_run:
            continue
        puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
        write_atomic(Path(path), puzzle_text(puzzle_schema.order(reprints.with_print(puzzle, series, number, date))))
        if series_meta.is_book(series_meta.parse_id(held)[0]):
            book_twins.add(held, printed)
    print(f"{'would credit' if a.dry_run else 'credited'} {done}, refused {refused}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
