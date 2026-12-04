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
                                letter_step_allowed, stamp_device_ops)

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
same("211 reads as a letter step", preamble_letter_step(
    "In six clues their wordplay element contains surplus letters, to be ignored. In a further six clues more "
    "recent versions of each of these six letters are lacking from their wordplay."), True)
same("161 reads as a letter step", preamble_letter_step(
    "The solution indicated by the wordplay in each of the 26 clues is lacking a required letter."), True)
same("232 reads as a letter step", preamble_letter_step(
    "Wordplay in the other eight across clues contains a superfluous letter that should be ignored."), True)
same("wordplay of each clue with an extra letter is a step", preamble_letter_step(
    "The wordplay of each clue contains an extra letter, not required for its solution."), True)
same("an extra letter in the clue, not its wordplay, is none", preamble_letter_step(
    "Every clue contains an extra letter at some point, which must be removed for the clue to work."), False)
same("a jumble with a superfluous letter is none", preamble_letter_step(
    "Each clue contains a definition and a jumble of the letters. Seven of these jumbles contain one superfluous letter."), False)
same("wordplay that leads to a letter is none", preamble_letter_step(
    "Wordplay in each clue leads to a letter, and the letters spell a word."), False)
same("a clue lacking a definition is none", preamble_letter_step("One clue, lacking a definition, leads to the name."), False)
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

# Genius 168: letters "either missing from or wrongly include[d] in their wordplay", the letters of one of the
# original nine entries, or the difference between the groups of four and five (T: CARE, CARET).
G168 = ("Nine solutions (one group of four and another of five) are directly related, except in respect of time. "
        "In a further nine solutions the letters of one of the original nine are either missing from or wrongly "
        "included in their wordplay. With the remaining seven solutions, at nine points the difference between "
        "the original groups of four and five, respectively, is also either missing from or wrongly include in "
        "their wordplay.")
SOL168 = ["ACER", "ACRE", "CARE", "RACE", "CARET", "CRATE", "TRACE", "REACT", "CATER", "ROTS", "INRI"]
same("168 reads as a letter step", preamble_letter_step(G168), True)
same("a plain preamble names no source for the letters", letter_step_allowed(PLAIN, SOL168), None)
same("194 names no source for its one letter", letter_step_allowed(G194, SOL168), None)
ok168 = letter_step_allowed(G168, SOL168)
same("168: the letters of one entry, in any order", ok168("CRAE"), True)
same("168: the difference letter, once or twice", (ok168("T"), ok168("TT")), (True, True))
same("168: part of an entry's letters is not the entry's letters", ok168("CRA"), False)
same("168: a letter that is no difference", (ok168("X"), ok168("XX"), ok168("TX")), (False, False, False))
same("168: nothing without the puzzle's solutions", letter_step_allowed(G168, [])("T"), False)


def step168(letters, name="deletion"):
    leaf = {"words": "w", "at": 0, "gives": "ACRESTTT"}
    tree = {"op": "deletion", "parts": [leaf, {"gives": letters}]}
    return stamp_device_ops({"wordplay": tree}, G168, SOL168)["wordplay"], tree


for letters in ("T", "TT", "CRAE"):
    got, _ = step168(letters)
    same(f"168: removing {letters} is signed", got.get("device"), True)
    same(f"168: removing {letters} passes check_device_ops", check_device_ops({"wordplay": got}, G168, SOL168), [])
for letters in ("X", "CRA", "TX"):
    got, tree = step168(letters)
    same(f"168: removing {letters} is not licensed", got.get("device"), None)
    same(f"168: a device on removing {letters} is refused", check_device_ops({"wordplay": {**tree, "device": True}}, G168, SOL168),
         ["deletion"])
got, tree = step168("TT")
same("a plain preamble signs no multi-letter removal", stamp_device_ops({"wordplay": tree}, PLAIN, SOL168)["wordplay"].get("device"), None)
same("194's one-letter step does not stretch to two", stamp_device_ops({"wordplay": tree}, G194, SOL168)["wordplay"].get("device"), None)

# Genius 156: eleven clues are "identically deficient": the letters missing (MM) are the run eleven solutions hold.
G156 = ("Eleven clues are identically deficient in their cryptic component, reflecting the passing of the "
        "solution to one of them. Obstruction has been removed for walking encyclopaedia (4-3)")
SOL156 = ["SLAMMAKIN", "SUMMON", "MIDSUMMER", "INCOMMODE", "RAMMER", "MAMMARIES", "COMMUNION", "EMMER",
          "PERSIMMON", "STEMMER", "RECOMMEND", "MISERY", "DANISH", "NURMI", "CORFU"]
same("156 reads as a letter step", preamble_letter_step(G156), True)
ok156 = letter_step_allowed(G156, SOL156)
same("156: MM is the run eleven solutions hold", ok156("MM"), True)
same("156: M is in more solutions than eleven", ok156("M"), False)
same("156: a run no solution holds", (ok156("XY"), ok156("")), (False, False))
same("156: a run too rare to be the eleven", ok156("SLAM"), False)
same("156: nothing without the puzzle's solutions", letter_step_allowed(G156, [])("MM"), False)
same("156: eleven that is not the stated count", letter_step_allowed(G156.replace("Eleven", "Twelve"), SOL156)("MM"), False)
tree156 = {"op": "container", "parts": [
    {"op": "reversal", "indicators": [{"text": "elevated", "at": 9}], "parts": [{"words": "intelligence", "at": 18, "gives": "NOUS"}]},
    {"gives": "MM"}]}
same("156: the container of bare MM is signed", stamp_device_ops({"wordplay": tree156}, G156, SOL156)["wordplay"].get("device"), True)
bad156 = {**tree156, "parts": [tree156["parts"][0], {"gives": "M"}]}
same("156: a bare M is not licensed", stamp_device_ops({"wordplay": bad156}, G156, SOL156)["wordplay"].get("device"), None)
same("156: a plain preamble signs no bare MM", stamp_device_ops({"wordplay": tree156}, PLAIN, SOL156)["wordplay"].get("device"), None)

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

# Azed 2397: "cryptic indications in both refer to the answers as they appear in the diagram".
A2397 = ("Definitions in both across and down clues refer to untreated answers; cryptic indications in both "
         "refer to the answers as they appear in the diagram. Numbers in brackets show the length of untreated "
         "answers, both across and down.")
same("2397 builds the entry", definitions.wordplay_builds_entry({"preamble": A2397}), True)
same("definitions alone referring to the diagram's answers stay strict", definitions.wordplay_builds_entry(
    {"preamble": "Definitions refer to the answers as they appear in the diagram."}), False)
same("cryptic indications referring to the untreated answers stay strict", definitions.wordplay_builds_entry(
    {"preamble": "Definitions refer to the answers as they appear in the diagram; cryptic indications "
                 "refer to the untreated answers."}), False)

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
