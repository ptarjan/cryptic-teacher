#!/usr/bin/env python3
"""Drop the source_clue_wrong rows of one puzzle that its file does not show
(or that correct nothing: validate_committed.clue_row_disk_problems).

    python3 tools/discard_clue_rows.py ID...

A run that corrects an OCR'd clue writes two things: the printed text into the
puzzle file and a row into tools/data/source_clue_wrong/. When the pre-reset
backfill discards that run (tools/prereset_backfill.sh discard_puzzle) the file
goes back, so the row must go too: otherwise it names a clue the file does not
hold, and the next sibling puzzle's commit carries it to master, where
tests/test_source_answer_wrong.py fails on it.

A row stays when the file on disk holds its printed clue (compared as
clue_words, as that test does), so rows committed with an earlier annotation
are untouched. Every other row for ID is removed, leaving the rest of the file as it was. The retry files the
correction again if it is real.
"""
import sys
from pathlib import Path

import fetch_puzzle as fetcher
import puzzle_io
from groups import entry_id
import sharded_table
import validate_committed

TABLE = "source_clue_wrong"
DATA = Path(fetcher.__file__).resolve().parent / "data"


def shown_texts(pid, staged=None):
    """{entry id: clue text} as the puzzle file on disk holds them; {} when
    there is no file. With `staged` (a tree root), the file as that tree's
    index holds it, the version a commit would carry."""
    path = fetcher.puzzle_paths.find(pid)
    if path is None:
        return {}
    if staged is not None:
        import json
        import subprocess
        rel = Path(path).resolve().relative_to(Path(staged).resolve()).as_posix()
        out = subprocess.run(["git", "-C", str(staged), "show", f":{rel}"], capture_output=True, text=True)
        if out.returncode:
            return {}
        return {entry_id(e): e["clue"].get("text") or "" for e in json.loads(out.stdout)["entries"]}
    return {entry_id(e): e["clue"].get("text") or ""
            for e in puzzle_io.read_puzzle_file(path)["entries"]}


def drop_unshown(pid, data_dir=DATA):
    """Remove pid's rows whose printed clue its file does not hold. Returns the
    entry ids removed."""
    rows = sharded_table.of_puzzle(TABLE, pid, data_dir)
    shown = shown_texts(pid)
    gone = []
    for key, (served, printed, why) in rows.items():
        row_pid, eid = key.split("/", 1)
        if row_pid == pid and (eid not in shown or validate_committed.clue_row_disk_problems(
                shown[eid], served, printed, why)):
            gone.append(eid)
    sharded_table.update(TABLE, {f"{pid}/{eid}": None for eid in gone}, data_dir)
    return gone


def main(argv):
    """1 when a puzzle's rows could not be judged; the others' are, all the same."""
    if not argv:
        raise SystemExit(__doc__)
    rc = 0
    for pid in argv:
        try:
            gone = drop_unshown(pid)
        except Exception as why:
            print(f"  [{pid}] its source_clue_wrong rows could not be checked: {type(why).__name__}: {why}",
                  file=sys.stderr)
            rc = 1
            continue
        for eid in gone:
            print(f"  [{pid}] dropped its source_clue_wrong row for {eid}: the reverted file "
                  "does not show that clue")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
