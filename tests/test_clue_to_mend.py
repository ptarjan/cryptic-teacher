#!/usr/bin/env python3
# The mend of a quoted misread reads the clue as already corrected.
#
#     python3 tests/test_clue_to_mend.py
#
# cryptic-21452 5A: the check that filed the run's row ("Clevis, a Carolinglan" ->
# "Clovis, a Carolingian") said OK; the burn's check, on the _ann file with its
# printedClue already filed, re-derived a one-word fix from the quotes against the
# row's SERVED text and filed it over the fuller correction, so the apply refused.
import _path  # puts tools/ on sys.path
import annotate_check as AC
import mend_misprinted_clue as M

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

SERVED = "Thus Clevis, a Carolinglan, holding all his eggs in one basket!"
PRINTED = "Thus Clovis, a Carolingian, holding all his eggs in one basket!"
row = [SERVED, PRINTED, "OCR misread: Clevis, Carolinglan"]
ann = {"def": "all his eggs in one basket", "wp": "hid<holding>([Thus Clovis, a Carolingian]OVISAC)"}
check("with a row filed the clue read is the printed one", AC.clue_to_mend(row, SERVED) == PRINTED)
check("with none it is the file's text", AC.clue_to_mend(None, SERVED) == SERVED)
check("a row that served a blank clue reads as its printed words", AC.clue_to_mend(["", PRINTED, "why"], "") == PRINTED)
check("against the corrected clue the quotes need no further mend", M.mend(ann, AC.clue_to_mend(row, SERVED), True) is None)
raise SystemExit(1 if fails else 0)
