#!/usr/bin/env python3
# A round grid whose preamble prints unmarked radials from the centre out lays them so (`cells`):
# validate_annotations refuses a plain run, and tools/hand_answers.py --turn lays it without moving a letter.
#
#     python3 tests/test_round_radials.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import _path  # puts tools/ on sys.path
import hand_answers as H
import puzzle_integrity as I
import validate_annotations as V
from _check import indented as check, fails

RULE = ("These letters are to be entered along a radius from centre to circumference; except when R follows "
        "the number of the clue, then the direction is reversed.")


def entry(number, x, solution, **more):
    return {"number": number, "direction": "down", "position": {"x": x, "y": 0}, "length": 4,
            "clue": {"text": f"clue {number}", "enumeration": "5"}, "solution": solution, **more}


def puzzle():
    return {"id": "listener-1", "board": {"shape": "round"}, "preamble": RULE,
            "preambleGrants": [{"grants": ["reversal"], "clues": ["1-down"], "words": "from centre to circumference"}],
            "entries": [entry(1, 0, "DOOH", alteration={"from": "HOODS", "builds": "entered",
                                                        "steps": [{"op": "deletion", "gives": "HOOD"},
                                                                  {"op": "reversal"}]},
                              annotation={"wordplay": {"op": "reversal", "device": True,
                                                       "parts": [{"op": "deletion", "parts": []}]}}),
                        entry(2, 1, "ABCD", label="2R")]}


refused = [eid for eid, _ in V.unturned_radials(puzzle())]
check("an unmarked radial filed as a plain run is refused, an R one is not", refused == ["1-down"])
check("nor is a grid whose preamble states no such rule", not V.unturned_radials({**puzzle(), "preamble": "Solve."}))
check("nor a square grid", not V.unturned_radials({**puzzle(), "board": None}))

turned, why = H.turn(puzzle(), [("listener-1", 1, "down", "HOOD")])
light = turned["entries"][0]
check("--turn lays it from the centre out", why is None and light["solution"] == "HOOD" and light["label"] == "1"
      and [c["y"] for c in light["cells"]] == [3, 2, 1, 0] and light["position"] == {"x": 0, "y": 3})
check("every square keeps its letter",
      {c["y"]: ch for c, ch in zip(light["cells"], light["solution"])} == dict(enumerate("DOOH")))
check("the reversal leaves the alteration, hint and grant",
      [s["op"] for s in light["alteration"]["steps"]] == ["deletion"]
      and light["annotation"]["wordplay"]["op"] == "deletion" and turned["preambleGrants"] == [])
check("and the validator takes it", not V.unturned_radials(turned))
check("a word that is not the held one reversed is refused",
      "turned is not" in H.turn(copy.deepcopy(puzzle()), [("listener-1", 1, "down", "HOOP")])[1])
check("as is an R light", "not an unmarked radial" in H.turn(puzzle(), [("listener-1", 2, "down", "DCBA")])[1])

# The odd radials from the rim, the even ones from the centre (Listener 1734): an unanswered page is laid so before the print is read in.
ALTERNATE = ("They read alternately from the outer ring to the centre (odd-numbered clues) and from centre to outer ring "
             "(even-numbered clues).")
turns = {**puzzle(), "preamble": ALTERNATE, "entries": [entry(1, 0, None), entry(2, 1, None), entry(3, 2, None)]}
check("an even radial laid from the rim is refused", [eid for eid, _ in V.unturned_radials(turns)] == ["2-down"])
check("with the ways the other way about, the odd ones are", V.backward_radials({**turns, "preamble": ALTERNATE.replace(
    "odd", "x").replace("even", "odd").replace("x", "even")}) == ["1-down", "3-down"])
check("no such rule, none", V.backward_radials({**turns, "preamble": "Solve."}) == [])
held = copy.deepcopy(turns)
held["entries"][1]["solution"] = "ABCD"
H.lay_radials(held)
check("an answered one is not laid again, as its answer would run backwards", V.backward_radials(held) == ["2-down"])
H.lay_radials(turns)
check("an unanswered one is laid from the centre", V.unturned_radials(turns) == [] and "cells" not in turns["entries"][0]
      and [c["y"] for c in turns["entries"][1]["cells"]] == [3, 2, 1, 0] and turns["entries"][1]["position"] == {"x": 1, "y": 3})

ROUND = {"shape": "round", "rings": [8, 4, 2]}
radius = [(7, 0), (6, 1), (4, 2)]
check("a whole radius over rings of fewer squares is a straight run, either way",
      I.ringed_radial(ROUND, 8, radius) and I.ringed_radial(ROUND, 8, radius[::-1]))
check("one that leaves its radius is not", not I.ringed_radial(ROUND, 8, [(7, 0), (4, 1), (4, 2)]))
check("nor a part of one", not I.ringed_radial(ROUND, 8, radius[:2]))
check("nor one whose rings are turned, as it does not run straight in", not I.ringed_radial({**ROUND, "turned": [0, 1, 0]}, 8, radius))
check("nor where the rings do not narrow", not I.ringed_radial({"shape": "round", "rings": [4, 8, 2]}, 8, [(7, 0), (7, 1), (4, 2)])
      and not I.ringed_radial({"shape": "round", "rings": [8, 8, 8]}, 8, [(7, 0), (7, 1), (7, 2)]))
check("nor where a ring's squares do not share the columns evenly", not I.ringed_radial({"shape": "round", "rings": [8, 3, 2]}, 8, [(7, 0), (6, 1), (4, 2)])
      and not I.ringed_radial({"shape": "round", "rings": [8, 4, 0]}, 8, radius) and not I.ringed_radial({"shape": "round", "rings": [16, 4, 2]}, 8, radius))
check("nor one off the grid", not I.ringed_radial(ROUND, 8, [(8, 0), (8, 1), (8, 2)]))
check("nor a run on another board", not I.ringed_radial({"shape": "hex"}, 8, radius) and not I.ringed_radial({}, 8, []))

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
