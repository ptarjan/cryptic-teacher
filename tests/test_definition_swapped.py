#!/usr/bin/env python3
"""Clues whose definitions are swapped in pairs of one length, where the preamble only hints at it and a person files the
`definitionSwapped` grant (Listener 3886). The clues are made up."""
import copy

import _path  # puts tools/ on sys.path
import apply_solution
import definitions
import preamble_grants
import puzzle_integrity
import solve_packet
from _check import want_got_args as check, fails

HINT = "The clue number, its associated length, wordplay, and grid entry relate to each other throughout."
SAID = HINT + " Definitions for one of the entries without clues stand in the clues as extra words."


def entry(n, text, solution):
    clue = {"text": text, "enumeration": str(len(solution))} if text else {"missing": True}
    return {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": len(solution), "clue": clue, "solution": solution}


# 1 and 2 hold each other's definition, and so do 3 and 4; "river" in 3 defines 6, which has no clue; 5 only points at the preamble
P = {"id": "t-1", "preamble": SAID, "preambleGrants": [{"grants": ["definitionSwapped"], "words": HINT}], "entries": [
    entry(1, "Hound; C and AT", "CAT"), entry(2, "Pet; D plus OG", "DOG"), entry(3, "Tree river found in the shed", "HES"),
    entry(4, "Males may be reshaped as he", "ASH"), entry(5, "See preamble", "SWAP"), entry(6, None, "DEE"), entry(7, "Insect; O and WLS", "OWLS"),
    entry(8, "Night birds; G plus NAT", "GNAT")]}
DEFS = {"1-across": "Pet", "2-across": "Hound", "3-across": "Males", "4-across": "Tree", "7-across": "Night birds", "8-across": "Insect"}


def fill(**changed):
    return apply_solution.check_definitions(P, {**DEFS, **{f"{k[1:]}-across": v for k, v in changed.items()}})


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in str(why) for why in got) or got)


check("each definition stands in its pair's clue", [], fill())
refused("a definition of the light's own clue", fill(_1="Hound"), "1-across: the definition 'Hound' is not at an end of another clue of 3 letters")
refused("one in a clue of another length", fill(_1="Insect"), "is not at an end of another clue of 3 letters")
refused("words from the middle of the other clue", fill(_4="river"), "is not at an end of another clue")
refused("a ring of clues, not pairs", fill(_1="Tree", _4="Hound", _2="Males", _3="Pet"), "the definitions are swapped in pairs")
refused("no definition", fill(_1=None), "1-across: no definition given")
bare = apply_solution.check_definitions({**P, "preambleGrants": []}, DEFS)
refused("the same with no grant", bare, "is not words of the clue")

check("the light with no clue and the one that points at the preamble are not in it",
      ["1-across", "2-across", "3-across", "4-across", "7-across", "8-across"], list(preamble_grants.swapped(P)))
check("each in one pair where a definition fits two", {"a": "b", "b": "a", "c": "d", "d": "c"},
      definitions.swap_pairs({"a": {"b", "c"}, "b": {"a"}, "c": {"a", "d"}, "d": {"c"}}))
check("no pairing", None, definitions.swap_pairs({"a": {"b"}, "b": {"a", "c"}, "c": {"b"}}))


def filed(**sources):
    p, flags = copy.deepcopy(P), []
    for e in p["entries"]:
        if src := sources.get(f"_{e['number']}"):
            e["definitionSource"] = f"{src}-across"
    puzzle_integrity.check_definition_sources(p, flags)
    return [why for _, _, why in flags]


check("sources in pairs of one length are filed", [], filed(_1=2, _2=1, _7=8, _8=7))
check("one hint of a pair before the other", [], filed(_1=2))
refused("a filed source of another length", filed(_1=7), "is not a clue of as many letters")
refused("sources that go round three clues", filed(_1=2, _2=3, _3=1), "swapped in pairs")
refused("a source with no words of its own", filed(_1=5), "is not a clue of as many letters")
check("the extra word may be taken out of its clue", True, definitions.removed_word_device(P, "3-across"))
check("an extra definition may be several words", (0, "Wise old men"), definitions.removed_word_span(
    {"removedWord": "Wise old men", "definitions": [{"text": "minds", "at": 23}]}, "Wise old men are upset, minds"))
check("the solver is told where the definitions are", True, "swapped in pairs: each of the 6 clues" in " ".join(solve_packet.preamble_lines(P)))

# Listener 2109: "which can for the moment be ignored"
check("a word each clue holds that can be ignored is a superfluous word", True, definitions.removed_word_device(
    {"preamble": "Each across clue contains one word ('the interloper') which can for the moment be ignored."}, "1-across"))
check("a letter that can be ignored is none", False, definitions.removed_word_device(
    {"preamble": "Accents can be ignored."}, "1-across"))

if fails:
    raise SystemExit(len(fails))
print("all swapped-definition checks passed")
