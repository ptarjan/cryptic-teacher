#!/usr/bin/env python3
# A preamble whose clues are running text hiding a definition and a letter mixture of each answer (Azed's
# mini-reviews, azed-2350, and couplets, azed-2436) leaves the words between unfiled: linkVocab judges none
# of them there. An ordinary puzzle's clue with the same padding is refused as before.
import _path  # puts tools/ on sys.path
import sys

import definitions
import validate_shape_warn
from _check import silent_noted_what_got_want as same, fails


REVIEW = ("Each 'mini-review' contains both a definition (one word or more) and a mixture or reversal of the "
          "letters (beginning at the beginning or ending at the end of a word in the clue) of the three answers "
          "indicated by the clue numbers (in the correct order). Definitions and letter mixtures never overlap.")
COUPLET = ("Each vaguely amatory couplet contains both a definition (one word or more) and a mixture of the "
           "letters (beginning at the beginning or ending at the end of a word in the clue) of the two answers.")
CRACKER = ("Each numbered clue contains both a definition (one or two words) and the jumbled letters of the answer. "
           "Definitions and jumbles never overlap.")
ORDINARY = "Each clue contains a definition and an anagram of the answer; a word is hidden in the grid."
same("a mini-review preamble", definitions.running_text_device({"preamble": REVIEW}), True)
same("a couplet preamble", definitions.running_text_device({"preamble": COUPLET}), True)
same("a cracker-joke preamble", definitions.running_text_device({"preamble": CRACKER}), True)
same("an ordinary preamble", definitions.running_text_device({"preamble": ORDINARY}), False)
same("no preamble", definitions.running_text_device({}), False)

CLUE = "A report on today's trade union management, competent in principle"
TREE = {"words": "A report", "at": 0, "gives": "ABC"}
ANN = {"definitions": [{"text": "principle", "at": CLUE.index("principle")}]}
same("the same padding in an ordinary clue is refused",
     "trade" in validate_shape_warn.link_vocab_misuse(TREE, ANN, CLUE), True)
same("under a running-text preamble it is not judged",
     validate_shape_warn.link_vocab_misuse(TREE, {**ANN, "_runningText": True}, CLUE), "")

if fails:
    print("\n".join(fails))
    sys.exit(1)
print("ok")
