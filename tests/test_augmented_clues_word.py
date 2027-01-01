#!/usr/bin/env python3
# "augmented by one word": the clue holds a word to strike out (Listener 3322).
import _path  # puts tools/ on sys.path
import sys

import definitions
from _check import fails, quiet as check

for said in ("A THIRD of the clues have each been augmented by one word: in clue order, these augmentations form a quotation.",
             "The across clues have been lengthened by an extra word."):
    check(f"a removed word: {said}", definitions.removed_word_device({"preamble": said}, "1-across"))
for said in ("Twelve answers have each been augmented by one word before entry.",
             "Some clues lead to answers augmented by one letter.", "Each of the clues is normal."):
    check(f"none: {said}", not definitions.removed_word_device({"preamble": said}, "1-across"))

# The 16 clues a grant says hold a definition and a letter mixture may hold other words too; no other clue may.
mixed = {"preambleGrants": [{"grants": ["anagram", "definitionAnywhere"], "clues": ["27-across"],
                             "words": "Half the remaining clues each contain a definition and a letter mixture"}]}
check("a mixture clue", definitions.mixture_clue(mixed, "27-across"))
check("not another clue", not definitions.mixture_clue(mixed, "1-across"))
check("nor without the words", not definitions.mixture_clue(
    {"preambleGrants": [{"grants": ["anagram"], "clues": ["27-across"], "words": "Some clues are anagrams"}]}, "27-across"))

sys.exit(1 if fails else 0)
