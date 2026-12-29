#!/usr/bin/env python3
# A clue with two answers of its own ("4 and 3") fills two lights, and its hint is read against both together.
#
#     python3 tests/test_two_answer_clue.py
#
# Its definition can sit mid-clue, so the solve leaves the first light blank: the validator then compared the
# hint with the second light alone, and file_proven could prove neither.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy

import apply_solution as S
import validate_annotations as V
from _check import indented as check, fails


CLUE = "Cold anger makes him turn tail, bird!"
HINT = {
    "definitions": [{"text": "him", "at": 17, "note": "the clue says only that a male is wanted"}],
    "wordplay": {"op": "charade", "parts": [
        {"op": "reversal", "indicators": [{"text": "turn tail", "at": 21, "note": "to turn tail is to face back"}],
         "parts": [{"op": "charade", "parts": [
             {"words": "Cold", "at": 0, "gives": "C", "note": "C is the abbreviation for cold"},
             {"words": "anger", "at": 5, "gives": "IRE", "note": "ire is anger"}]}]},
        {"words": "bird", "at": 32, "gives": "EMU", "note": "an emu is a bird"}]},
    "spelling": "ERIC EMU",
    "explanation": {"surface": "A man runs away from someone's icy fury, and there is a bird.",
                    "walkthrough": "'him' is the definition of the first answer. 'turn tail' reverses the two pieces.",
                    "definitionFit": "The pronoun stands for a man, and this is a man's name."},
    "features": {"aptDefinition": False, "misdirectedWord": "tail"},
}
PUZZLE = {
    "id": "cryptic-20506", "number": 20506, "date": "1995-06-01",
    "dimensions": {"cols": 15, "rows": 15},
    "source": {"publisher": "The Guardian", "retrievedFrom": "archive.org",
               "acquiredBy": "tools/file_archive_org_puzzles.py", "acquiredOn": "2026-12-04",
               "gridOrigin": "published"},
    "solutions": {"origin": "model", "model": "m", "date": "2026-12-04",
                  "check": "2 entries, 0 conflicts, 1-across left blank (its definition is mid-clue)",
                  "partial": ["1-across"]},
    "annotatedBy": ["claude-opus-5-5"],
    "entries": [
        {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4,
         "clue": {"text": CLUE, "enumeration": "4 and 3"}, "group": ["1-across", "1-down"], "annotation": HINT},
        {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 3, "solution": "EMU",
         "clue": {"text": "See 1"}},
    ],
}


def refusals(puzzle):
    return [e for e in V.validate_puzzle(puzzle)[1] if e.startswith("1A:")]


def variant(spelling="ERIC EMU", down="EMU"):
    p = copy.deepcopy(PUZZLE)
    p["entries"][0]["annotation"]["spelling"] = spelling
    p["entries"][1]["solution"] = down
    return p


check("the hint is compared with both lights, one still blank", not refusals(variant()))
check("a filled light the answer disagrees with is refused", refusals(variant(down="OWL")))
check("an answer too short for the lights is refused", refusals(variant(spelling="EMU")))
check("an answer too long for them is refused", refusals(variant(spelling="ERIC EMUS")))
check("the hint proves the two answers together", S.hint_proves(PUZZLE, "1-across", "ERICEMU", "him"))
check("but not the first alone", not S.hint_proves(PUZZLE, "1-across", "ERIC"))
check("nor against another second answer", not S.hint_proves(variant(down="OWL"), "1-across", "ERICEMU"))
check("the mid-clue definition stands",
      not any("middle" in p for p in S.check_definitions(
          PUZZLE, {"1-across": "him"}, answers={"1-across": "ERIC", "1-down": "EMU"}, asked=["1-across"])))

p = variant()
check("the blank light is filed", S.file_proven(p) == {"1-across": "ERIC"}
      and p["entries"][0]["solution"] == "ERIC" and "partial" not in p["solutions"])

p = variant()
del p["entries"][1]["solution"]
p["solutions"]["partial"] = ["1-across", "1-down"]
p["solutions"]["check"] = "c, 1-across, 1-down left blank (its definition is mid-clue)"
check("both blank lights are filed", S.file_proven(p) == {"1-across": "ERIC", "1-down": "EMU"}
      and "partial" not in p["solutions"] and p["solutions"]["check"] == "c")

sys.exit(1 if fails else 0)
