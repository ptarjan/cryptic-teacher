#!/usr/bin/env python3
# An answer altered and then entered backwards, whose clue builds the altered form (`alteration.builds: beforeReversal`).
#
#     python3 tests/test_built_before_reversal.py
import _path  # puts tools/ on sys.path
import sys
import annotation
import preamble_grants
import puzzle_integrity
from _check import indented as check, fails

WORDS = "answers to each set of clues have also been so doctored in keeping with their title"
LIGHT = {"number": 1, "direction": "down", "position": {"x": 0, "y": 0}, "length": 6, "solution": "ETTSER",
         "clue": {"text": "Affirm for a second time"},
         "alteration": {"from": "RESTATE", "steps": [{"op": "deletion", "gives": "RESTTE"}, {"op": "reversal"}], "builds": "beforeReversal"}}
PUZZLE = {"id": "listener-0", "dimensions": {"cols": 1, "rows": 6}, "entries": [LIGHT],
          "preamble": "The record has tracks running radially outwards or inwards, and " + WORDS + ".",
          "preambleGrants": [{"grants": ["buildsEntry"], "words": WORDS}]}


def said(puzzle=PUZZLE, **alteration):
    """What the alteration check says of `builds` with the light's alteration changed so."""
    light = {**LIGHT, "alteration": {**LIGHT["alteration"], **alteration}}
    flags = []
    puzzle_integrity.check_alterations({**puzzle, "entries": [light]}, flags)
    return [why for _, _, why in flags if "builds" in why]


def built(**alteration):
    return annotation.alteration_from({**LIGHT, "alteration": {**LIGHT["alteration"], **alteration}})


check("the wordplay builds the form before the turn", built() == "RESTTE", built())
check("or the whole answer, or the letters entered", (built(builds=None), built(builds="entered")) == ("RESTATE", None))
check("the grant is used", preamble_grants.BUILDS_ENTRY in preamble_grants.used(PUZZLE, LIGHT))
check("it stands where the preamble says so", said() == [], said())
check("not without the grant", len(said({**PUZZLE, "preambleGrants": []})) == 1)
check("not where no entry runs the other way", len(said({**PUZZLE, "preamble": WORDS + "."})) == 1)
check("not with one step", len(said(steps=[{"op": "reversal"}])) == 1)
check("not where the last step is no reversal", len(said(steps=[{"op": "reversal", "gives": "ETATSER"}, {"op": "deletion"}])) == 1)
sys.exit(1 if fails else 0)
