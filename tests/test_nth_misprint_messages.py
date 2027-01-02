#!/usr/bin/env python3
# Two misprints in every answer, the first ones spelling one phrase and the second ones another (Listener 3571).
import _path  # puts tools/ on sys.path
import sys

import hidden_messages as hm
from _check import fails, quiet as check


def altered(n, sol, frm, **clue):
    return {"number": n, "direction": "across", "clue": {"text": "x", **clue}, "solution": sol,
            "alteration": {"from": frm, "steps": [{"op": "misprint"}]}}


entries = [altered(1, "ASSSCT", "ASPECT"), altered(4, "FDEANIA", "OCEANIA", missing=True)]
first = {"text": "SF", "kind": "alteration", "order": "clues", "nth": 1}
second = {"text": "SD", "kind": "alteration", "order": "clues", "nth": 2}


def page(msg, preamble="Each answer appears in the finished diagram with two misprints."):
    return {"id": "t-1", "preamble": preamble, "entries": entries, "messages": [msg]}


check("first of two misprints", hm.alteration_letter(entries[0], nth=1) == "S")
check("second of two misprints", hm.alteration_letter(entries[1], nth=2) == "D")
check("one misprint has no second", hm.alteration_letter(altered(1, "HOT", "HAT"), nth=2) is None)
check("two differences name no letter without nth", hm.alteration_letter(entries[0]) is None)
def squeezed(frm, op, gives, sol):
    """An answer changed once and then given a letter more (Listener 3848)."""
    return {**altered(1, sol, frm), "alteration": {"from": frm, "steps": [{"op": op, "gives": gives}, {"op": "insertion"}]}}


check("the right letter of a misprint then lengthened", hm.alteration_letter(squeezed("HARES", "substitution", "CARES", "CHARES"), True) == "H")
check("a jumble then lengthened has no misprint", hm.alteration_letter(squeezed("RIMU", "anagram", "MUIR", "MUDIR"), True) is None)
check("the letter gained is read where not `correct`", hm.alteration_letter(squeezed("RIMU", "anagram", "MUIR", "MUDIR")) == "D")
for msg in (first, second):
    check(f"nth {msg['nth']} read, a lost clue's light too", not hm.message_problems(page(msg)))
check("wrong letters refused", hm.message_problems(page({**first, "text": "SD"})))
check("nth needs the preamble to say two", hm.message_problems(page(first, "Each answer has a misprint.")))
check("nth is 1 or 2", hm.message_problems(page({**first, "nth": 3})))

sys.exit(1 if fails else 0)
