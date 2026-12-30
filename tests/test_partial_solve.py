#!/usr/bin/env python3
# A cold solve refused only for one or two mid-clue definitions is filed with those lights blank.
#
#     python3 tests/test_partial_solve.py
#
# Five whole solves (cryptic-20989 18d, cryptic-20570 20a, cryptic-20548 24d, cryptic-20506 22a,
# cryptic-17147 21a) were withdrawn for one refused definition each. The definition rule is
# unchanged; apply_solution.partial_plan sets the light aside (solutions.partial) when nothing else
# is wrong, and the solve queues are told not to offer the puzzle again (modelPartial).
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import apply_solution as S
import puzzle_io
import prereset_plan as P
import provenance
from _check import indented as check, fails


def entry(n, clue):
    return {"number": n, "direction": "across", "clue": {"text": clue, "enumeration": "5"},
            "position": {"x": 0, "y": n}, "length": 5}


CLUES = ["Fruit pie maker (5)", "Light meal early (5)", "Dog goes back home (5)", "Large cat on top (5)",
         "Bird perched in tree (5)", "Metal worker sits (5)", "Boat sailed far (5)", "Cold drink served (5)"]
puzzle = {"id": "cryptic-1", "entries": [entry(i + 1, c) for i, c in enumerate(CLUES)]}
GOOD = {f"{i + 1}-across": c.split()[0] for i, c in enumerate(CLUES)}      # first word: at the start
MID = {"2-across": "meal", "3-across": "goes back", "5-across": "perched in"}   # inside the clue


def plan(defs, rest=()):
    middle = []
    refused = S.check_definitions(puzzle, {**GOOD, **defs}, middle)
    return S.partial_plan(puzzle, list(rest), refused, middle), refused


left, refused = plan({})
check("good definitions refuse nothing", refused == [] and left == [])

left, refused = plan({"2-across": MID["2-across"]})
check("the rule still refuses a mid-clue definition", len(refused) == 1 and "middle" in refused[0])
check("one such light is set aside", left == ["2-across"])

left, _ = plan({"2-across": MID["2-across"], "3-across": MID["3-across"]})
check("two are set aside", left == ["2-across", "3-across"])

# Near misses: each leaves the whole solve refused.
left, _ = plan({k: v for k, v in MID.items()})
check("three mid-clue lights are a wrong fill, not a slip", left == [])
left, _ = plan({"2-across": MID["2-across"], "4-across": "elephant"})
check("a definition not in the clue is not set aside", left == [])
left, _ = plan({"2-across": MID["2-across"]}, rest=["cell (0, 1): crossing letters disagree"])
check("another failing check refuses it whole", left == [])
left, _ = plan({"1-across": ""})
check("a missing definition is not set aside", left == [])

# A light a person says nobody could solve (Listener 3367's 29-down) is left blank; the rest is judged as ever.
import os
os.environ.pop("CT_TASK_PUZZLE", None)
WHY = {"unsolved": "no word was found that fits its crossings"}
said = lambda raw, p=puzzle, **k: S.unsolved_lights(p, raw, **k)
check("an unsolved light is left blank for the reason given", said({"2-across": WHY, "1-across": {"answer": "ABCDE"}})
      == ({"2-across": WHY["unsolved"]}, []))
check("a fill that says so of none is as before", said({"1-across": {"answer": "ABCDE"}}) == ({}, []))
for name, raw in [("without a reason", {"2-across": {"unsolved": " "}}), ("beside an answer", {"2-across": {**WHY, "answer": "ABCDE"}}),
                  ("on no light", {"9-down": WHY}), ("on three lights", {f"{n}-across": WHY for n in (2, 3, 4)})]:
    check(f"it is refused {name}", bool(said(raw)[1]))
check("... and with squares the fill would prove", bool(said({"2-across": WHY}, squares=[{"x": 0, "y": 0, "holds": "AB"}])[1]))
os.environ["CT_TASK_PUZZLE"] = "cryptic-1"
check("... and from a run, which gives its best answer", "only a person" in "".join(said({"2-across": WHY})[1]))
del os.environ["CT_TASK_PUZZLE"]
blanks = {f"{i + 1}-across": "ABCDE" for i in range(8) if i != 1}
check("its blank answer is no fault, and any other is", [p for p in S.check_fill(puzzle, blanks, {"2-across"})[2] if "no answer" in p] == []
      and [p for p in S.check_fill(puzzle, {**blanks, "3-across": ""}, {"2-across"})[2] if "no answer" in p] == ["3-across: no answer given"])
check("the check says which was not solved", S.blank_note(["2-across", "3-across"], (), {"3-across"})
      == ", 2-across left blank (its definition is mid-clue), 3-across left blank (not solved)")

# The file shape and the queues.
solved = {**puzzle, "solutions": {"origin": "model", "model": "m", "date": "2026-12-04", "check": "c",
                                  "partial": ["2-across"]}}
solved["entries"] = [dict(e, solution="ABCDE") if e["number"] != 2 else dict(e) for e in puzzle["entries"]]
check("the blank light is the model's partial", provenance.model_partial(solved) == ["2-across"])
check("the solutions block passes provenance",
      not [f for f in provenance.check(solved) if "partial" in f])
blog = {**solved, "solutions": {"origin": "writeup", "blog": "fifteensquared", "url": "https://x.example/y",
                                "date": "2026-12-04", "check": "c", "partial": ["2-across"]}}
check("a blog's partial is not the model's", provenance.model_partial(blog) == [])
check("a model partial is offered to a solve once more", puzzle_io.cold_solvable({"modelPartial": True, "partial": 1}))
check("a blog partial still is", puzzle_io.cold_solvable({"partial": 1}))
check("a model partial queues with the cold solves, a blog partial does not",
      P.cold_row({"partial": 1, "modelPartial": True}) and not P.cold_row({"partial": 1}))

# The retry asks only for the blank lights: the filed answers come back as they were.
retry = {**solved, "entries": [dict(e, solution=f"LET{e['number']}X"[:5].ljust(5, "X")) if e["number"] != 2 else dict(e)
                               for e in puzzle["entries"]]}
same = {f"{e['number']}-across": e["solution"] for e in retry["entries"] if e.get("solution")}
check("a retry that repeats every filed answer passes the filed check",
      S.check_filed(retry, {**same, "2-across": "ABCDE"}) == [])
check("a retry that changes a filed answer is refused",
      len(S.check_filed(retry, {**same, "2-across": "ABCDE", "5-across": "ZZZZZ"})) == 1)
check("a retry that drops a filed answer is refused", len(S.check_filed(retry, {"2-across": "ABCDE"})) == 7)
two = {**solved, "solutions": {**solved["solutions"], "partial": ["2-across", "3-across"]},
       "entries": [{k: v for k, v in e.items() if k != "solution" or e["number"] != 3} for e in solved["entries"]]}
plan_of = lambda p, ids: S.partial_plan(p, [], ["x"] * len(ids), ids)
check("a retry that fills one of two blank lights leaves the other", plan_of(two, ["3-across"]) == ["3-across"])
check("a retry that fills neither is refused", plan_of(two, ["2-across", "3-across"]) == [])
check("a retry that blanks another light is refused", plan_of(two, ["4-across"]) == [])
check("a retry of one blank light is not filed without it", plan_of(solved, ["2-across"]) == [])
check("a first solve has no filed answers to hold", S.check_filed(puzzle, {"2-across": "ABCDE"}) == [])

sys.exit(1 if fails else 0)
