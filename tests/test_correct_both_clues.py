#!/usr/bin/env python3
# A clue held with another clue's words is corrected together with it (times-1264 19/31-across).
#
#     python3 tests/test_correct_both_clues.py
import _path  # puts tools/ on sys.path
import json, sys, tempfile
from pathlib import Path
import apply_annotations as A
import annotate_check as AC
import fetch_puzzle as F
import puzzle_integrity as P

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

STRAY = "Festival held by This little beast makes a Scotsman (k)night"
FESTIVAL = "Festival held by (k)night"
BEAST = "This little beast makes a Scotsman a simpleton"


def puzzle(a19, a31):
    # a number with no source_clue_wrong rows: a row printing a clue lets it stand (interleaved.row_printed)
    return {"id": "times-999999", "source": {"retrievedFrom": "newspaper"}, "entries": [
        {"number": n, "direction": "across", "clue": {"text": t}} for n, t in ((19, a19), (31, a31))]}


def flagged(old, new):
    flags = []
    P.check_new_interleaved(old, new, flags)
    return {light: finding for _, _, finding in flags for light in finding.lights} if flags else {}


held = puzzle(STRAY, BEAST + " night")
alone = flagged(held, puzzle(STRAY, BEAST))
check("correcting one while the other holds its words is refused, naming the other",
      list(alone) == ["31-across"] and "give 19-across its `printedClue`" in str(alone["31-across"]))
check("correcting both in one write passes", not flagged(held, puzzle(FESTIVAL, BEAST)))
copied = flagged(puzzle(FESTIVAL, BEAST), puzzle(BEAST, BEAST + " night"))
check("a clue copied onto the wrong entry is still refused", "19-across" in copied)
onto = flagged(puzzle(FESTIVAL, BEAST), puzzle("Festival held by " + BEAST, BEAST))
check("words newly copied from a clue held as it is are still refused", list(onto) == ["19-across"])

LAKE = "A lake is bursting over road in town"
for stray, want in (("8", ["19-across"]), ("Gay", ["19-across"]), ("Another", [])):
    got = flagged(None, puzzle(f"{stray} {LAKE}", LAKE))
    check(f"{stray!r} before the other clue's whole text: {want or 'a pair the setter wrote'}", list(got) == want)

tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp
path = tmp / "times-1264.json"
ann = {"19-across": {}, "31-across": {}}
A.view_path(path).write_text(json.dumps({"annotateOnly": ["31-across"]}))
AC.take_into_scope(path, held, ann, ["19-across", "31-across"])
check("an unhinted clue corrected outside the run's clues joins them",
      A.annotate_only(path) == ["31-across", "19-across"] and list(ann) == ["31-across"])
hinted = puzzle(STRAY, BEAST)
hinted["entries"][0]["annotation"] = {"wp": "x"}
ann = {"19-across": {}}
A.view_path(path).write_text(json.dumps({"annotateOnly": ["31-across"]}))
AC.take_into_scope(path, hinted, ann, ["19-across"])
check("a hinted one keeps its hint and stays outside", A.annotate_only(path) == ["31-across"] and not ann)

sys.exit(1 if fails else 0)
