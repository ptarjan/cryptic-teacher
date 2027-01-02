#!/usr/bin/env python3
# Fixture-only checks for the device-specific allowances the Genius specials needed:
# a linked answer counted light by light when one light is altered (80, 93), a whole-word
# replacement only where the preamble says so (105, 212), digits stated by a preamble (204),
# a definition anywhere in a clue where the preamble says (99), and how narrowly preambleGrants may quote a
# themeClue (cyclops-216): its words, clues named by id, noDefinition alone.
#
#     python3 tests/test_genius_format_fixes.py
import copy
import sys

import _path  # puts tools/ on sys.path
import definitions
import source_rows
import genius_puzzles
import preamble_grants
import puzzle_integrity as pi
from _check import got_want_below as same, fails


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


def replaced(preamble, **held):
    p = {"id": "x-2", "preamble": preamble, **held, "entries": [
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


def reported(text):
    return replaced("", preambleReport={"from": "blog", "text": text})


same("a reported preamble says it too (Genius 121)",
     reported("Nineteen clues have no definition: the wordplay leads to one member of a well-known pairing, "
              "and the grid entry is the other member of that pairing."), [])
same("and one whose cities are entered by their English names (Canberra 891117)",
     reported("The wordplay of each builds the city's Italian name, and the city is entered by its English name."), [])
same("a reported preamble without the statement does not",
     reported("Nineteen clues have no definition: the wordplay leads to one member of a well-known pairing."),
     ["ALTERED"])

same("a preamble that says figures are in squares is read as stating digits",
     source_rows.digits_stated({"preamble": "the missing letters must be entered figuratively."}), True)
for text in ("The theme is historical figures.", "Figures of speech abound.", "Ten digits are missing from the clues."):
    same(f"{text!r} does not say squares hold figures", source_rows.digits_stated({"preamble": text}), False)
same("a puzzle with no such preamble is not", source_rows.digits_stated({"preamble": "Answers are reversed."}), False)
same("nor one with no preamble at all", source_rows.digits_stated({}), False)
same("digits already filed are not stated again",
     source_rows.digits_stated({"digits": True, "preamble": "entered figuratively"}), False)

same("a definition-anywhere preamble is read",
     definitions.definition_anywhere({"preamble": "Each clue, presented in the form of a 10, contains a definition "
                                      "and a jumble of the letters of the solution."}, "1-across"), True)
same("nor is one whose definition is glossed and whose answer is the required one (Canberra 900703)",
     definitions.definition_anywhere({"preamble": "Each clue contains a definition (one word or more) and a mixture of the letters of "
                                                  "the required answer, beginning with the beginning or ending with the end of a word."},
                                     "13-down"), True)
same("an ordinary preamble is not", definitions.definition_anywhere({"preamble": "Each clue contains a definition."}, "1-across"), False)
same("listener-2284's wording is read",
     definitions.definition_anywhere({"preamble": "This last clue is either a brief definition or an unmistakable confirmation or "
                                      "an anagram of the answer, and it may appear at any point in the clue-sentence, even in "
                                      "the middle of one of the other clues."}, "1-across"), True)
same("a position limit is not",
     definitions.definition_anywhere({"preamble": "The definition may appear at either end of the clue-sentence."}, "1-across"), False)
same("any point in a grid is not",
     definitions.definition_anywhere({"preamble": "A letter may appear at any point in the grid."}, "1-across"), False)
# listener-2629: a text that is two clues run together, its own definition ending where the partner's clue begins
two = {"preamble": "Pairs of clues are run together.", "entries": [{"number": n, "direction": "across"} for n in (1, 5)],
       "preambleGrants": [{"grants": ["partnerClue"], "clues": ["1-across"], "words": "Pairs of clues are run together"}]}
same("a clue run together with its partner's may hold its definition anywhere",
     definitions.definition_anywhere(two, "1-across"), True)
same("a clue the grant does not reach may not", definitions.definition_anywhere(two, "5-across"), False)
same("nor may any without the grant", definitions.definition_anywhere({**two, "preambleGrants": []}, "1-across"), False)

for text, want in [("In each clue, one word is an indication of the word to be entered. When this is deleted, there remains "
                    "a normal clue.", True),  # listener-3243
                   ("Each clue contains an extraneous word (of two or more syllables), the deletion of which leaves a normal clue "
                    "to the light.", True),  # listener-3432
                   ("Each clue has one word the deletion of which leaves a normal clue.", True),
                   ("Six down clues contain a word superfluous to the definition or wordplay involved.", True),  # genius-155
                   ("All clues must have a word removed before solving.", True),  # genius-271
                   ("Definitions have been removed and added, superfluously, to eight different clues.", True),  # genius-117
                   ("A one word definition of each has been added to the across clue which precedes it.", True),  # listener-2748
                   ("Definitions of the English meanings are to be found redundant in the other clues.", True),  # 2898
                   ("Each contains two adjacent words surplus to the clue.", True),  # 3352
                   ("Each clue contains an explanatory word that is otherwise irrelevant.", True),  # 3387
                   ("Each clue contains a redundant part (one or more words).", True),  # 3482
                   ("One word must be omitted from the other clues before solving.", True),  # 3732
                   ("Down clues contain a redundant one-word definition.", True),  # 3786
                   ("A word for a property must be removed from the answer before it is entered.", False),  # genius-57
                   ("One letter must be omitted from the other answers.", False),
                   ("The definition has been added to by the editor.", False),
                   ("Each answer loses a letter, the deletion of which leaves a word.", False),
                   ("One word in the grid is unclued. When this is solved, the theme will be clear.", False),
                   ("Each clue leads to one word. Solvers must enter it. When this is deleted, nothing remains.", False)]:
    same(f"a word to be removed: {text!r}", definitions.removed_word_device({"preamble": text}, "1-across"), want)
# listener-3432: the word may stand inside the definition, which is then quoted across it, but not at an end of it.
room = "With one drawing room undecorated at first"
for quote, want in [("With one drawing room", (9, "drawing")), ("With one drawing", None), ("With one", (9, "drawing"))]:
    same(f"the removed word, the definition being {quote!r}",
         definitions.removed_word_span({"removedWord": "drawing", "definitions": [{"text": quote, "at": 0}]}, room), want)
same("a report of a preamble we do not hold licenses it too",
     definitions.removed_word_device({"preambleReport": {"from": "blog", "text": "Each clue contains one extraneous word."}},
                                     "1-across"), True)
lost = {"preamble": "I did write a preamble but somehow it got misplaced.",   # listener-3366
        "preambleGrants": [{"grants": ["removedWord"], "clues": ["across"], "words": "somehow it got misplaced"}]}
same("a person's removedWord grant, for the clues it covers",
     [definitions.removed_word_device(lost, eid) for eid in ("1-across", "1-down")], [True, False])

themed = {"id": "x-3", "themeClue": "2-across", "preambleGrants": [
    {"grants": ["noDefinition"], "clues": ["1-down"], "words": "habitual tendency to 24 25 etc."}],
    "entries": [{"number": 1, "direction": "down", "clue": {"text": "Jerk", "enumeration": "4"}},
                {"number": 2, "direction": "across", "clue": {"text": "Observer's warning about habitual tendency to 24 25 etc.?",
                                                              "enumeration": "7"}}]}


def theme_grant(**change):
    grant = {k: v for k, v in {**themed["preambleGrants"][0], **change}.items() if v is not None}
    return len(preamble_grants.problems({**themed, "preambleGrants": [grant]}))


same("a grant may quote the theme clue for the clues it names", theme_grant(), 0)
same("but only its words", theme_grant(words="words that appear nowhere"), 1)
same("not another clue's", theme_grant(words="Jerk"), 1)
same("a grant naming no clue is refused", theme_grant(clues=None), 1)
same("so is a whole direction", theme_grant(clues=["down"]), 1)
same("and a clue the puzzle lacks", theme_grant(clues=["9-down"]), 1)
same("a theme clue grants nothing but noDefinition", theme_grant(grants=["noDefinition", "anagram"]), 1)
same("with neither preamble nor themeClue grants are refused",
     len(preamble_grants.problems({k: v for k, v in themed.items() if k != "themeClue"})), 1)
same("the words of a themeClue the puzzle lacks are no words",
     len(preamble_grants.problems({**themed, "themeClue": "7-across"})), 1)

if fails:
    print(f"{len(fails)} failed")
    sys.exit(1)
print("all passed")
