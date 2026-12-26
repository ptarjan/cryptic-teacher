#!/usr/bin/env python3
"""tools/fix_clue_text.py keeps what proved a clue's words when only its punctuation changes."""
import sys

import _path  # puts tools/ on sys.path
import fix_clue_text as F

DASH = "Scan text: a dash that lost its second space; judged from the text, the page not re-read"
READ = "Page readings: the cached line readings each hold the whole clue"
ROW = ["Mount horse avoiding re not nice", "Mount horse avoiding rear -he's not nice", READ]
MENDED = "Mount horse avoiding rear \u2014 he's not nice"
bad = 0


def check(what, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"FAIL: {what}\n  want {want!r}\n  got  {got!r}")


check("a dash mended keeps the reading that proved the words", F.joined_evidence(ROW, MENDED, DASH), f"{READ}. {DASH}")
check("mended twice says it once", F.joined_evidence([*ROW[:2], f"{READ}. {DASH}"], MENDED, DASH), f"{READ}. {DASH}")
check("other words need their own evidence", F.joined_evidence(ROW, "Mount mule avoiding rear", DASH), DASH)
check("a new reading of the page stands by itself", F.joined_evidence(ROW, MENDED, "Scan reads: " + MENDED), "Scan reads: " + MENDED)
check("a first correction has its own evidence", F.joined_evidence(None, MENDED, DASH), DASH)
print(f"fix_clue_text: {bad} failed")
sys.exit(1 if bad else 0)
