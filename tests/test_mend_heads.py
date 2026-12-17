#!/usr/bin/env python3
# A filed clue that lost its first printed line(s) (independent-3081 22-down "ended by doctor" for "Famous siege of a US city ended by
# doctor"): put back where the Tesseract reading and a RapidOCR reader print the same whole clue under the light's own number, closed by
# its count, the filed words its tail. The clue number of the column beside, set on the row, is no word of the clue.
#
#     python3 tests/test_mend_heads.py
import _path  # puts tools/ on sys.path
import mend_garbled_clues as M

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def word(x, y, text, w=60):
    return [x, y, x + w, y + 20, text]


# Two columns: numbers at x=10 and x=400. The right column's number "7" is set at the end of the left column's first line.
LINES = [(10, 0, 30, 20, "3"), (60, 0, 330, 20, "Famous siege of a US city"), (60, 30, 300, 50, "ended by doctor (5)"),
         (400, 0, 420, 20, "7"), (450, 0, 700, 20, "Other clue")]
WORDS = [word(10, 0, "3", 20), word(60, 0, "Famous"), word(130, 0, "siege"), word(200, 0, "of a US"), word(280, 0, "city"),
         word(400, 0, "7", 20), word(60, 30, "ended"), word(130, 30, "by"), word(170, 30, "doctor"), word(250, 30, "(5)."),
         word(450, 0, "Other"), word(520, 0, "clue")]
laid, held = M.times_lines(LINES, WORDS, 9)
check("a line's words are laid on its box, the stop after a count's bracket dropped",
      laid[1][4] == "Famous siege of a US city" and laid[2][4] == "ended by doctor (5)")

SEG = {"across": [], "down": [(3, "Famous siege of a US city ended by doctor", [5])]}
entry = {"number": 3, "direction": "down", "length": 5, "clue": {"text": "ended by doctor", "enumeration": "5"}}
both = {M.TIMES: SEG, "ch": SEG}
new, names, why = M.restoration(entry, both)
check("the lost first line is put back, the filed words kept", new == "Famous siege of a US city ended by doctor" and why is None)
check("both readers' names are given", names == ["ch", "times"])
check("one reader alone is not enough", M.restoration(entry, {M.TIMES: SEG})[0] is None)
other = {"across": [], "down": [(3, "Famous siege of a US town ended by doctor", [5])]}
check("readers that print different clues leave it", M.restoration(entry, {M.TIMES: SEG, "ch": other})[0] is None)
wrong = dict(entry, clue={"text": "ended by doctor", "enumeration": "6"}, length=6)
check("a count that is not the light's leaves it", M.restoration(wrong, both)[0] is None)
cut = dict(entry, clue={"text": "ed by doctor", "enumeration": "5"})
check("a first word the line broke is put back whole", M.restoration(cut, both)[0] == "Famous siege of a US city ended by doctor")
check("a clue the readings hold as filed is left", M.restoration(dict(entry, clue={"text": "Famous siege of a US city ended by doctor", "enumeration": "5"}), both)[0] is None)
fused = {"across": [], "down": [(3, "Famous 26.Greatly siege ended by doctor", [5])]}
check("a clue number run onto a word is not put back", M.restoration(entry, {M.TIMES: fused, "ch": fused})[0] is None)
twice = {"across": [], "down": [(3, "Famous siege siege ended by doctor", [5])]}
check("a word read twice in a row is not put back", M.restoration(entry, {M.TIMES: twice, "ch": twice})[0] is None)
eggs = {"across": [], "down": [(3, "Famous siege of scrambled eggs", [5])]}
run = dict(entry, clue={"text": "scrambledeggs", "enumeration": "5"})
check("filed words run together are set apart as the reading prints them", M.restoration(run, {M.TIMES: eggs, "ch": eggs})[0] == "Famous siege of scrambled eggs")
dash = {"across": [], "down": [(3, "Man joining tax collectors - one will succeed", [5])]}
tail = dict(entry, clue={"text": "- one will succeed", "enumeration": "5"})
check("a filed tail's opening hyphen is set as a dash once words stand before it",
      M.restoration(tail, {M.TIMES: dash, "ch": dash})[0] == "Man joining tax collectors \u2014 one will succeed")
puz = {"id": "test-1", "entries": [dict(entry, annotationWithheld={"why": "the first part of the clue is missing", "clue": "ended by doctor"})]}
done, left, rows = M.mend_puzzle(puz, {}, times=both)
check("a mend drops the withheld note that said the words were missing and quoted the cut clue",
      "annotationWithheld" not in puz["entries"][0] and puz["entries"][0]["clue"]["text"].startswith("Famous"))
print("fails:", fails)
raise SystemExit(1 if fails else 0)
