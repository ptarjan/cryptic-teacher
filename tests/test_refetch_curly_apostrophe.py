#!/usr/bin/env python3
"""A re-fetch serving curly apostrophes must not strip the annotations of the
clues that hold them.

cryptic-30140 lost the annotation of every clue with an apostrophe each night:
the Guardian serves "resident’s", we store "resident's", the merge carried the
annotation across (same words) and the write then dropped it as stale, because
it judged the curly text before straightening it and the annotation quotes the
straight one. Each loss cost a burn re-annotation.

    python3 tests/test_refetch_curly_apostrophe.py
"""
import copy
import json
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)
import fetch_puzzle as fetcher
import puzzle_write
import puzzle_io

old = puzzle_io.read_puzzle_file(fetcher.resolve_puzzle("cryptic-30140"))
fresh = copy.deepcopy(old)
for e in fresh["entries"]:
    e.pop("annotation", None)
    e["clue"]["text"] = e["clue"]["text"].replace("'", "’")
curled = sum(1 for e in fresh["entries"] if "’" in e["clue"]["text"])
puzzle_write.merge_annotations(fresh, old)
with tempfile.TemporaryDirectory() as d:
    path = Path(d) / "cryptic-30140.json"
    path.write_text(json.dumps(old))
    puzzle_write.write_puzzle_file(path, fresh)
    back = json.loads(path.read_text())

held = sum(1 for e in old["entries"] if e.get("annotation"))
kept = sum(1 for e in back["entries"] if e.get("annotation"))
if curled >= 4 and kept == held:
    print(f"ok: {curled} curly clues re-fetched, {kept}/{held} annotations kept")
else:
    print(f"FAIL: {curled} curly clues, kept {kept} of {held} annotations")
    sys.exit(1)

# The same for a dash and an ellipsis: the page serves " – " and "...", we store
# " — " and "…", and an annotation quoting across one is kept, offsets right.
STORED = "Doubt — in making signs… perhaps"
def one(text, **more):
    return {"id": "cryptic-1", "entries": [{"number": 1, "direction": "across", "length": 8,
            "clue": {"text": text, "enumeration": "8"}, "solution": "WAVERING", **more}]}
ann = {"definitions": [{"text": "Doubt — in making signs… perhaps", "at": 0}],
       "wordplay": {"op": "hidden", "indicators": [{"text": "perhaps", "at": STORED.index("perhaps")}]}}
for served in ("Doubt – in making signs... perhaps", "Doubt -- in making signs... perhaps"):
    stored, page = one(STORED, annotation=copy.deepcopy(ann)), one(served)
    puzzle_write.merge_annotations(page, stored)
    got = puzzle_write.drop_stale_annotations(page, puzzle_io.written_against(stored))["entries"][0]
    if got["clue"]["text"] != STORED or got.get("annotation") != ann:
        print(f"FAIL: {served!r} re-fetched as {got}")
        sys.exit(1)
    print(f"ok: {served!r} keeps its annotation")

# A clue withheld from its hint stays withheld over a re-fetch, until its words or answer change.
NOTE = {"why": "its definition sits mid-clue", "clue": STORED, "answer": "WAVERING"}
def refetched(page):
    puzzle_write.merge_annotations(page, one(STORED, annotationWithheld=dict(NOTE)))
    return page["entries"][0]
changed = one(STORED)
changed["entries"][0]["solution"] = "WANDERED"
for what, page, want in (("the same clue", one(STORED), True), ("a reworded clue", one("Doubt in signs"), False),
                         ("a changed answer", changed, False)):
    if puzzle_io.withheld_stands(refetched(page)) != want:
        print(f"FAIL: {what} re-fetched, withheld should be {want}")
        sys.exit(1)
    print(f"ok: {what} re-fetched, withheld {want}")
