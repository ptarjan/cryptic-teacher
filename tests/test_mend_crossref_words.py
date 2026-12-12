#!/usr/bin/env python3
# A words-less `gives` block that stands for the clue's one cross-reference number (times-14127 1A, "about 6")
# is given that number as `words` and its offset as `at`; an ambiguous clue, a themed puzzle and a leaf the
# validator never refuses are left alone.
#
#     python3 tests/test_mend_crossref_words.py
import copy

import _path  # puts tools/ on sys.path
import mend_crossref_words as M

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def stooge(clue="Fall-guy gets worried about 6", extra=None, **top):
    tree = {"op": "container",
            "indicators": [{"text": "about", "at": clue.index("about"), "note": "about wraps"}],
            "parts": [{"op": "anagram",
                       "indicators": [{"text": "worried", "at": clue.index("worried"), "note": "disturbed"}],
                       "parts": [{"words": "gets", "at": clue.index("gets")}]},
                      {"at": 27, "gives": "OO", "note": "6 down is DUCKS, scores of nought"}]}
    entry = {"number": 1, "direction": "across", "length": 6, "solution": "STOOGE",
             "clue": {"text": clue, "enumeration": "6"},
             "annotation": {"definitions": [{"text": "Fall-guy", "at": 0}], "wordplay": tree,
                            "explanation": {}, "features": {}}}
    return {"id": "t-1", "entries": [entry], **top}


p = stooge()
done, left = M.mend_puzzle(p)
leaf = p["entries"][0]["annotation"]["wordplay"]["parts"][1]
check("one number, one words-less leaf: mended", done == ["1A"] and not left)
check("words is the number and at its offset", leaf["words"] == "6" and leaf["at"] == 28)
check("keys keep words, at, gives, note order", list(leaf) == ["words", "at", "gives", "note"])
check("a second pass finds nothing", M.mend_puzzle(p) == ([], []))

p = stooge(preamble="Some answers are themed.")
before = copy.deepcopy(p)
check("a puzzle with a preamble is left alone", M.mend_puzzle(p) == ([], []) and p == before)

p = stooge("Fall-guy gets worried about 6 and 7")
before = copy.deepcopy(p)
done, left = M.mend_puzzle(p)
check("two numbers: listed, not decided", not done and len(left) == 1 and p == before)

p = stooge("Fall-guy gets worried about 6 (6, two words)")
done, left = M.mend_puzzle(p)
check("the printed count is no cross-reference", done == ["1A"] and not left)

p = stooge("Fall-guy gets worried about it")
before = copy.deepcopy(p)
check("no number: untouched", M.mend_puzzle(p) == ([], []) and p == before)

raise SystemExit(1 if fails else 0)
