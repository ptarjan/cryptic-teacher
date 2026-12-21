#!/usr/bin/env python3
# A `phrase` reading that cuts the answer where the grid's enumeration does is refused by
# validate_shape_ops.phrase_recut ("the reading cuts the answer where its enumeration does"; about 3% of
# annotation sessions lost a turn to it). annotation.double_def_for_phrase_recut and
# annotate_check.mend_phrase_recut write the double definition the refusal asks for, only when the
# submission already gives a note for both stretches; clues are from the 12-20 runs.
#
#     python3 tests/test_mend_phrase_recut.py
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import annotate_check as C
import annotation
import validate_shape_ops as V
import wordplay

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


SKY = "Vapour trail marking the horizon"
SKY_M = {"wp": "phrase([Vapour trail], \"SKY LINE\")", "def": "marking the horizon",
         "notes": {"Vapour trail": "the white streak an aircraft leaves, a long thin mark drawn overhead",
                   "marking the horizon": "the outline where land or buildings meet the air above"},
         "andLit": False}
mended = annotation.double_def_for_phrase_recut(SKY_M, SKY, "(3,4)")
check("both notes given: two defs in clue order, no wp",
      bool(mended) and mended["def"] == ["Vapour trail", "marking the horizon"] and "wp" not in mended)
check("the notes are the submission's own", bool(mended) and mended["notes"] == SKY_M["notes"])
check("the refusal fires on the original", bool(V.phrase_recut(wordplay.parse(SKY_M["wp"], SKY), "(3,4)")))

POT = "Whatever's available from good fortune at snooker?"
pot = {"wp": "phrase([good fortune at snooker], \"POT LUCK\")", "def": "Whatever's available",
       "notes": {"good fortune at snooker": "a pot is a shot that sends a ball into a pocket"}}
check("no note for the def: left for the refusal", annotation.double_def_for_phrase_recut(pot, POT, "(3,4)") is None)

ARM = "Human depression a militant demand by the miners"
arm = {"wp": "phrase<produces>([a militant demand by the miners], \"ARM PIT\")", "def": "Human depression",
       "notes": {"Human depression": "a hollow", "a militant demand by the miners": "arm, then a mine"}}
check("an indicator word is never lost: left", annotation.double_def_for_phrase_recut(arm, ARM, "(3,3)") is None)

NOMEN = {"wp": "phrase([Only females], \"NO MEN\")", "def": "a name", "notes": {"Only females": "no men", "a name": "x"}}
check("a reading the enumeration does not cut is left",
      annotation.double_def_for_phrase_recut(NOMEN, "Only females a name", "(5)") is None)
check("a hyphenated enumeration counts too",
      annotation.double_def_for_phrase_recut(SKY_M, SKY, "(3-4)") is not None)
check("a wp that is not a lone phrase is left",
      annotation.double_def_for_phrase_recut({**SKY_M, "wp": "cd([Vapour trail])"}, SKY, "(3,4)") is None)

with tempfile.TemporaryDirectory() as d:
    puzzle = Path(d) / "independent-2028.json"
    puzzle.write_text(json.dumps({"id": "independent-2028", "entries": [
        {"number": 1, "direction": "down", "clue": {"text": SKY, "enumeration": "(3,4)"}, "solution": "SKYLINE"},
        {"number": 2, "direction": "down", "clue": {"text": POT, "enumeration": "(3,4)"}, "solution": "POTLUCK"}]}))
    pending = Path(d) / "pending.json"
    pending.write_text(json.dumps({"1-down": SKY_M, "2-down": pot}))
    changed = C.mend_phrase_recut(puzzle, pending)
    out = json.loads(pending.read_text())
    check("annotate_check mends the one with both notes and leaves the other",
          changed == ["1-down"] and "wp" not in out["1-down"] and out["2-down"] == pot)

raise SystemExit(1 if fails else 0)
