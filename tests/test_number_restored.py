#!/usr/bin/env python3
# fa.number_restored: a clue-opening line a reader lost the number of gets the number another reader prints at that row.
#
#     python3 tests/test_number_restored.py
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


# (top, bottom, left, right, text)
ch = [[(4181, 4207, 210, 440, "being a learner (7)"), (4212, 4238, 186, 530, "Mean to affrm how old you"),
       (4236, 4261, 214, 298, "are (7)"), (4263, 4292, 186, 488, "5 People sometimes fell")]]
word = [[(4181, 4204, 190, 436, "being a learner (7)"), (4215, 4237, 187, 477, "4 affirm how ld YOU")]]
out, n = fa.number_restored({"ch": ch, "times": word})
check("number put to the numberless line", "4 Mean to affrm how old you", out["ch"][0][1][4])
check("one line restored", 1, n)
check("continuation line left", "are (7)", out["ch"][0][2][4])
check("reader with the number untouched", False, "times" in out)
out, n = fa.number_restored({"ch": ch})
check("one reader alone restores nothing", 0, n)
rival = [[(4216, 4236, 187, 477, "9 other words")]]
out, n = fa.number_restored({"ch": ch, "times": word, "en5": rival})
check("readers disagreeing on the number restore nothing", 0, n)
sys.exit(1 if fails else 0)
