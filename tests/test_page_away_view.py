#!/usr/bin/env python3
# A run lent a puzzle without its page image (annotate_check.scan_at_home) is told in its view which of its clues only the
# page could settle, and a clue looked at again is not sent to open a scan that is not there. With the page in reach, or
# none anywhere, the view says neither.
#
#     python3 tests/test_page_away_view.py
import json
import os
import tempfile
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import annotate_bag
import annotate_check as AC
import clue_cutoff
import puzzle_io
import puzzle_paths
from _check import indented as check, fails

with tempfile.TemporaryDirectory() as tmp:
    src = puzzle_paths.find("times-18749")
    path = Path(tmp) / src.name
    puzzle = json.loads(src.read_text(encoding="utf-8"))
    first, second = puzzle["entries"][:2]
    for e in (first, second):
        e.pop("annotation", None)
    second[puzzle_io.WITHHELD] = {"why": "garbled", "clue": second["clue"]["text"], "answer": second["solution"],
                                  puzzle_io.RECHECK: puzzle_io.RECHECK_SCAN}
    path.write_text(json.dumps(puzzle), encoding="utf-8")
    a, b = AC.entry_id(first), AC.entry_id(second)
    hinted = AC.entry_id(next(e for e in puzzle["entries"] if e.get("annotation")))

    def view(**env):
        with mock.patch.dict(os.environ, {"CT_NO_PAGE_IMAGE": "1", **env}), \
                mock.patch.object(clue_cutoff, "suspects", lambda p: {a: "it stops short", hinted: "it stops short"}):
            return json.loads(AC.write_view(path).read_text(encoding="utf-8"))
    try:
        away = view(**{AC.SCAN_AT_HOME_ENV: puzzle["id"]})
        check("the clue to write whose text is in doubt is named, no hinted one", away["pageAway"]["clues"] == {a: "it stops short"})
        check("one looked at again is not sent to a scan that is not there",
              "cannot be opened here" in away["recheck"][b] and "scan_crop" not in away["recheck"][b])
        check("a bag says so too", "pageAway: " in annotate_bag.puzzle_block(puzzle["id"], away))
        here = view()
        check("a puzzle not lent so has neither", "pageAway" not in here and "scan_crop" in here["recheck"][b])
    finally:
        AC.view_path(path).unlink(missing_ok=True)

raise SystemExit(1 if fails else 0)
