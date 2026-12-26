#!/usr/bin/env python3
# The linking head ("And down ...") a scan left on a leader's clue: the writer cuts it AFTER provenance.stamp
# (a fresh filing names its OCR channel only there: nation-599, nation-697), and the check that an annotated
# clue is unchanged accepts that cut and nothing else.
#
#     python3 tests/test_label_head_kept.py
import _path  # puts tools/ on sys.path
import os
import tempfile
from pathlib import Path
from unittest import mock

os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import fetch_puzzle
import label_words
import validate_committed as vc

fails = 0


def check(name, ok, *more):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name, *([] if ok else more))
    fails += not ok




class Cut(Exception):
    """write_puzzle_file reached the cut: args[0] is the puzzle it was given."""


def given_to_the_cut(puzzle):
    """The puzzle write_puzzle_file hands label_words.mended, the stamp naming the channel as it does for a fresh filing."""
    def cut(p):
        raise Cut(p)
    with tempfile.TemporaryDirectory() as tmp, \
            mock.patch.object(fetch_puzzle.provenance, "stamp",
                              lambda p, generator: {**p, "source": {**p["source"], "retrievedFrom": "stamped"}}), \
            mock.patch.object(label_words, "mended", cut):
        try:
            fetch_puzzle.write_puzzle_file(Path(tmp) / f"{puzzle['id']}.json", puzzle, generator="tools/x.py")
        except Cut as got:
            return got.args[0]


got = given_to_the_cut({"id": "nation-1", "number": 1, "source": {"url": "u"}, "dimensions": {"rows": 1, "cols": 3}, "entries": [
    {"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}, "solution": "CAT",
     "clue": {"text": "Pet", "enumeration": "3"}}]})
check("the head is cut after the stamp", got is not None and got["source"].get("retrievedFrom") == "stamped", got)
fresh = {"source": {"url": "u"}, "entries": [
    {"number": 14, "direction": "across", "group": ["14-across", "20-down"],
     "clue": {"text": "And down This takes perception", "enumeration": "12"}}]}
check("an unstamped puzzle is not cut (why the order matters)", label_words.mended(fresh) is fresh)


def entry(text, group=("14-across", "20-down")):
    return {"number": 14, "direction": "across", "group": list(group), "annotation": {"definitions": []},
            "clue": {"text": text, "enumeration": "12"}}


def run(was, now, **kw):
    real = vc.committed_entries
    vc.committed_entries = lambda path: {"14-across": entry(was, **kw)}
    errs = []
    try:
        vc.check_clue_unchanged({"id": "x-1", "entries": [entry(now, **kw)]}, Path("x"), errs)
    finally:
        vc.committed_entries = real
    return errs


check("the cut head passes", not run("And down This takes perception", "This takes perception"))
check("a stacked head passes", not run("And across & down Takes perception", "Takes perception"))
check("another word dropped is refused", bool(run("And down This takes perception", "This takes sight")))
check("a head kept is no change", not run("And down This takes perception", "And down This takes perception"))
check("a non-leader is refused", bool(run("And down This takes perception", "This takes perception",
                                          group=("20-down", "14-across"))))
raise SystemExit(1 if fails else 0)
