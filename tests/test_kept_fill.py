#!/usr/bin/env python3
"""A withdrawn run's kept fill is reused only while the clues and grid are those it answered
(tools/kept_fill.py): a changed clue ends it, a changed answer or count does not, an empty mark counts for nothing.

    python3 tests/test_kept_fill.py
"""
import copy
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import kept_fill
import puzzle_paths
from _check import got_want_below as check, fails

PID = "times-1"
PUZZLE = {"id": PID, "dimensions": {"cols": 15, "rows": 15}, "entries": [
    {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4,
     "clue": {"text": "Grass", "enumeration": "4"}, "solution": "LAWN"}]}

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    os.environ["CT_MAIN_CHECKOUT"] = str(tmp)
    puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
    path = tmp / "puzzles" / "times" / "2025" / f"{PID}.json"
    path.parent.mkdir(parents=True)

    def held(change=None):
        puzzle = copy.deepcopy(PUZZLE)
        if change:
            change(puzzle["entries"][0])
        path.write_text(json.dumps(puzzle))

    held()
    fills = tmp / ".failed_fills"
    fills.mkdir()
    (fills / f"{PID}.json").write_text("{}")
    check("no mark: not reused", kept_fill.kept(PID), False)
    (fills / f"{PID}.reuse").touch()
    check("an empty mark: not reused", kept_fill.kept(PID), False)
    kept_fill.mark(PID)
    check("the mark matches: reused", kept_fill.kept(PID))
    held(lambda e: e.update(solution="TURF", annotation={"definition": "Grass"}))
    check("a changed answer or hint: still reused", kept_fill.kept(PID))
    for name, change in (("clue", lambda e: e["clue"].update(text="Meadow")),
                         ("number", lambda e: e.update(number=2)),
                         ("place", lambda e: e.update(position={"x": 1, "y": 0}))):
        held(change)
        check(f"a changed {name}: not reused", kept_fill.kept(PID), False)
    check("and the fill file stays", (fills / f"{PID}.json").is_file())
    for name, change in (("separator", lambda e: e["clue"].update(enumeration="4;2")),
                         ("count", lambda e: e["clue"].update(enumeration="2,2")),
                         ("count cut from the text", lambda e: e["clue"].update(text="Grass (4)"))):
        held(change)
        check(f"a repaired {name}: still reused", kept_fill.kept(PID))
    held()
    (fills / f"{PID}.reuse").write_text(kept_fill.current(PID, counts=True))
    check("a mark that covers the counts: reused while they stand", kept_fill.kept(PID))
    held(lambda e: e["clue"].update(enumeration="2,2"))
    check("and not once they change", kept_fill.kept(PID), False)
    kept_fill.mark(PID)

    held()
    seen = tmp / "run.clues"
    seen.write_text(kept_fill.current(PID) + "\n")
    held(lambda e: e["clue"].update(text="Meadow"))
    kept_fill.mark(PID, str(seen))
    check("a clue changed under the run: the mark is the run's, so not reused", kept_fill.kept(PID), False)

    # A run about to be discarded: what the file does not hold is kept, and the next run starts from it.
    held()
    for f in fills.iterdir():
        f.unlink()
    ann = tmp / "ann.json"
    ann.write_text('{"1-across": {"definition": "Grass"}}')
    kept_fill.stash(PID, ann=str(ann))
    check("hints alone are kept and reused", (fills / f"{PID}.ann.json").read_text() == ann.read_text() and kept_fill.kept(PID))
    dest = tmp / "copy.json"
    check("and copied back for the run", kept_fill.main(["hints", PID, str(dest)]) == 0 and dest.read_text() == ann.read_text())
    held(lambda e: e.update(solution="TURF", annotation={"definition": "Grass"}))
    for f in fills.iterdir():
        f.unlink()
    kept_fill.stash(PID, fill=str(ann), ann=str(ann))
    check("nothing is kept of what the file already holds", not list(fills.iterdir()))

    record = {"dimensions": PUZZLE["dimensions"], "clues": {"across": [{"clue": {"text": "Grass"}, "length": 4}]}}
    other = copy.deepcopy(record)
    other["clues"]["across"][0]["clue"]["text"] = "Meadow"
    check("a clues-only record has a digest, and its clue counts", kept_fill.digest(record) != kept_fill.digest(other))

print("kept fill: all checks passed" if not fails else f"kept fill: {len(fails)} FAILED")
sys.exit(bool(fails))
