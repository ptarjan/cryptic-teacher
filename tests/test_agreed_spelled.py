#!/usr/bin/env python3
# AGREE_SPELLED (mend_garbled_clues.agreed_whole): a blank, suspect or cut clue is laid the clue both cached RapidOCR readers print whole
# and spell alike (letters, spacing and marks aside), only where the held words are the head of it.
#
#     python3 tests/test_agreed_spelled.py
import _path  # puts tools/ on sys.path
import mend_garbled_clues as M

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def light(number, text, enum="4", length=4):
    return {"number": number, "direction": "down", "length": length, "clue": {"text": text, "enumeration": enum}}


def got(held, ch, en5, flagged=("1-down",)):
    puzzle = {"entries": [light(1, held), light(2, "Another clue entirely")]}
    pool = {"1-down": {"ch": ch, "en5": en5}}
    return M.agreed_whole(puzzle, flagged, pool=pool).get("1-down")


check("glued word: the readers' letters agree, the spaced text stands",
      got("In justice this island needsa change", ["In justice this island needsa change"], ["In justice this island needs a change"])
      == ("In justice this island needs a change", "In justice this island needsa change"))
check("spacing and a cut tail together (mend_text refuses a spacing-only edit)",
      got("It breaks the tape asa possible warm favourite this win",
          ["It breaks the tape as a possible warm favourite this winter"], ["It breaks the tape as a possible warm favourite this winter"])
      == ("It breaks the tape as a possible warm favourite this winter", "It breaks the tape asa possible warm favourite this win"))
check("a blank light is left alone (no held words to keep)",
      got("", ["To have this a march is to be first in the field"], ["To have this a march is to be first in the field"]) is None)
check("held words that are not the head of the agreed text are left alone (a reordered or spliced clue)",
      got("Bird not found in to be found in an aviary", ["Bird not to be found in an aviary"], ["Bird not to be found in an aviary"]) is None)
check("readers that spell different letters agree on nothing",
      got("In justice this island needsa change", ["In justice this island needsa change"], ["In justice this island needs a charge"]) is None)
check("a window's edge cut: a longer line of a reader runs past what the two agree on",
      got("Give evidence of French", ["Give evidence of Fre", "Give evidence of French attitude"], ["Give evidence of Fre"]) is None)
check("a light not flagged is never touched",
      got("In justice this island needsa change", ["In justice this island needsa change"], ["In justice this island needs a change"], flagged=()) is None)
check("a text holding a word the lexicon lacks is not laid",
      got("In justice this island needsa change", ["In justice this island needsa chanqe"], ["In justice this island needs a chanqe"]) is None)
check("a quote or bracket inside one token is words run together, not spaced",
      got('"R.A.F. warrior caged', ['"R.A.F.warrior caged"anag.(then labelled'], ['"R.A.F. warrior caged"anag. (then labelled']) is None)

raise SystemExit(1 if fails else 0)
