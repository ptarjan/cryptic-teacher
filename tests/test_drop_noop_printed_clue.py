#!/usr/bin/env python3
# A `printedClue` equal to the clue as shown is dropped, not refused.
#
#     python3 tests/test_drop_noop_printed_clue.py
#
# file_rows refused it ("corrects nothing: the clue as printed is the clue as
# shown"), the top first-check failure in annotation sessions. Removing it
# loses nothing, so annotate_check.drop_noop_printed_clue does that first.
import json
import tempfile
from pathlib import Path
import _path  # puts tools/ on sys.path
import annotate_check as AC
import puzzle_paths
import fetch_puzzle as fp

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

path = puzzle_paths.find("quiptic-619")
puzzle = fp.read_puzzle_file(path)
e0, e1 = puzzle["entries"][0], puzzle["entries"][1]
id0, id1 = AC.entry_id(e0), AC.entry_id(e1)
shown = e0["clue"]["text"]
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    f = d / "_ann_x.json"
    f.write_text(json.dumps({
        id0: {"printedClue": [shown + " ", "evidence that is long enough to be argued here"], "def": "d"},
        id1: {"printedClue": ["A different clue", "evidence that is long enough to be argued here"]},
    }))
    check("the no-op is dropped", AC.drop_noop_printed_clue(path, f, d) == [id0])
    left = json.loads(f.read_text())
    check("its other keys stay", left[id0] == {"def": "d"})
    check("a real correction stays", "printedClue" in left[id1])
    check("a second pass changes nothing", AC.drop_noop_printed_clue(path, f, d) == [])

    # The file already holds corrected words HEAD does not and no row is filed (the row was
    # lost): the same printedClue is NOT a no-op, it is measured against HEAD's clue, so the
    # check files the row the validator asks for (times-24375 10-across, 12-10).
    import copy
    old = copy.deepcopy(e0)
    old["clue"]["text"] = "Old misread " + shown
    committed = {id0: old, id1: copy.deepcopy(e1)}
    check("no row, file same as HEAD: shown is the file's",
          AC.clue_as_shown(None, e0, {id0: copy.deepcopy(e0)}) == shown)
    check("no row, file differs from HEAD: shown is HEAD's",
          AC.clue_as_shown(None, e0, committed) == old["clue"]["text"])
    check("a filed row's served text wins", AC.clue_as_shown(["served", "p", "w"], e0, committed) == "served")
    check("uncommitted puzzle: the file's", AC.clue_as_shown(None, e0, None) == shown)
    f.write_text(json.dumps({id0: {"printedClue": [shown, "evidence that is long enough to be argued here"]}}))
    was = AC.validate_annotations.committed_entries
    AC.validate_annotations.committed_entries = lambda p: committed
    try:
        check("a printedClue the file shows but HEAD lacks is kept to be filed",
              AC.drop_noop_printed_clue(path, f, d) == [] and "printedClue" in json.loads(f.read_text())[id0])
    finally:
        AC.validate_annotations.committed_entries = was
raise SystemExit(1 if fails else 0)
