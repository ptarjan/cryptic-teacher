#!/usr/bin/env python3
# fa.capital_held / fa.capital_term (a term's capitals both readers print alike) and fa.split_glued_line's short runs
# (GLUED_SHORT: parted only where every part is a listed word). Plain script, no pytest:
#     python3 tests/test_capital_held.py
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa  # noqa: E402

bad = 0


def check(name, want, got):
    global bad
    if want != got:
        bad += 1
        print(f"FAIL {name}: want {want!r} got {got!r}")


for tok, want in (("pH", True), ("PhD,", True), ("MoD", True), ("ChildLine", True), ("MySpace?", True),
                  ("pAroduction", False), ("TheycloseMadejskiStadium", False), ("DieFeencomposed", False)):
    check("capital_term " + tok, want, fa.capital_term(tok))
clue = "Acidity measure of the soil, pH reading (4)"
check("both readers alike", ["pH"], fa.capital_held(clue, [clue, clue]))
check("one reader alone", [], fa.capital_held(clue, [clue, "Acidity measure of the soil, ph reading (4)"]))
check("one reading", [], fa.capital_held(clue, [clue, None]))
# A short glued run is parted at the other reader's breaks when every part is a word.
check("short glued run parted", "He walked to the land of dreams",
      fa.split_glued_line("He walked totheland of dreams", "He walked to the land of dreams"))
check("short run, parts no words", "He walked zzqxyland of dreams",
      fa.split_glued_line("He walked zzqxyland of dreams", "He walked zzqxy land of dreams"))
check("word left alone", "He walked home", fa.split_glued_line("He walked home", "He walked ho me"))
print("ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
