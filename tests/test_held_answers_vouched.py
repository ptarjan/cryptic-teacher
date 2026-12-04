#!/usr/bin/env python3
# A re-read must not lose an answer something besides the grid's reading stands behind (an annotation written
# against it, a source_answer_wrong row's corrected word), nor the annotation of a clue and answer it leaves as
# they were (times-20778, 12-04: a far-lag clear and a misread filter blanked CARBON and AUBRETIA and dropped
# all 28 annotations; eight more files lost every annotation to the same clear).
#
#     python3 tests/test_held_answers_vouched.py
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import file_archive_org_puzzles as fa
import fetch_puzzle

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


ANN = {"definitions": [{"text": "x", "at": 0}]}


def entry(number, direction, x, y, length, solution=None, annotation=None, text=None):
    e = {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": length,
         "clue": {"text": text or f"clue {number} {direction}", "enumeration": str(length)}}
    if solution:
        e["solution"] = solution
    if annotation:
        e["annotation"] = annotation
    return e


def puzzle(*entries, pid="times-1"):
    return {"id": pid, "number": 1, "entries": list(entries),
            "source": {"acquiredBy": fa.TOOL, "publisher": "Times"}}


# The table: 10-across's scan read CARSON, the word is CARBON.
fetch_puzzle.SOURCE_ANSWER_WRONG[("times-1", "10-across")] = ("CARSON", "CARBON", "the wordplay builds CARBON")
fetch_puzzle.SOURCE_ANSWER_WRONG[("times-1", "11-across")] = ("CARSON", "CARBON", "the wordplay builds CARBON")
held = [entry(1, "across", 0, 0, 3, "BAT", ANN),            # annotated: vouched
        entry(2, "down", 0, 0, 3, "BED"),                    # nothing vouches
        entry(3, "down", 2, 0, 3, "TOE", ANN),
        entry(10, "across", 0, 2, 6, "CARBON"),              # the table's corrected word: vouched
        entry(11, "across", 0, 4, 6, "CARSON", ANN),         # the table's served (wrong) word: never vouched
        entry(12, "across", 0, 6, 4, "ABCD", ANN)]
held[5]["length"] = 5                                         # the wrong length is no answer
vouched = fa.vouched_held("times-1", held)
check("vouched_held: an annotated answer and the table's corrected word; not a bare one, the served word, a wrong length",
      {"1-across": "BAT", "3-down": "TOE", "10-across": "CARBON"}, vouched)
check("... the table's rows are keyed by puzzle: another puzzle's 10-across is bare",
      {"1-across": "BAT", "3-down": "TOE"}, fa.vouched_held("times-2", held[:4]))

# checked_answers: a held answer the grid reads alike and misread_word drops stays when vouched.
fa_misread = fa.misread_word
fa.misread_word = lambda w, enum=None: w in ("BAT", "BED", "CARSON", "CARBON")
try:
    es = [entry(1, "across", 0, 0, 3, "BAT", ANN), entry(2, "down", 0, 0, 3, "BED"), entry(10, "across", 0, 2, 6, "CARBON")]
    read = {"1-across": "BAT", "2-down": "BED", "10-across": "CARBON"}
    answers, info, _ = fa.checked_answers(es, dict(read), None, {}, {"accepted": 3}, crossed=False, pid="times-1")
    check("a misread filter drops the read words but a held answer vouched (annotation, table) stands; the bare one goes",
          ([], ["2-down"], 0), (sorted(answers), info.get("heldMisread"), info["accepted"]))
    answers, info, _ = fa.checked_answers(es, {"10-across": "CARSON"}, None, {}, {"accepted": 1}, crossed=False, pid="times-1")
    check("... a read word the table lists as served is dropped, the held corrected one not named",
          ([], None), (sorted(answers), info.get("heldMisread")))
finally:
    fa.misread_word = fa_misread

# far_lag_cleared: the held answers read off another puzzle's grid go, the vouched ones and their annotations stay.
fits, dates, lag = fa.fits_lag, fa.held_dates, fa.far_lag_ids
fa.fits_lag = lambda *a, **k: False
fa.held_dates = lambda series: {}
fa.far_lag_ids = lambda: frozenset({"times-1"})
try:
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "times-1.json"
        path.write_text(json.dumps(puzzle(*held[:4])))
        verdict = {}
        cleared = fa.far_lag_cleared(verdict, puzzle(), "times", path, {"times-1": {"solutionFrom": "far"}})
        got = {fa.entry_id(e): (e.get("solution"), bool(e.get("annotation"))) for e in cleared["entries"]}
        check("far lag: a bare held answer is cleared; an annotated one and the table's corrected one keep answer and annotation",
              {"1-across": ("BAT", True), "2-down": (None, False), "3-down": ("TOE", True), "10-across": ("CARBON", False)}, got)
        check("... the verdict names only what went", ["2-down"], verdict.get("farLag"))
        path.write_text(json.dumps(puzzle(held[0], held[3])))
        check("... a file whose every answer is vouched is left as it is",
              None, fa.far_lag_cleared({}, puzzle(), "times", path, {"times-1": {"solutionFrom": "far"}}))
finally:
    fa.fits_lag, fa.held_dates, fa.far_lag_ids = fits, dates, lag

# keep_held_annotations: a reading laid over the file whole takes back the annotation of a clue and answer it left alone.
reading = puzzle(entry(1, "across", 0, 0, 3, "BAT"), entry(2, "down", 0, 0, 3, "BED"),
                 entry(3, "down", 2, 0, 3, "TAN"), entry(4, "down", 1, 0, 3, "ABC", text="another clue"))
was = puzzle(entry(1, "across", 0, 0, 3, "BAT", ANN), entry(2, "down", 0, 0, 3, "BED"),
             entry(3, "down", 2, 0, 3, "TOE", ANN), entry(4, "down", 1, 0, 3, "ABC", ANN, text="a clue"))
got = fa.keep_held_annotations(reading, was)
check("a whole-file reading takes back an annotation whose clue and answer are unchanged, not one whose answer or clue changed",
      (["1-across"], ["1-across"]), (got, [fa.entry_id(e) for e in reading["entries"] if e.get("annotation")]))

sys.exit(1 if fails else 0)
