#!/usr/bin/env python3
"""A linked answer whose lights are each written backwards builds every light's source, joined in group order."""
import sys

import _path  # puts tools/ on sys.path
import annotation
import apply_annotations
from _check import quiet_args as check, fails


def light(number, solution, frm=None, op="reversal", **extra):
    e = {"number": number, "direction": "down", "solution": solution, "length": len(solution),
         "clue": {"text": "Retainer"}, **extra}
    if frm:
        e["alteration"] = {"from": frm, "steps": [{"op": op}]}
    return e


def puzzle_of(*entries):
    return {"entries": list(entries)}


def test_joined():
    lead = light(50, "KNA", "ANK", group=["50-down", "33-down"])
    p = puzzle_of(lead, light(33, "RE", "ER"))
    check("the join", annotation.alteration_from(lead, p) == "ANKER")
    check("apply's whole answer", apply_annotations.whole_answer(lead, p["entries"]) == "ANKER")
    plain = puzzle_of(lead, light(33, "ER"))
    check("a light unaltered gives its solution", annotation.alteration_from(lead, plain) == "ANKER")


def test_partial_join_refused():
    lead = light(50, "KNA", "ANK", group=["50-down", "33-down"])
    p = puzzle_of(lead, light(33, "RE", "ER"))

    def read(gives):
        part = {"words": "Retainer", "at": 0, "gives": "ANCHOR", "note": "an anchor holds a ship in place"}
        ann = {"definedByPreamble": True, "wordplay": {"op": "homophone", "spelt": gives, "parts": [part], "device": True}}
        try:
            annotation.view(ann, lead, p)
        except annotation.wordplay.WordplayError as e:
            return str(e)
        return None

    check("the lead light's source alone is refused", "ANKER" in (read("ANK") or ""))
    check("the whole join is not", "ANKER" not in (read("ANKER") or ""))


def test_ordinary_unaffected():
    lead = light(1, "HEADOF", group=["1-down", "2-down"])
    p = puzzle_of(lead, light(2, "STATE"))
    check("no alteration, no source", annotation.alteration_from(lead, p) is None)
    whole = light(1, "GRAYSON", "PENELOPEKEITH", op="substitution", group=["1-down", "2-down"])
    p = puzzle_of(whole, light(2, "PERRY"))
    check("another alteration keeps the lead's own", annotation.alteration_from(whole, p) == "PENELOPEKEITH")


for t in (test_joined, test_partial_join_refused, test_ordinary_unaffected):
    t()
sys.exit(1 if fails else 0)
