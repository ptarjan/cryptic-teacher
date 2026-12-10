#!/usr/bin/env python3
"""Mark a model-solved file's light printed where the stored reading of the paper's grid already agrees with it.

    python3 tools/mark_printed_from_readings.py times-20962 times-16786      # check only: names and counts
    python3 tools/mark_printed_from_readings.py --apply --series times      # write
    python3 tools/mark_printed_from_readings.py --apply -                   # ids on stdin

The same marking merge_answers(mark_agreed) does at read time, from the reading the archive.org filer stored for
each puzzle (downloads.ARCHIVE_ORG_SOURCE/<id>.json, opened by name), with no OCR: a held light of ours (a file
this tool filed that a model solved) that the reading answers just as the file holds it joins solutions.printed
(and the count its check states). Idempotent: a marked light is not marked twice. A light the print answers
otherwise is left as it is: the read-time rule (merge_answers) judges that, not this script.

A puzzle is skipped (and counted) when its reading cannot be told apart from our own words: a stored reading that
carries model detail is a held file's copy, and only the lights in its own `printed` are the print's; one with
model detail and no `printed` is skipped. A reading on another grid, or whose clues are not the file's
(clues_agree), is skipped too. Clue-solved lights (solutions model CLUE_SOLVER, outside `printed`) are never
marked, so a file's own words never become the paper's.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

import downloads
import provenance
import puzzle_integrity
import puzzle_paths
from fetch_puzzle import read_puzzle_file, write_puzzle_file
from groups import entry_id


def print_only(reading):
    """`reading` with only the answers the paper printed, or None when it cannot be told which those are: a
    reading without model detail is the filer's raw read of the grid (clue-solved words are left out of it); one with
    model detail is a held file's copy, whose own `printed` lists the print's lights."""
    if "model" not in provenance.solution_detail(reading):
        return reading
    printed = (reading.get("solutions") or {}).get("printed")
    if not isinstance(printed, dict) or not printed:
        return None
    out = copy.deepcopy(reading)
    for e in out["entries"]:
        if entry_id(e) not in printed:
            e["solution"] = None
    return out


def drop_second_looks(old, taken):
    """Take the lights `taken` (now the print's) out of solutions.looked and solutions.reopened, as tools/nation_key.py
    does for the lights a printed key answers: provenance.check refuses a second-solve (or a re-solve ticket) on a
    light whose answer the paper printed, and the print settles what that record doubted."""
    sol = old.get("solutions") or {}
    for field in ("looked", "reopened"):
        held = sol.get(field)
        if isinstance(held, dict):
            for lid in taken:
                held.pop(lid, None)
            if not held:
                del sol[field]


def mark(old, reading):
    """(agreed {light: answer}, why skipped or None), marking held file `old` in place from `reading`."""
    import file_archive_org_puzzles as fa
    import trove_solution_ocr
    if (old.get("source") or {}).get("acquiredBy") != fa.TOOL or "model" not in provenance.solution_detail(old):
        return {}, "not a model-solved file of the archive.org filer"
    if trove_solution_ocr.puzzle_grid(old) != trove_solution_ocr.puzzle_grid(reading) or not fa.clues_agree(old, reading):
        return {}, "the reading is another grid or other clues"
    only = print_only(reading)
    if only is None:
        return {}, "the reading's print lights cannot be told from our own"
    agreed = fa.agreed_printed(old, only)
    if agreed:
        fa.sync_printed(old, agreed)
        drop_second_looks(old, agreed)
    return agreed, None


def run(ids, source, write=False):
    """{"marked": {id: [lights]}, "skipped": {id: why}}; writes the files when `write`."""
    got = {"marked": {}, "skipped": {}}
    for pid in ids:
        path = puzzle_paths.find(pid)
        src = Path(source) / f"{pid}.json"
        if path is None or not src.is_file():
            got["skipped"][pid] = "not filed or no stored reading"
            continue
        old = read_puzzle_file(path)
        before = set(provenance.check(old))
        agreed, why = mark(old, json.loads(src.read_text(encoding="utf-8")))
        if why:
            got["skipped"][pid] = why
            continue
        if not agreed:
            continue
        gained = set(provenance.check(old)) - before
        if gained:
            got["skipped"][pid] = "provenance findings would gain: " + "; ".join(sorted(gained))
            continue
        if write:
            try:
                write_puzzle_file(path, old)
            except puzzle_integrity.RefusedWrite as err:
                got["skipped"][pid] = f"write refused: {err}"
                continue
        got["marked"][pid] = sorted(agreed)
    return got


def ids_of(series):
    """The ids of series folder `series`, by file name (a listing of the repo's puzzles, not of archiveorg-source)."""
    folder = puzzle_paths.PUZZLE_DIR / series
    return sorted(p.stem for d in folder.iterdir() if d.is_dir() for p in d.glob("*.json")) if folder.is_dir() else []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ids", nargs="*", help="puzzle ids, or - for ids on stdin")
    ap.add_argument("--series", action="append", default=[], help="every filed puzzle of a series folder (times, telegraph...)")
    ap.add_argument("--apply", action="store_true", help="write the files (default: check only)")
    ap.add_argument("--source", default=str(downloads.ARCHIVE_ORG_SOURCE), help="the stored readings' folder")
    args = ap.parse_args(argv)
    ids = [i for a in args.ids for i in (sys.stdin.read().split() if a == "-" else [a])]
    for s in args.series:
        ids += ids_of(s)
    if not Path(args.source).is_dir():
        sys.exit(f"mark_printed_from_readings: the stored readings' folder {args.source} does not exist here "
                 "(downloads.ROOT follows CT_DOWNLOADS or local.json's media_root); pass --source or set CT_DOWNLOADS")
    got = run(ids, args.source, write=args.apply)
    verb = "marked" if args.apply else "would mark"
    for pid, lights in got["marked"].items():
        print(f"mark_printed_from_readings: {verb} {pid}: {', '.join(lights)}")
    skipped = {}
    for why in got["skipped"].values():
        skipped[why] = skipped.get(why, 0) + 1
    print(f"mark_printed_from_readings: {verb} {sum(map(len, got['marked'].values()))} lights of {len(got['marked'])} puzzles; "
          f"skipped {len(got['skipped'])}: {skipped}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
