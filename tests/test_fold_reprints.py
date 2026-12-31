#!/usr/bin/env python3
# Does fold_reprints.rekeyer rename a folded id both as a whole JSON string and
# as the lead of one ("globeandmail-3334 2-down MOSS", a "canberra-750213/11-across"
# key of tools/data/source_clue_wrong/), and leave a longer
# number, a mid-string mention and other series alone?
#
#     python3 tests/test_fold_reprints.py
import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import fold_reprints as F
import reprints as R

fails = 0


def run(cases):
    global fails
    for what, have, want in cases:
        ok = have == want
        fails += not ok
        print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want!r}, got {have!r}"))


sub = F.rekeyer({"globeandmail-3334": "timesquick-3334"})
run((
    ("whole string", sub('["globeandmail-3334"]'), '["timesquick-3334"]'),
    ("object key", sub('{"globeandmail-3334": 1}'), '{"timesquick-3334": 1}'),
    ("leads a string", sub('"globeandmail-3334 2-down MOSS"'), '"timesquick-3334 2-down MOSS"'),
    ("leads a light key", sub('"globeandmail-3334/2-down"'), '"timesquick-3334/2-down"'),
    ("longer number then slash", sub('"globeandmail-33345/2-down"'), '"globeandmail-33345/2-down"'),
    ("longer number", sub('"globeandmail-33345"'), '"globeandmail-33345"'),
    ("longer number then space", sub('"globeandmail-33345 1-down X"'), '"globeandmail-33345 1-down X"'),
    ("mid-string", sub('"see globeandmail-3334 2-down"'), '"see globeandmail-3334 2-down"'),
    ("other id", sub('"globeandmail-3335 2-down MOSS"'), '"globeandmail-3335 2-down MOSS"'),
))

# Does reprints.merged keep the original's clue where neither copy annotates
# it, take the reprint's annotated clue whole where only the reprint does,
# fill a missing answer, and lose none of the reprint's lights (reprints.lost)?


def entry(n, text, solution=None, annotation=None):
    e = {"number": n, "direction": "across", "position": {"x": 0, "y": n}, "length": 4,
         "clue": {"text": text, "enumeration": "4"}}
    return {**e, **({"solution": solution} if solution else {}),
            **({"annotation": annotation} if annotation else {})}


times = {"id": "times-1", "series": "times", "number": 1, "dimensions": {"cols": 4, "rows": 4},
         "source": {"url": "t"}, "solutions": {"origin": "unsolved"},
         "entries": [entry(1, "Times words"), entry(2, "Times slip"), entry(3, "Both", "ABCD", {"by": "t"})]}
canberra = {"id": "canberra-2", "series": "canberra", "number": 2, "date": "1975-01-01",
            "dimensions": {"cols": 4, "rows": 4}, "source": {"reprintOf": "times-1"},
            "solutions": {"origin": "model"}, "annotatedBy": ["m"],
            "entries": [entry(1, "Canberra words", "WXYZ"), entry(2, "Canberra fix", "EFGH", {"by": "c"}),
                        entry(3, "Both", "ABCD", {"by": "c"})]}
out = R.merged(times, canberra)
got = {e["number"]: (e["clue"]["text"], e.get("solution"), (e.get("annotation") or {}).get("by"))
       for e in out["entries"]}
run((
    ("unannotated light keeps the original's words, takes the answer", got[1], ("Times words", "WXYZ", None)),
    ("annotated reprint light moves whole", got[2], ("Canberra fix", "EFGH", "c")),
    ("original's annotation stays", got[3], ("Both", "ABCD", "t")),
    ("reprint's print recorded", out["source"]["reprintedIn"], [{"series": "canberra", "number": 2, "date": "1975-01-01"}]),
    ("solutions block of the copy answering more", out["solutions"], {"origin": "model"}),
    ("nothing of the reprint lost", R.lost(canberra, out), []),
    ("a dropped answer is caught", R.lost(canberra, times)[:1], ["1-across answer WXYZ now None"]),
    ("a different answer is a mismatch", R.mismatch({**times, "entries": [entry(1, "x", "QQQQ")]},
                                                    {**canberra, "entries": [entry(1, "x", "WXYZ")]}),
     "1-across answered WXYZ against QQQQ"),
))

# Does fold_reprints.counted_date take a number's own reading date, count one
# printing day from dated neighbours either side (over a Sunday), and leave
# the date open where a holiday makes the two counts disagree?
dates = {14882: "1978-04-24", 14884: "1978-04-26", 15107: "1979-12-27",
         15109: "1979-12-29", 15111: "1980-01-02", 15200: "1980-04-14", 15202: "1980-04-16"}
run((
    ("own reading date", F.counted_date(15109, dates), "1979-12-29"),
    ("one day from each side", F.counted_date(14883, dates), "1978-04-25"),
    ("New Year between leaves it open", F.counted_date(15110, dates), None),
    ("no neighbour above", F.counted_date(15300, dates), None),
))
# Does a folded id's source_clue_wrong row landing on its original's row for the
# same light give way when both say the same words, clash when they do not (and
# write nothing), and move only where the original shows its printed clue?
import reprint_rows
import sharded_table
why = "Scan reads: A fine clue ? here, the page prints it so"
texts = lambda pid: {"1-across": "A fine clue ? here"}
own = ["A fine' clue ? here", "A fine clue ? here", why]


