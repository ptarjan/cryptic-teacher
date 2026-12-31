#!/usr/bin/env python3
"""Clues that each lead to two answers, one with a P or Q that the one entered lacks (canberra-840213): the `otherAnswer` key of a
`deletion` and `substitution` grant, and what it asks of the clues and hints it covers."""
import _path  # puts tools/ on sys.path
import sys

import preamble_grants
import validate_shape_ops
from _check import want_got_args as check, fails

SAYS = "One of the two answers has a P or a Q where the other has a different letter or none."
GRANT = {"grants": ["deletion", "substitution"], "clues": ["2-down"], "otherAnswer": "PQ", "words": SAYS[:-1]}


def way(op, word, *letters, **more):
    return {"op": op, "parts": [{"words": "adherent", "at": 33, "gives": word}, *({"gives": x} for x in letters)], **more}


def faults(answer, *ways, paired=True, **grant):
    clue = {"text": "Battlement - a titled man is an adherent (8; 8)", **({"pairedCount": True} if paired else {})}
    ann = {"annotation": {"wordplay": ways[0], **({"alsoWordplay": list(ways[1:])} if ways[1:] else {})}} if ways else {}
    return len(preamble_grants.problems({
        "id": "x-1", "preambleReport": {"from": "answers", "text": SAYS}, "preambleGrants": [{**GRANT, **grant}],
        "entries": [{"number": 2, "direction": "down", "length": len(answer), "clue": clue, "solution": answer, **ann}]}))


check("a P changed", 0, faults("BARTISAN", way("substitution", "PARTISAN", "P", "B")))
check("a P dropped", 0, faults("RELIES", way("deletion", "REPLIES", "P")))
check("one P of two dropped", 0, faults("KIPS", way("deletion", "KIPPS", "P")))
check("the last letter dropped", 0, faults("MANTRA", way("deletion", "MANTRAP", "P")))
check("a Q changed", 0, faults("IRAN", way("substitution", "IRAQ", "Q", "N")))
check("no hint yet", 0, faults("BARTISAN"))
CHARADE = {"op": "charade", "parts": [{"words": "a titled man", "at": 13, "gives": "BART"}, {"words": "is", "at": 26, "gives": "IS"},
                                      {"words": "an", "at": 29, "gives": "AN"}]}
check("the change is the second route", 0, faults("BARTISAN", CHARADE, way("substitution", "PARTISAN", "P", "B")))
check("no route by the letter", 1, faults("BARTISAN", CHARADE))
check("another letter changed", 1, faults("SCRAWL", way("substitution", "SHRAWL", "H", "C")))
check("two letters apart", 1, faults("BARTISAN", way("substitution", "PARTIZAN", "P", "B")))
check("a change the clue signals is no such device", 1, faults(
    "RELIES", way("deletion", "REPLIES", "P", indicators=[{"words": "with", "at": 0}])))
check("one count printed", 1, faults("BARTISAN", way("substitution", "PARTISAN", "P", "B"), paired=False))
check("a whole direction", 1, faults("BARTISAN", way("substitution", "PARTISAN", "P", "B"), clues=["down"]))
check("another op", 1, faults("BARTISAN", way("substitution", "PARTISAN", "P", "B"), grants=["anagram"]))

IRAQ = {"op": "substitution", "parts": [{"words": "neighbour", "at": 31, "gives": "IRAQ"}, {"gives": "Q"}, {"gives": "N"}]}
ANN = {"definitions": [{"text": "Country", "at": 0}], "alsoWordplay": [IRAQ],
       "wordplay": {"op": "charade", "parts": [{"words": "one", "at": 14, "gives": "I"}, {"words": "escaped", "at": 18, "gives": "RAN"}]}}
CLUE = "Country where one escaped from neighbour"
check("a second route by the letter", [], validate_shape_ops.also_route_errors(ANN, CLUE, "IRAN", [GRANT]))
check("and not without the grant", True, bool(validate_shape_ops.also_route_errors(ANN, CLUE, "IRAN", [
    {k: v for k, v in GRANT.items() if k != "otherAnswer"}])))

sys.exit(1 if fails else 0)
