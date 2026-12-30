#!/usr/bin/env python3
"""A definition in the middle of its clue, where the clue puts the answer into a sentence about another light ("3 down this hurry
years": a DECADE HAS TEN years, telegraph-5729): apply_solution.said_in_place proves it, or it is refused as any other is."""
import copy
from unittest import mock

import _path  # puts tools/ on sys.path
import apply_solution
from _check import want_got_args as check, fails


def light(n, way, x, y, answer, clue="Any"):
    return {"number": n, "direction": way, "position": {"x": x, "y": y}, "length": len(answer), "clue": {"text": clue}, "solution": answer}


PAGE = {"id": "telegraph-9", "dimensions": {"cols": 6, "rows": 6}, "entries": [
    {**light(4, "across", 0, 0, "HASTEN", "3 down this hurry years"), "solution": None}, light(1, "down", 0, 0, "HOP"), light(2, "down", 1, 0, "APE"),
    light(5, "down", 4, 0, "END"), light(6, "down", 5, 0, "NIL"), light(3, "down", 2, 3, "ERA")]}
READ = {"HURRY": {"HASTEN": 19, "HAPTEN": 0, "RUSH": 100, "HUSTLE": 1}, "SPEED": {"HASTEN": 2}, "MOVE": {"HASTEN": 9, "HARKEN": 9}}


def proved(definition="hurry", answer="HASTEN", clue=None, **changes):
    p = copy.deepcopy(PAGE)
    if clue:
        p["entries"][0]["clue"]["text"] = clue
    for eid, now in changes.items():
        next(e for e in p["entries"] if f"{e['direction']}_{e['number']}" == eid)["solution"] = now
    with mock.patch.object(apply_solution, "_held_readings", lambda: {k: {w: n for w, n in v.items() if n} for k, v in READ.items()}):
        got = apply_solution.said_in_place(p, "4-across", definition, answer)
        refused = [why for why in apply_solution.check_definitions(p, {"4-across": definition}, answers={"4-across": answer}, asked={"4-across"})
                   if "sits in the middle" in why]
    assert got or refused or clue, "said_in_place and check_definitions disagree"
    return got


check("a sentence about 3 down", True, proved())
check("in the paper's other ways of naming a light", (True, True), (proved(clue="3 Dn. this hurry years"), proved(clue="3D this hurry years")))
check("another answer", False, proved(answer="HARDEN"))
check("a definition few clues have used so", False, proved("speed", clue="3 down this speed years"))
check("one that fits two answers", False, proved("move", clue="3 down this move years"))
check("words that are no definition of it", False, proved("years", clue="3 down this hurry years"))  # at the end: no mid-clue refusal
check("a light not solved", False, proved(down_3=None))
check("too few crossings", False, proved(down_1=None, down_2=None))
check("a crossing that disagrees", False, proved(down_1="TOP"))
check("no this", False, proved(clue="3 down hurry years"))
check("a light the puzzle has not", False, proved(clue="9 down this hurry years"))
check("a sentence that stops there", False, proved(clue="3 down this hurry"))
if fails:
    raise SystemExit(len(fails))
print("all checked")
