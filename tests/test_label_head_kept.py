#!/usr/bin/env python3
# The linking head ("And down ...") a scan left on a leader's clue: the writer cuts it AFTER provenance.stamp
# (a fresh filing names its OCR channel only there: nation-599, nation-697), and the check that an annotated
# clue is unchanged accepts that cut and nothing else.
#
#     python3 tests/test_label_head_kept.py
import _path  # puts tools/ on sys.path
import os
from pathlib import Path

os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import label_words
import validate_committed as vc

fails = 0


def check(name, ok, *more):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name, *([] if ok else more))
    fails += not ok


src = Path("fetch_puzzle.py").read_text(encoding="utf-8")
check("the head is cut after the stamp",
      src.index("provenance.stamp(puzzle, generator)") < src.index("label_words.mended(puzzle)"))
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
