#!/usr/bin/env python3
"""Clues printed "at the wrong number, and with the wrong entry length" (Listener 4078): a `clueElsewhere` clue's count is then not
its answer's. A preamble that says the first and not the second holds the count as ever. The clues are made up."""
import copy

import _path  # puts tools/ on sys.path
import apply_solution
import preamble_grants
from groups import entry_id
from _check import want_got_args as check, fails

BOTH = "In group B, clues appear at the wrong number, and with the wrong entry length; the rest are normal."
NUMBER = "In group B, clues appear at the wrong number; the rest are normal."


def entry(n, text, solution):
    return {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": len(solution),
            "clue": {"text": text, "enumeration": str(len(solution))}, "solution": solution}


# Printed at 1 is HERON's clue, at 2 CAT's, at 3 MULE's, each with the count of the light it stands at; 4 is at home.
ENTRIES = [entry(1, "Bird: HER with ON", "CAT"), entry(2, "Pet found by the fire; C and AT, one after the other", "MULE"), entry(3, "Beast; MU plus LE", "HERON"),
           entry(4, "Hound; D plus OG", "DOG")]
SOURCES = {"1-across": "2-across", "2-across": "3-across", "3-across": "1-across"}
DEFS = {"1-across": "Pet", "2-across": "Beast", "3-across": "Bird", "4-across": "Hound"}


def page(preamble, sources=None):
    p = {"id": "t-1", "preamble": preamble, "entries": copy.deepcopy(ENTRIES), "preambleGrants": [
        {"grants": ["clueElsewhere"], "clues": ["1-across", "2-across", "3-across"], "words": "In group B, clues appear at the wrong number"}]}
    for e in p["entries"]:
        if src := (sources or {}).get(entry_id(e)):
            e.update(wordplaySource=src, definitionSource=src)
    return p


def fill(preamble, **changed):
    return apply_solution.check_definitions(page(preamble), {**DEFS, **{f"{k[1:]}-across": v for k, v in changed.items()}})


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in str(why) for why in got) or got)


check("a fill's definitions stand in clues of another count", [], fill(BOTH))
got = fill(NUMBER)
check("refused: the same where the preamble does not say the lengths are wrong", 3, len(got))
refused("and why", got, "is not words of any clue of its letter count")
refused("a definition no covered clue prints", fill(BOTH, _1="Hound"), "is not words of any clue of another letter count")
refused("a definition in the middle of the clue it is in", fill(BOTH, _2="MU"), "2-across: the definition 'MU' is not at an end")

check("the file's sources likewise", [], preamble_grants.clue_source_problems(page(BOTH, SOURCES)))
refused("those sources with no word of the lengths", [why for _, why in preamble_grants.clue_source_problems(page(NUMBER, SOURCES))], "whose clue is for (4), not 3 letters")
same = page(BOTH, SOURCES)
same["entries"][1]["clue"]["enumeration"] = "3"
refused("a clue with the right length where the preamble says it is wrong", [why for _, why in preamble_grants.clue_source_problems(same)], "prints the wrong one")
altered = {**ENTRIES[0], "alteration": {"from": "CHAT"}}
check("an altered entry's length is its answer's", (True, False), tuple(
    preamble_grants.clue_fits(altered, {"clue": {"enumeration": n}}, wrong=True) for n in ("3", "4")))

for said, wrong in ((BOTH, True), (NUMBER, False), ("Some clues are printed with the wrong enumeration.", True), ("Entries of the wrong length are struck out.", False)):
    check(f"wrong lengths in {said[:44]!r}", wrong, preamble_grants.lengths_wrong({"preamble": said}))

if fails:
    raise SystemExit(len(fails))
print("all wrong-length checks passed")
