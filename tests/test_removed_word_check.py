#!/usr/bin/env python3
# A hint's `removedWord` is checked: the preamble must let the clue hold such a word, and the word must be the clue's own
# and no part of the definition. The check read a view that left the key out, so it never ran until 12-30. The clues
# published in the meantime on puzzles with no preamble warn, for the very word they hold; a definition quoted over the
# word at one end is cut by code; and a run whose walkthrough names the word has the field filled.
#
#     python3 tests/test_removed_word_check.py
import copy

import _path  # puts tools/ on sys.path
import annotate_check
import definitions
import validate_annotations as V
import wordplay
from _check import indented as check, fails

CLUE = "Film star holding government memo providing study"
SURPLUS = "Each clue contains a superfluous word."


def puzzle(word, preamble=SURPLUS, define="study", pid="x-1"):
    at = CLUE.index(define)
    tree = wordplay.locate(wordplay.parse("ins<holding>([Film star]GARBO, [government]G)", CLUE), CLUE)
    ann = {"definitions": [{"text": define, "at": at}], "wordplay": tree, "explanation": {}, "features": {}}
    return {"id": pid, **({"preamble": preamble} if preamble else {}), "entries": [
        {"number": 4, "direction": "across", "position": {"x": 0, "y": 0}, "length": 6, "solution": "GARGBO",
         "clue": {"text": CLUE, "enumeration": "6"}, "annotation": {**ann, **({"removedWord": word} if word else {})}}]}


def said(p):
    _, errors, warnings = V.validate_puzzle(p)
    return [m for m in errors if "removedWord" in m and not m.startswith("schema")], [m for m in warnings if "removedWord '" in m]


check("a word the preamble takes out passes", said(puzzle("memo")) == ([], []))
check("no removedWord, nothing said", said(puzzle(None)) == ([], []))
errors, _ = said(puzzle("memo", preamble="Two lights are unclued."))
check("a preamble that says nothing of it refuses the word", len(errors) == 1 and "describes no word" in errors[0])
check("so does a puzzle with none", len(said(puzzle("memo", preamble=None))[0]) == 1)
errors, _ = said(puzzle("letter"))
check("a word the clue does not hold is refused", len(errors) == 1 and "no whole word" in errors[0])
errors, _ = said(puzzle("providing", define="providing study"))
check("so is one at an end of the definition", len(errors) == 1 and "leave it out of `def`" in errors[0])

known = puzzle("memo", preamble=None, pid="genius-62")
errors, warnings = said(known)
check("one published before the check ran warns", errors == [] and len(warnings) == 1)
known["entries"][0]["annotation"]["removedWord"] = "providing"
check("another word on that very clue is refused", len(said(known)[0]) == 1)

p = puzzle("providing", define="providing study")
check("the mender cuts the definition back", definitions.mend_removed_word_ends(p) == (["4-across 'providing study' to 'study'"], [])
      and p["entries"][0]["annotation"]["definitions"] == [{"text": "study", "at": CLUE.index("study")}])
check("and the hint then passes", said(p) == ([], []))
for name, q in (("a right one", puzzle("memo")), ("one no preamble licenses", puzzle("providing", None, "providing study")),
                ("a word that is the whole definition", puzzle("study"))):
    was = copy.deepcopy(q)
    check(f"{name} is left alone", definitions.mend_removed_word_ends(q) == ([], []) and q == was)
for text, word, want in (("recoil, disgusted", "disgusted", ("recoil", 7)), ("Open country partly", "open", ("country partly", 12)),
                         ("good digestion/eyesight", "eyesight", ("good digestion", 7)), ("one drawing room", "drawing", None),
                         ("Time after time", "time", None)):
    check(f"{text!r} less {word!r}", definitions.without_removed_end({"text": text, "at": 7}, word) == want)


class Draft:
    def __init__(self, preamble=SURPLUS):
        self.puzzle = {"preamble": preamble}

    def clue(self, eid):
        return CLUE


def filled(walkthrough, preamble=SURPLUS, **more):
    a = {"def": "study", "wp": "ins<holding>([Film star]GARBO, [government]G)", "walkthrough": walkthrough, **more}
    return annotate_check.fill_removed_word(a, "4-across", Draft(preamble)), a.get("removedWord")


check("the word its walkthrough names is filed", filled("'memo' is the superfluous word.") == (True, "memo"))
check("said the other way round too", filled("The redundant word is 'Memo'.") == (True, "memo"))
check("not without a preamble that allows it", filled("'memo' is the superfluous word.", "Plain.") == (False, None))
check("not a word the wordplay uses", filled("'holding' is the superfluous word.") == (False, None))
check("not a word of the definition", filled("'study' is the superfluous word.") == (False, None))
check("not when two are named", filled("'memo' is the extra word; 'providing' is the extra word.") == (False, None))
check("not when none is", filled("Greta Garbo, with a letter in her.") == (False, None))
check("one already given stands", filled("'memo' is the superfluous word.", removedWord="providing") == (False, "providing"))

raise SystemExit(1 if fails else 0)
