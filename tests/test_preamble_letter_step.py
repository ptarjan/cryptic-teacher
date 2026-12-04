#!/usr/bin/env python3
# What a preamble licenses with no clue word, and only then: a letter step (Genius 194, 279), a hidden
# anagram (Araucaria, cryptic-24355), the extra word of a "clue" hiddenLetter (Genius 275), the wordplay
# that builds the entered form (Genius 158), an `added` letter (Azed 2250).
import _path  # puts tools/ on sys.path
import sys

import definitions
import hidden_messages
import validate_shape_warn
from validate_shape_ops import (check_device_ops, letter_step_ops, preamble_device_ops, preamble_letter_step,
                                stamp_device_ops)

fails = []


def same(what, got, want):
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


def tree_of(ann, preamble):
    return stamp_device_ops(ann, preamble)["wordplay"]


G194 = ("Six solutions are related; their clues are normal but the definitions in their clues have been swapped "
        "around. With eight other solutions, a single letter from one of the original six must be added to the "
        "wordplay in their clues. With the remaining eight solutions, a single letter from the original six "
        "must be removed from their wordplay.")
G279 = "In all but eight clues, wordplay omits a letter. Solvers must complete the puzzle."
PLAIN = "Answers are entered reversed."

same("194 reads as a letter step", preamble_letter_step(G194), True)
same("279 reads as a letter step", preamble_letter_step(G279), True)
same("a plain preamble is none", preamble_letter_step(PLAIN), False)
same("no preamble is none", preamble_letter_step(None), False)

DEL = {"op": "deletion", "parts": [{"words": "hotel", "at": 0, "gives": "MOTEL"}, {"gives": "M"}]}
CON = {"op": "container", "parts": [{"words": "ran", "at": 0, "gives": "RAN"}, {"gives": "I"}]}
for name, tree in (("deletion", DEL), ("container", CON)):
    ann = {"wordplay": tree}
    got = tree_of(ann, G194)
    same(f"a bare-letter {name} is stamped under a letter step", got.get("device"), True)
    same(f"it is signed by the preamble", check_device_ops({"wordplay": got}, G194), [])
    same(f"nothing is stamped without a letter step ({name})", stamp_device_ops(ann, PLAIN) is ann, True)
    same(f"a device {name} is refused under a plain preamble", check_device_ops({"wordplay": {**tree, "device": True}}, PLAIN),
         [name])

# Not every unindicated op under a letter step: two clue-word parts, or an indicator, stay as they were.
TWO = {"op": "container", "parts": [{"words": "a", "at": 0, "gives": "A"}, {"words": "b", "at": 2, "gives": "B"}]}
same("a container of two clue-word pieces is no letter step", letter_step_ops(TWO), set())
IND = {**CON, "indicators": [{"text": "in", "at": 4}]}
same("an indicated container is left alone", letter_step_ops(IND), set())
BOTH = {"op": "container", "parts": [{"gives": "A"}, {"gives": "B"}]}
same("a container of two bare letters is no letter step", letter_step_ops(BOTH), set())

# A hidden anagram the preamble announces.
ARAU = "Each clue contains both a definition and a hidden anagram of the solution; they may overlap."
same("a hidden anagram signs both ops", preamble_device_ops(ARAU), {"anagram", "hidden"})
same("a preamble that only mentions an anagram signs none", preamble_device_ops("Anagram indicators are omitted."), set())
AZED_COUPLET = ("Each couplet contains both a definition and a mixture of the letters (beginning at the beginning "
                "or ending at the end of a word in the clue) of the two answers.")
same("an Azed couplet's letter run is hidden and mixed", preamble_device_ops(AZED_COUPLET), {"anagram", "hidden"})
HA = {"op": "anagram", "parts": [{"op": "hidden", "parts": [{"words": "x y", "at": 0}]}]}
got = tree_of({"wordplay": HA}, ARAU)
same("both ops stamped", (got.get("device"), got["parts"][0].get("device")), (True, True))
same("not stamped under a plain preamble", stamp_device_ops({"wordplay": HA}, PLAIN) is not None
     and "device" in stamp_device_ops({"wordplay": HA}, PLAIN)["wordplay"], False)

# The extra word a "clue" hiddenLetter reads is no link word.
CLUE = "Argument with concert country club"
ANN = {"definitions": [{"text": "country club", "at": 22}]}
TREE = {"words": "Argument", "at": 0, "gives": "TIFF"}
same("an unclaimed non-vocabulary word is a link misuse", "concert" in validate_shape_warn.link_vocab_misuse(TREE, ANN, CLUE), True)
ANN2 = {**ANN, "hiddenLetter": {"kind": "clue", "letter": "C", "at": 14}}
same("the extra word the hiddenLetter reads is claimed", validate_shape_warn.link_vocab_misuse(TREE, ANN2, CLUE), "")
same("the span is the whole word", definitions.extra_word_span(ANN2, CLUE), (14, "concert"))
same("another kind claims nothing", definitions.extra_word_span({"hiddenLetter": {"kind": "extra", "letter": "C"}}, CLUE), None)

# Genius 158: the switch is in the wordplay, so the wordplay builds the entered form.
G158 = {"preamble": "Definitions for all the solutions are normal, but some of them require a positive/negative "
                    "switch (or vice versa) before entry in the grid, as indicated in their clue’s wordplay."}
same("158 builds the entry", definitions.wordplay_builds_entry(G158), True)
same("a switch before entry with no wordplay clause stays strict",
     definitions.wordplay_builds_entry({"preamble": "Some answers require a switch before entry in the grid."}), False)

# Azed 2250: a letter added to each printed clue.
A2250 = ("Each clue requires the addition (at any point) of a single letter before it can be satisfactorily "
         "solved. The added letters, in clue order, form a phrase.")
same("2250 names an added-letter device", hidden_messages.device_kinds(A2250), ["added"])
same("194's added letter is no read-together device", hidden_messages.device_kinds(G194), [])
same("an added letter is one letter", hidden_messages.letter_problems(
    {"hiddenLetter": {"kind": "added", "letter": "W"}}, {"clue": {"text": "Arm voice"}}), [])
same("an added letter takes no offset", len(hidden_messages.letter_problems(
    {"hiddenLetter": {"kind": "added", "letter": "W", "at": 2}}, {"clue": {"text": "Arm voice"}})), 1)

for f in fails:
    print("  FAIL:", f)
if fails:
    sys.exit(1)
print("  ok: the preamble-licensed ops pass, and only under a preamble that says so")
