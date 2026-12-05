#!/usr/bin/env python3
# Fixture-only checks for the device-specific allowances the Genius specials needed:
# a linked answer counted light by light when one light is altered (80, 93), a whole-word
# replacement only where the preamble says so (105, 212), digits stated by a preamble (204),
# a definition anywhere in a clue where the preamble says (99), and preambleGrants quoting a themeClue (cyclops-216).
#
#     python3 tests/test_genius_format_fixes.py
import copy
import sys

import _path  # puts tools/ on sys.path
import definitions
import fetch_puzzle
import genius_puzzles
import preamble_grants
import puzzle_integrity as pi

fails = 0


def same(what, got, want):
    global fails
    if got == want:
        print(f"  ok: {what}")
    else:
        print(f"  FAIL: {what}\n    want {want}\n    got  {got}")
        fails += 1


linked = {"id": "x-1", "preamble": "Down solutions lose a letter.", "entries": [
    {"number": 24, "direction": "down", "length": 4, "solution": "RIAN", "group": ["24-down", "17-across"],
     "alteration": {"from": "BRIAN", "steps": [{"op": "deletion"}]},
     "clue": {"text": "Actor", "enumeration": "5,7"}},
    {"number": 17, "direction": "across", "length": 7, "solution": "BLESSED", "clue": {"text": "See 24"}}]}


def length_flags(p):
    out = []
    pi.check_length(p, p["entries"], out)
    return [f[0] for f in out]


same("a linked answer with an altered light counts it by its clue's word", length_flags(linked), [])
plain = copy.deepcopy(linked)
del plain["entries"][0]["alteration"]
same("the same count with no alteration is still refused", length_flags(plain), ["LENGTH"])
wrong = copy.deepcopy(linked)
wrong["entries"][0]["clue"]["enumeration"] = "6,7"
same("a count that is neither the grid's nor the clue's word's is refused", length_flags(wrong), ["LENGTH"])

OPS = set(pi.ALTERATION_OPS)
same("no replacement step unless the caller says the preamble allows it",
     genius_puzzles.steps_for("ELEPHANT", "NELLIE", OPS), None)
same("a whole-word replacement when it does",
     genius_puzzles.steps_for("ELEPHANT", "NELLIE", OPS, whole=True), [{"op": "replacement"}])
same("a letter-level alteration keeps its own op", genius_puzzles.steps_for("SALON", "TALON", OPS, whole=True),
     [{"op": "substitution"}])


def replaced(preamble):
    p = {"id": "x-2", "preamble": preamble, "entries": [
        {"number": 1, "direction": "across", "length": 6, "solution": "NELLIE",
         "alteration": {"from": "ELEPHANT", "steps": [{"op": "replacement"}]},
         "clue": {"text": "Big beast", "enumeration": "8"}}]}
    out = []
    pi.check_alterations(p, out)
    return [f[0] for f in out]


same("a replacement stands where the preamble says the other partner is entered",
     replaced("The required grid entry, however, is the other partner in the pairing."), [])
same("and where it says answers are switched to another word",
     replaced("Before entry the grid, these solutions must be switched to another word connected to them all."), [])
same("but not under a preamble that does not say so", replaced("Answers are entered reversed."), ["ALTERED"])

same("a preamble that says figures are in squares is read as stating digits",
     fetch_puzzle.digits_stated({"preamble": "the missing letters must be entered figuratively."}), True)
same("a puzzle with no such preamble is not", fetch_puzzle.digits_stated({"preamble": "Answers are reversed."}), False)
same("nor one with no preamble at all", fetch_puzzle.digits_stated({}), False)
same("digits already filed are not stated again",
     fetch_puzzle.digits_stated({"digits": True, "preamble": "entered figuratively"}), False)

same("a definition-anywhere preamble is read",
     definitions.definition_anywhere({"preamble": "Each clue, presented in the form of a 10, contains a definition "
                                      "and a jumble of the letters of the solution."}), True)
same("an ordinary preamble is not", definitions.definition_anywhere({"preamble": "Each clue contains a definition."}), False)

themed = {"id": "x-3", "themeClue": "2-across", "preambleGrants": [
    {"grants": ["noDefinition"], "clues": ["1-down"], "words": "habitual tendency to 24 25 etc."}],
    "entries": [{"number": 1, "direction": "down", "clue": {"text": "Jerk", "enumeration": "4"}},
                {"number": 2, "direction": "across", "clue": {"text": "Observer's warning about habitual tendency to 24 25 etc.?",
                                                              "enumeration": "7"}}]}
same("grants may quote the clue a themeClue names when no preamble is printed", preamble_grants.problems(themed), [])
themed["preambleGrants"][0]["words"] = "words that appear nowhere"
same("and must still quote it verbatim", len(preamble_grants.problems(themed)), 1)
del themed["themeClue"]
same("with neither preamble nor themeClue grants are refused", len(preamble_grants.problems(themed)), 1)

if fails:
    print(f"{fails} failed")
    sys.exit(1)
print("all passed")
