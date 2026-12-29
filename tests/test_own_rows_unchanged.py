#!/usr/bin/env python3
# Does a puzzle's commit carry a setter_error / source_*_wrong row only for an
# entry whose text or annotation it changed?
#
#     python3 tests/test_own_rows_unchanged.py
#
# canberra-850505 (12-10): a session filled one withheld clue, but a row it had
# filed for 9-across (HESITATE -> TIEHATES) rode out in the commit while 9-across's
# annotation stayed as committed, and validate_annotations failed it. own_rows.stage
# now puts back HEAD's row for every entry the tree did not change.
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import own_rows
import puzzle_paths

PID = "canberra-850505"
OLD = ["Tie these", "HESITATE", "old evidence"]
NEW = ["Tie these", "TIEHATES", "new evidence"]


def entry(n, d, ann):
    return {"number": n, "direction": d, "solution": "X", "clue": {"text": "c"}, "annotation": ann}


class HoldUnchanged(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "tools").mkdir()
        self.file = root / "puzzles" / "p.json"
        self.file.parent.mkdir()
        self.root = root
        self.run_git("init", "-q")
        self.write([entry(8, "across", "a8"), entry(9, "across", "a9")])
        self.run_git("add", "-A")
        self.run_git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
        self.saved = (own_rows.TOOLS, puzzle_paths.find)
        own_rows.TOOLS = root / "tools"
        puzzle_paths.find = lambda pid: self.file

    def tearDown(self):
        own_rows.TOOLS, puzzle_paths.find = self.saved
        self.tmp.cleanup()

    def run_git(self, *a):
        subprocess.run(["git", "-C", str(self.root), *a], check=True, capture_output=True)

    def write(self, entries):
        self.file.write_text(json.dumps({"id": PID, "entries": entries}))

    def test_row_of_unchanged_entry_stays_as_head_has_it(self):
        self.write([entry(8, "across", "a8 new"), entry(9, "across", "a9")])
        self.assertEqual(own_rows.changed_entries(PID), {"8-across"})
        base = json.dumps({f"{PID}/9-across": OLD, "other-1/1-down": ["x", "Y", "z"]})
        new = json.dumps({f"{PID}/9-across": NEW, f"{PID}/8-across": ["the", "A", "e"],
                          f"{PID}/7-down": ["a", "B", "c"], "other-1/1-down": ["x", "Y", "z"]})
        got = json.loads(own_rows.hold_unchanged(base, new, PID))
        self.assertEqual(got[f"{PID}/9-across"], OLD)              # held at HEAD's row
        self.assertEqual(got[f"{PID}/8-across"], ["the", "A", "e"])  # its entry changed: ships
        self.assertNotIn(f"{PID}/7-down", got)                     # new row, entry unchanged: held back
        self.assertEqual(got["other-1/1-down"], ["x", "Y", "z"])

    def test_changed_entry_row_ships(self):
        self.write([entry(8, "across", "a8"), entry(9, "across", "a9 new")])
        base = json.dumps({f"{PID}/9-across": OLD})
        new = json.dumps({f"{PID}/9-across": NEW})
        self.assertEqual(own_rows.hold_unchanged(base, new, PID), new)

    def test_unchanged_puzzle_ships_no_row(self):
        base = json.dumps({f"{PID}/9-across": OLD})
        new = json.dumps({f"{PID}/9-across": NEW})
        self.assertEqual(json.loads(own_rows.hold_unchanged(base, new, PID)), {f"{PID}/9-across": OLD})

    def test_withheld_entry_ships_no_row_that_fits_no_shape(self):
        bare = {"number": 9, "direction": "across", "solution": "UNBEND",
                "clue": {"text": 'Bend nu, part 1 of "Buddenbrooks"'}, "annotationWithheld": {"why": "w"}}
        self.write([entry(8, "across", "a8"), bare])
        key = f"{PID}/9-across"
        block_only = ["Budden", "UNBEND", "evidence"]       # BUDDEN is read by no block now
        fits = ["nu Bend", "UNBEND", "evidence"]
        for base, new, want in (({}, {key: block_only}, {}),
                                ({key: block_only}, {key: block_only}, {}),
                                ({key: fits}, {key: block_only}, {key: fits}),
                                ({}, {key: fits}, {key: fits})):
            got = own_rows.drop_unfit(json.dumps(base), json.dumps(new), PID)
            self.assertEqual(json.loads(got), want)

    def test_blog_disagree_is_not_bound(self):
        self.assertFalse(own_rows._bound_rel("tools/data/blog_disagree.json"))
        self.assertTrue(own_rows._bound_rel("tools/data/setter_error.json"))


if __name__ == "__main__":
    unittest.main()
