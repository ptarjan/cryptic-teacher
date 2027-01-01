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

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
