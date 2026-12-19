#!/usr/bin/env python3
# Does the planner leave out a fix reread of a page whose last read wrote nothing when its puzzle stands filed whole at its
# number and day (REFUSED_HELD, file_archive_org_puzzles.unit_skip), and keep every other fix reread?
#
#     python3 tests/test_refused_held.py
#
# Pure functions on made-up rows; fix_reason, filed_number and filed_state are stubbed, nothing is read from disk.
import datetime
import os
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as f

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: wanted {want!r}, got {got!r}")


DAY = datetime.date(2003, 6, 20)
EDITION = Path("GaleTLS2003UKEnglish/2003-06-20")
SCAN = {"date": "2003-06-20", "puzzles": [{"number": 511}], "solutions": []}
REFUSED = {"verdicts": [{"number": 511, "refused": "no reading parses"}]}
FIX = "TLS page refused no reading parses with its clue column left of the grid cut by the window's edge, read from that column since"
STATE = {"now": (True, True)}

saved = (f.fix_reason, f.filed_number, f.filed_state)
f.fix_reason = lambda row: FIX
f.filed_number = lambda d, found, hit: (hit["number"], DAY, None)
f.filed_state = lambda series, number: STATE["now"]
try:
    held = {511: DAY}
    paper = f.GALE_TLS
    check("a refused page whose puzzle is held whole: its fix reread is skipped", f.REFUSED_HELD,
          f.unit_skip(paper, EDITION, SCAN, REFUSED, FIX, held))
    STATE["now"] = (True, False)
    check("... not when the puzzle lacks a clue", None, f.unit_skip(paper, EDITION, SCAN, REFUSED, FIX, held))
    STATE["now"] = (False, True)
    check("... nor when it lacks an answer", None, f.unit_skip(paper, EDITION, SCAN, REFUSED, FIX, held))
    STATE["now"] = (True, True)
    check("... nor when it is held under another day", None, f.unit_skip(paper, EDITION, SCAN, REFUSED, FIX, {511: DAY.replace(day=13)}))
    check("... nor when it is not held", None, f.unit_skip(paper, EDITION, SCAN, REFUSED, FIX, {}))
    for what, v in (("written", {"number": 511, "wrote": "tls-511"}), ("pending", {"number": 511, "refused": "x", "pending": True}),
                    ("image unread", {"number": 511, "refused": "x", "imageUnread": True}),
                    ("held whole", {"number": 511, "refused": "x", "heldWhole": True})):
        check(f"a page with a {what} verdict is read again", None,
              f.unit_skip(paper, EDITION, SCAN, {"verdicts": [v]}, FIX, held))
    check("one verdict written among refusals: read again", None,
          f.unit_skip(paper, EDITION, SCAN, {"verdicts": [REFUSED["verdicts"][0], {"number": 512, "wrote": "tls-512"}]}, FIX, held))
    check("a row with no verdict is read again", None, f.unit_skip(paper, EDITION, SCAN, {}, FIX, held))
    check("a bug read is kept", None, f.unit_skip(paper, EDITION, SCAN, REFUSED, "refused crashed before its fix: x", held))
    check("a scan stale ask is kept", None, f.unit_skip(paper, EDITION, SCAN, REFUSED, "scan stale", held))
    check("a page asked to be read again is kept", None, f.unit_skip(paper, EDITION, SCAN, REFUSED, "annotation asked", held))
    check("refused_only: no verdicts", False, f.refused_only({}))
    check("refused_only: refusals", True, f.refused_only(REFUSED))
finally:
    f.fix_reason, f.filed_number, f.filed_state = saved

if fails:
    print(f"{fails} failed")
    sys.exit(1)
print("all ok")
