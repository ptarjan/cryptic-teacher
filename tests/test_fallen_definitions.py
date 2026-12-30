#!/usr/bin/env python3
# "The definition in 3 of the clues has fallen down to the next clue in that set" (Listener 3816): the set is the clues whose answers go in
# misprinted, so a definition passes over the others, and the last goes round to the first (tools/definitions.py, FALLEN). Clues and
# answers are made up; no two lights cross.
#
#     python3 tests/test_fallen_definitions.py
import _path  # puts tools/ on sys.path
import copy
import sys

import apply_solution
import definitions
import groups
import puzzle_integrity
from _check import detailed_got as check, fails

SAYS = ("The definition in 3 of the clues has fallen down to the next clue in that set (with 1 following 4). The answer for each of these must be "
        "entered with one letter misprinted. The other clue lacks a definition.")
#: id: (the clue, its answer, what is entered, the clue its definition has fallen to)
LIGHTS = {"1-across": ("Strong drink? Vehicle's empty inside", "CART", "CARD", "2-down"), "2-down": ("Fruit scattered about vehicle", "PEAR", "PEAS", "4-across"),
          "3-across": ("Endless noise", "SATAN", "SATAN", None), "4-across": ("Pale, eaten by an orchard fruit", "RUM", "RUB", "1-across")}


def puzzle(preamble=SAYS, sources=None, **entered):
    out = {"id": "t-1", "preamble": preamble, "preambleGrants": [], "clueGroups": [{"lights": ["1-across", "2-down", "3-across", "4-across"]}], "entries": []}
    for k, (eid, (text, answer, goes, source)) in enumerate(LIGHTS.items()):
        number, way = eid.split("-")
        goes = entered.get(eid.replace("-", "_"), goes)
        source = (sources or {}).get(eid, source)
        out["entries"].append({"number": int(number), "direction": way, "position": {"x": 0, "y": k}, "length": len(goes), "clue": {"text": text}, "solution": goes,
                               **({"alteration": {"from": answer, "steps": [{"op": "substitution"}]}} if goes != answer else {}),
                               **({"definitionSource": source} if source else {}), "annotation": {"definitions": []}})
    return out


def said(p):
    flags = []
    puzzle_integrity.check_definition_sources(p, flags)
    return "; ".join(why for _, _, why in flags)


check("the preamble's count is read", definitions.fallen(puzzle()) == 3, definitions.fallen(puzzle()))
check("the page's list is the order of its clues", [groups.entry_id(e) for e in groups.page_order(puzzle())] == list(LIGHTS), "")
check("each definition in the next clue of the set, past the one that is not of it, and round to the first", not said(puzzle()), said(puzzle()))
for what, change, why in (
        ("a definition in the clue after, which is not of the set", {"sources": {"2-down": "3-across"}}, "2-down: definitionSource 3-across, but by the preamble its definition has fallen"),
        ("two that change places", {"sources": {"1-across": "4-across", "2-down": "1-across"}}, "1-across: definitionSource 4-across, but"),
        ("a source for the clue that has no definition", {"sources": {"3-across": "4-across"}}, "3-across: definitionSource 4-across, but by the preamble a clue"),
        ("a hint that names no source", {"sources": {"2-down": ""}}, "2-down: no definitionSource, but by the preamble"),
        ("an answer of the set entered as it is", {"2_down": "PEAR"}, "2 answers are entered with one letter misprinted, and the preamble says 3")):
    got = said(puzzle(**change))
    check(f"{what} is refused", why in got, got)
for what, preamble in (("no word of the definitions", "Three answers are misprinted."), ("a definition that is only moved on", "The definition in 3 of the clues has fallen down."),
                       ("clues that have fallen", "3 of the clues have fallen to the next clue in that set.")):
    got = said(puzzle(preamble))
    check(f"{what} puts none in another clue", "does not say a definition belongs to another word" in got, got)

# A fill need not say where: it quotes the words from one of the clues they may have fallen to, never from the clue's own.
bare = copy.deepcopy(puzzle())
bare["preambleGrants"] = [{"grants": ["noDefinition"], "words": "The other clue lacks a definition"}]
for given, why in (({"1-across": "Fruit"}, ""), ({"1-across": "vehicle"}, ""), ({"4-across": "Strong drink?"}, ""), ({}, ""),
                   ({"1-across": "Strong drink?"}, "not at an end of a clue it may have fallen to"), ({"2-down": "vehicle"}, "not at an end of a clue it may have fallen to"),
                   ({"2-down": "eaten"}, "not at an end of a clue it may have fallen to")):
    got = "; ".join(apply_solution.check_definitions(bare, given))
    check(f"a fill's definition {given}: {why or 'stands'}", why in got if why else not got, got)

sys.exit(1 if fails else 0)
