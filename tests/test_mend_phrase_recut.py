#!/usr/bin/env python3
# A `phrase` reading that cuts the answer where the grid's enumeration does is refused by
# validate_shape_ops.phrase_recut ("the reading cuts the answer where its enumeration does"; about 3% of
# annotation sessions lost a turn to it). annotation.double_def_for_phrase_recut and
# annotate_check.mend_phrase_recut write the double definition the refusal asks for, only when the
# submission already gives a note for both stretches (the def's may be the clue's definitionFit); clues are from the 12-20 runs.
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


RED = "A much sought after Communist job for Victoria?"
GLOSS = "It is a British variety of fruit with rosy skin, used for eating and for jam."
RED_M = {"wp": "phrase([A much sought after Communist job], \"RED PLUM\")", "def": "Victoria?",
         "notes": {"A much sought after Communist job": "a left-winger is called by a colour, and a prized post is "
                                                        "called by the name of a fruit"},
         "definitionFit": GLOSS, "andLit": True}
mended = annotation.double_def_for_phrase_recut(RED_M, RED, "(3,4)", "REDPLUM")
check("no def note: the definitionFit gloss is the def's note; two defs in clue order, no wp",
      bool(mended) and mended["def"] == ["A much sought after Communist job", "Victoria?"] and "wp" not in mended
      and mended["notes"]["Victoria?"] == GLOSS and "andLit" not in mended)
check("the phrase words keep their own note and the gloss stays in its slot",
      bool(mended) and mended["notes"]["A much sought after Communist job"] == RED_M["notes"][
          "A much sought after Communist job"] and mended["definitionFit"] == GLOSS)
check("the refusal fires on the original", bool(V.phrase_recut(wordplay.parse(RED_M["wp"], RED), "(3,4)")))
own = {**RED_M, "notes": {**RED_M["notes"], "Victoria?": "a plum variety named after the queen"}}
check("a def's own note wins over the gloss",
      annotation.double_def_for_phrase_recut(own, RED, "(3,4)")["notes"]["Victoria?"] == "a plum variety named after the queen")

ALL = "Is there no one left in a good state?"
allr = {"wp": "phrase([Is there no one left], \"ALL RIGHT\")", "def": "in a good state",
        "notes": {"Is there no one left": "if nobody is on the left, everybody must be on the other side"},
        "definitionFit": "Something in a good state is fine, or in satisfactory order."}
check("ALL RIGHT is mended", annotation.double_def_for_phrase_recut(allr, ALL, "(3,5)", "ALLRIGHT") is not None)

WHEEL = "Professorship of locomotion for one whose standing is weak?"
wheel = {"wp": "phrase([Professorship of locomotion], \"WHEEL CHAIR\")", "def": "for one whose standing is weak?",
         "notes": {"Professorship of locomotion": "a professor's post is a chair, and the wheel stands for the subject",
                   "for one whose standing is weak?": "this says who the object is for, not what it is"},
         "definitionFit": "It carries a person who cannot easily stay on their feet."}
check("a def note that is a meta-comment is not reused", annotation.double_def_for_phrase_recut(wheel, WHEEL, "(5,5)") is None)

SKY = "Vapour trail marking the horizon"
sky = {"wp": "phrase([Vapour trail], \"SKY LINE\")", "def": "marking the horizon",
       "notes": {"Vapour trail": "the white streak an aircraft leaves, described here in two short words"},
       "definitionFit": "It is the outline seen where the land meets the heavens."}
check("a phrase-words note that talks about the wording is not reused",
      annotation.double_def_for_phrase_recut(sky, SKY, "(3,4)") is None)

POT = "Whatever's available from good fortune at snooker?"
pot = {"wp": "phrase([good fortune at snooker], \"POT LUCK\")", "def": "Whatever's available",
       "notes": {"good fortune at snooker": "a three-letter name for the shot, and a four-letter word for fortune"}}
check("no gloss and no def note: left for the refusal", annotation.double_def_for_phrase_recut(pot, POT, "(3,4)") is None)
check("a gloss that names the answer is not reused",
      annotation.double_def_for_phrase_recut({**RED_M, "definitionFit": "It is a red plum."}, RED, "(3,4)", "REDPLUM") is None)

ARM = "Human depression a militant demand by the miners"
arm = {"wp": "phrase<produces>([a militant demand by the miners], \"ARM PIT\")", "def": "Human depression",
       "notes": {"Human depression": "a hollow", "a militant demand by the miners": "arm, then a mine"}}
check("an indicator word is never lost: left", annotation.double_def_for_phrase_recut(arm, ARM, "(3,3)") is None)

NOMEN = {"wp": "phrase([Only females], \"NO MEN\")", "def": "a name", "notes": {"Only females": "no men", "a name": "x"}}
check("a reading the enumeration does not cut is left",
      annotation.double_def_for_phrase_recut(NOMEN, "Only females a name", "(5)") is None)
check("a hyphenated enumeration counts too",
      annotation.double_def_for_phrase_recut(RED_M, RED, "(3-4)") is not None)
check("a wp that is not a lone phrase is left",
      annotation.double_def_for_phrase_recut({**RED_M, "wp": "cd([Victoria?])"}, RED, "(3,4)") is None)

with tempfile.TemporaryDirectory() as d:
    puzzle = Path(d) / "independent-2028.json"
    puzzle.write_text(json.dumps({"id": "independent-2028", "entries": [
        {"number": 1, "direction": "down", "clue": {"text": RED, "enumeration": "(3,4)"}, "solution": "REDPLUM"},
        {"number": 2, "direction": "down", "clue": {"text": POT, "enumeration": "(3,4)"}, "solution": "POTLUCK"}]}))
    pending = Path(d) / "pending.json"
    pending.write_text(json.dumps({"1-down": RED_M, "2-down": pot}))
    changed = C.mend_phrase_recut(puzzle, pending)
    out = json.loads(pending.read_text())
    check("annotate_check mends the one with both notes and leaves the other",
          changed == ["1-down"] and "wp" not in out["1-down"] and out["2-down"] == pot)

raise SystemExit(1 if fails else 0)
