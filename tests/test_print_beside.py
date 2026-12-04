#!/usr/bin/env python3
# Print beside a clue (a help-line ad, a graphic's letters, the next column) stays out of the clue's words.
#
#     python3 tests/test_print_beside.py
#
# independent-5647 18 down, independent-5676 1 down, independent-7323 23 across: the Independent's grey phone-help ad
# stands under the clue columns across a gutter; the word-level reader's pieces of it on the near side were laid as the
# clue's words ("Political scandal - Reagan involved Can't wait Single clues 09068 446 001. All A with it"). times-23318's
# 2 down read "against the current H trend": a graphic's letter 127 px right of the line. times-21877's 24 across held
# "paper holder (8,3) ance arm." (words after its own count) over a clean reread, its annotation keeping it. Geometry is
# the cached readings' own. In memory, a fake HOME.
import _path  # puts tools/ on sys.path
import os
import tempfile

TMP = tempfile.mkdtemp(prefix="print_beside_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import file_archive_org_puzzles as fa

fails = 0
def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


# independent-5647: the ad's boxes cross the gutter at x 1185; Tesseract's words lie either side of it.
ad1 = (1111, 2451, 1666, 2474, "Can't wait until tomorrow? Call now for help with today's solutions")
ad2 = (982, 2478, 1795, 2500, "Single clues 09068 446 001. All Across/Down clues 09068 446 002 Calls cost 60p/min.")
tess = [[(1113, 2454, 1155, 2470, "Can't"), (1159, 2454, 1195, 2470, "wait"), (1200, 2454, 1236, 2470, "until"),
         (1240, 2454, 1333, 2470, "tomorrow?")],
        [(984, 2482, 1023, 2499, "Single"), (1027, 2482, 1061, 2495, "clues"), (1065, 2482, 1111, 2495, "09068"),
         (1179, 2482, 1193, 2495, "All"), (1197, 2482, 1283, 2495, "Across/Down")],
        [(844, 2404, 915, 2419, "Political"), (921, 2405, 988, 2418, "scandal"), (1082, 2404, 1155, 2418, "involved")]]
reading = {"ch": [[ad1], [ad2], [(807, 2401, 1155, 2422, "18Political scandal-Reaganinvolved")]], "times": tess}
notices = fa.across_notices(reading, [1185], ["times"])
check("both ad boxes are notices", set(notices) == {ad1[:4], ad2[:4]}, str(notices))
check("the clue's own box is no notice", (807, 2401, 1155, 2422) not in notices)
left = [[w[4] for w in fa.notice_dropped(r, frozenset(notices))] for r in tess]
check("the ad's words are out of the clue column", left[0] == [] and left[1] == [] and left[2] == ["Political", "scandal", "involved"],
      str(left))
# Two columns' continuation lines read as one box have the gutter's white between their words: no notice.
merged = [[(900, 100, 1500, 124, "the rest of one clue and the other's")]]
words = [[(900, 100, 1100, 120, "the"), (1210, 100, 1500, 120, "other")]]
check("two columns read as one box are no notice", fa.across_notices({"ch": merged, "times": words}, [1185], ["times"]) == [])
check("no word-level evidence, no notice", fa.across_notices({"ch": merged}, [1185], []) == [])

# times-23318 2 down: "H" is a graphic's letter far right of the line.
row = [(1376, 1946, 1758, 1972, "2 Puts out papers against the current"), (1885, 1962, 1899, 1976, "H")]
other = [(1379, 1917, 1780, 1941, "1 Passed up, Charlie declines sweets (8)")]
got = fa.stray_runs([other, row, [(1399, 1975, 1490, 2000, "trend (8)")]])
check("a letter far right of the line goes", [w[4] for w in got[1]] == ["2 Puts out papers against the current"], str(got))
check("a count set apart stays", [w[4] for w in fa.stray_runs([[(10, 0, 200, 20, "A long clue line"), (400, 0, 440, 20, "(5)")],
                                                                 [(10, 30, 200, 50, "another one")]])[0]] == ["A long clue line", "(5)"])
check("a number set apart from its words stays", len(fa.stray_runs([[(10, 0, 30, 20, "21"), (120, 0, 400, 20, "Accurate detailed")],
                                                                    [(10, 30, 200, 50, "x y z")]])[0]) == 2)
cols = [[(10, 0, 200, 20, "a clue line"), (400, 0, 600, 20, "3 Next column")] for _ in range(4)]
check("a window of two numbered columns is left whole", fa.stray_runs(cols) == cols)

# times-21877 24 across: the held clue holds its count with words after it; the reread is the line.
def entry(number, text, enum, annotation=None):
    e = {"number": number, "direction": "across", "length": 11, "clue": {"text": text, "enumeration": enum}}
    if annotation:
        e["annotation"] = annotation
    return e
old = {"id": "times-21877", "entries": [entry(24, "Government department name for paper holder (8,3) ance arm.", "8,3", {"definition": "x"})]}
now = {"24-across": {"text": "Government department name for paper holder", "enumeration": "8,3"}}
check("words after the own count are replaced by the clean reread", fa.count_tail_lights(old, now) == {"24-across"})
check("glue_mended takes it (annotated clue too)", fa.glue_mended(old, {"entries": [{"number": 24, "direction": "across", "clue": now["24-across"]}]}) == {"24-across"})
now2 = {"24-across": {"text": "Another clue entirely", "enumeration": "8,3"}}
check("a different reread does not", fa.count_tail_lights(old, now2) == set())
print("FAILED" if fails else "all ok")
raise SystemExit(1 if fails else 0)
