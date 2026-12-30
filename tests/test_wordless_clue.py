#!/usr/bin/env python3
# A clue held with no words takes null: the view says so in words no run can take for the clue, a
# `withheld` or a hint quoting that note is set to null before the apply refuses it, and null there
# counts as written. A hint quoting other words stays refused (it may be a clue the scan prints).
#
#     python3 tests/test_wordless_clue.py
import json
import shutil
import tempfile
from pathlib import Path
import _path  # puts tools/ on sys.path
import annotate_check as AC
import apply_annotations
from _check import indented as check, fails
from _draft import step

tmp = Path(tempfile.mkdtemp())
try:
    def light(number, y, solution, clue):
        return {"number": number, "direction": "across", "position": {"x": 0, "y": y}, "length": len(solution),
                "solution": solution, "clue": clue}
    puzzle = {"id": "ftcryptic-1", "series": "ftcryptic", "number": 1, "dimensions": {"cols": 8, "rows": 9},
              "source": {"retrievedFrom": "newspaper"},
              "entries": [light(1, 0, "LITTER", {"text": "Children carrier", "enumeration": "6"}),
                          *(light(n, 2 * (n - 1), "CLUELESS", {"missing": True, "enumeration": "8"}) for n in (2, 3, 4, 5))]}
    path = tmp / "ftcryptic-1.json"
    path.write_text(json.dumps(puzzle))
    pending = tmp / "_ann_ftcryptic-1.json"

    line = AC.view_line(puzzle["entries"][1], {})
    check("the view tells the run to give null", "null" in line and "no clue printed" not in line)
    check("wordless clues are the ones marked missing",
          apply_annotations.wordless_clues(puzzle) == {f"{n}-across" for n in (2, 3, 4, 5)})

    hint = {"def": ["Children", "carrier"]}
    real = {"def": "Without a hint", "wp": "cd([Without a hint])"}
    scanned = {"def": "Without a hint", "printedClue": ["Without a hint", "Scan reads: 5 Without a hint (8)"]}
    pending.write_text(json.dumps({
        "1-across": hint,
        "2-across": {"withheld": "the page prints only the number"},
        "3-across": {"def": "No clue words held", "wp": "cd([No clue words held])"},
        "4-across": real,
        "5-across": scanned}))
    done = step("null_wordless", path, pending)
    left = json.loads(pending.read_text())
    check("the two are named, the reason a run gave kept in the report",
          len(done) == 2 and "prints only the number" in done[0] and done[1].startswith("3-across"))
    check("both are null now", left["2-across"] is None and left["3-across"] is None)
    check("a hint quoting words that are not ours is left to be refused", left["4-across"] == real)
    check("a clue the run read off the scan keeps its hint", left["5-across"] == scanned)
    check("a clue with words is untouched", left["1-across"] == hint)

    check("a null for a wordless clue is not unfinished work", AC.all_written(path, pending))
    pending.write_text(json.dumps({**left, "1-across": None}))
    check("a null for a clue with words is", not AC.all_written(path, pending))
finally:
    shutil.rmtree(tmp)
if fails:
    raise SystemExit(len(fails))
print("all wordless-clue checks passed")
