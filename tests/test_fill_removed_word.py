#!/usr/bin/env python3
# A fill's "removedWord" (apply_solution.without_removed): where the preamble says each clue holds a superfluous word, a definition
# printed beside that word still sits at the end of its clue. Nowhere else, and only for a whole word the clue prints once.
# The clues are made up.
#
#     python3 tests/test_fill_removed_word.py
import _path  # puts tools/ on sys.path
import os
import sys

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import apply_solution
from _check import got_want_below as same, fails

SAYS = "Each clue contains one superfluous word, to be removed before solving."
CLUE = "Fish seen in a river basket"


def solved(definition, word=None, preamble=SAYS, clue=CLUE):
    """The refusals of a solve of CLUE as EEL that gives `definition`, and `word` as its "removedWord"."""
    p = {"id": "x-1", "preamble": preamble, "entries": [
        {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 3,
         "clue": {"text": clue, "enumeration": "3"}, "solution": "EEL"}]}
    return apply_solution.check_definitions(p, {"1-across": definition}, answers={"1-across": "EEL"},
                                            removed={"1-across": word} if word else None)


same("the word beside the definition is set aside", solved("a river", "basket"), [])
same("without it the definition is mid-clue", ["sits in the middle" in w for w in solved("a river")], [True])
same("another word does not move it to an end", ["sits in the middle" in w for w in solved("a river", "Fish")], [True])
same("a definition at the end stands as ever", solved("river basket"), [])
same("a definition may not take in the word", ["not words of the clue" in w for w in solved("river basket", "basket")], [True])
for name, word, more in (("a word the clue lacks", "net", {}), ("part of a word", "bask", {}),
                         ("a word printed twice", "a", {"clue": "Fish seen in a river of a basket"})):
    same(f"{name} is refused", ["not one whole word" in w for w in solved("a river", word, **more)], [True])
same("a preamble that says nothing of it gives no such word",
     ["does not say" in w for w in solved("a river", "basket", preamble="Chambers is recommended.")], [True])

sys.exit(1 if fails else 0)