def moved(row, rows=None):
    out, clashes = F.clue_rows({"c-1": "t-1"}, texts, {**({"t-1/1-across": own} if rows is None else rows), "c-1/1-across": row})
    return out, len(clashes)


run((
    ("the same words, spaced otherwise: the original's row stands",
     moved(["A fyne clue? here", "A fine clue? here", why]), ({"t-1/1-across": own}, 0)),
    ("an original's row saying other words than the moved one clashes",
     moved(["A fyne clue ? here", "A fine clue ? here", why],
           {"t-1/1-across": ["A fine clue ? here", "A fine clue ? there", why]})[1], 1),
    ("a row the original shows moves", sorted(moved(["A fyne clue here", "A fine clue here", why], {})[0]), ["t-1/1-across"]),
    ("a row for another clue text is dropped", moved(["A fyne clue", "A fine clue", why], {}), ({}, 0)),
    ("a moved answer the original stores is kept, another is dropped, an unmoved one left",
     sorted(F.true_answers({"t-1/1-across": ["RATEL", "RATED", why], "t-1/2-across": ["CAT", "COT", why], "t-2/2-across": ["CAT", "COT", why]},
                           {"t-1/1-across", "t-1/2-across"},
                           {"entries": [{"number": 1, "direction": "across", "solution": "RATED"},
                                        {"number": 2, "direction": "across", "solution": "CUT"}]})),
     ["t-1/1-across", "t-2/2-across"]),
    ("a moved misprinted count the original prints too is kept, one it prints right is dropped, an unmoved one left",
     sorted(reprint_rows.true_counts({"t-1/1-across": ["9", "6", why], "t-1/2-across": ["9", "6", why], "t-1/3-across": [None, "6", why],
                                      "t-2/2-across": ["9", "6", why]},
                                     {"t-1/1-across", "t-1/2-across", "t-1/3-across"},
                                     {"entries": [{"number": 1, "direction": "across", "clue": {"text": "A", "enumeration": "9"}},
                                                  {"number": 2, "direction": "across", "clue": {"text": "B", "enumeration": "6"}}]})),
     ["t-1/1-across", "t-2/2-across"]),
))
held_load = sharded_table.load
sharded_table.load = lambda name, data=None: {"t-1/1-across": ["A fine clue ? here", "A fine clue ? there", why],
                                              "c-1/1-across": ["A fyne clue ? here", "A fine clue ? here", why]}
original = {"entries": [{"number": 1, "direction": "across", "clue": {"text": "A fine clue ? here"}}]}
run((("the fold is told of the clash before it writes", "two source_clue_wrong rows" in (F.clash("c-1", "t-1", original) or ""), True),))
sharded_table.load = held_load

# Does the Trove filer's listing of a mapped reprint as pending add its id once, keep the other ids,
# and come off again; and does a model's fill take the paper's key one or two lights apart, an
# unsolved or another copy's answers none?
import json
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    R.PENDING_PATH = Path(tmp) / "reprints_pending.json"
    R.PENDING_PATH.write_text(json.dumps({"_why": "w", "ids": ["canberra-1"]}))
    added = [R.allow_pending("canberra-2"), R.allow_pending("canberra-2")]
    listed = json.loads(R.PENDING_PATH.read_text())
    released = [R.release_pending("canberra-2"), R.release_pending("canberra-2")]
    left = json.loads(R.PENDING_PATH.read_text())
run((
    ("a new id is listed once", added, [True, False]),
    ("the list keeps its other ids and its note", listed, {"_why": "w", "ids": ["canberra-1", "canberra-2"]}),
    ("a released id comes off once", released, [True, False]),
    ("and the list is as it was", left, {"_why": "w", "ids": ["canberra-1"]}),
))
model, key = {"solutions": {"origin": "model"}}, {"solutions": {"origin": "published"}}
run((
    ("a model fill meets the printed key", R.answer_slack(model, key), R.MAX_DIFFERING),
    ("an unsolved copy takes no slack", R.answer_slack({"solutions": {"origin": "unsolved"}}, key), 0),
    ("a key against a model is not the other way", R.answer_slack(key, model), 0),
    ("two printed keys must agree", R.answer_slack(key, key), 0),
    ("the slack is the carry tool's", __import__("carry_reprint_answers").MAX_DIFFERING, R.MAX_DIFFERING),
    ("a differing light within the slack is no mismatch",
     R.mismatch({**times, "solutions": {"origin": "model"}, "entries": [entry(1, "x", "QQQQ")]},
                {**canberra, "solutions": {"origin": "published"}, "entries": [entry(1, "x", "WXYZ")]},
                R.answer_slack(model, key)), None),
))
import datetime
blank = {"entries": [entry(1, "x")], "source": {"acquiredOn": "2026-12-01"}}
keyed = {"entries": [entry(1, "x", "WXYZ")], "source": {"acquiredOn": "2026-12-01"}}
held_model = {"id": "times-1", "solutions": {"origin": "model"}}
on = datetime.date(2026, 12, 20)
run((
    ("a blank copy of a model's fill waits for its key", bool(F.waits_for_key(held_model, blank, on)), True),
    ("a copy with answers folds", F.waits_for_key(held_model, keyed, on), None),
    ("an original with the key already folds", F.waits_for_key({"solutions": {"origin": "published"}}, blank, on), None),
    ("the wait ends", F.waits_for_key(held_model, blank, datetime.date(2027, 3, 1)), None),
))
sys.exit(1 if fails else 0)
