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
FILMS = ("THIS WEEK's films and reviews each contain a definition and a consecutive letter mixture of the answer. The same "
         "character must be removed whenever it occurs from each day's answers.")
ORDINARY = "Each clue contains a definition and an anagram of the answer; a word is hidden in the grid."
same("a mini-review preamble", definitions.running_text_device({"preamble": REVIEW}), True)
same("a couplet preamble", definitions.running_text_device({"preamble": COUPLET}), True)
same("a cracker-joke preamble", definitions.running_text_device({"preamble": CRACKER}), True)
same("a film-review preamble", definitions.running_text_device({"preamble": FILMS}), True)
same("an ordinary preamble", definitions.running_text_device({"preamble": ORDINARY}), False)
same("no preamble", definitions.running_text_device({}), False)

CLUE = "A report on today's trade union management, competent in principle"
TREE = {"words": "A report", "at": 0, "gives": "ABC"}
ANN = {"definitions": [{"text": "principle", "at": CLUE.index("principle")}]}
same("the same padding in an ordinary clue is refused",
     "trade" in validate_shape_warn.link_vocab_misuse(TREE, ANN, CLUE), True)
same("under a running-text preamble it is not judged",
     validate_shape_warn.link_vocab_misuse(TREE, {**ANN, "_runningText": True}, CLUE), "")

RUN = {"op": "hidden", "parts": [{"words": "Betsy Strictly", "at": 4, "gives": "TSYSTR"}]}
TRYST = {"op": "anagram", "parts": [RUN]}


def faulty(tree, preamble=FILMS):
    return bool(definitions.consecutive_mixture_fault({"preamble": preamble}, tree))


same("an anagram of one hidden run is the mixture the preamble promises", faulty(TRYST), False)
same("letters from two places are no consecutive mixture", faulty({"op": "anagram", "parts": [RUN, RUN]}), True)
same("nor are words anagrammed whole", faulty({"op": "anagram", "parts": [{"words": "Betsy", "at": 4, "gives": "BETSY"}]}), True)
same("nor is a clue called cryptic", faulty({"op": "cryptic", "parts": [{"words": "Board meetings", "at": 40}]}), True)
same("nor a run in its own order", faulty(RUN), True)
same("another page's clues are not asked", faulty(RUN, CRACKER), False)

if fails:
    print("\n".join(fails))
    sys.exit(1)
print("ok")
