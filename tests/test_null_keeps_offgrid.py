#!/usr/bin/env python3
# The null rule (apply_annotations.keep_on_null) over the clues apply_also writes: a further clue of a
# light and a clue off the grid. A repeat run answered null for clues it was not asked for and wiped
# 59 of the 60 hints of listener-4269.
#
#     python3 tests/test_null_keeps_offgrid.py
import copy
import os

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import apply_annotations as A
import groups
from _check import indented as check, fails


def hint(text):
    return {"explanation": {"walkthrough": text}}


PUZZLE = {
    "entries": [{"number": 22, "direction": "across", "length": 4, "solution": "TEAS",
                 "clue": {"text": "Brews", "enumeration": "4"},
                 "alsoClued": [{"text": "Irritates", "enumeration": "4", "annotation": hint("further")}]}],
    "offGrid": [{"label": "1", "solution": "WROATH", "clue": {"text": "Bad luck", "enumeration": "6"},
                 "annotation": hint("line")}],
}
FURTHER, LINE = "22-across/2", "1-offgrid"
HEAD = dict(groups.clue_holders(PUZZLE))
NULLS = {FURTHER: None, LINE: None}
BOTH = {FURTHER: hint("further"), LINE: hint("line")}
NEITHER = {FURTHER: None, LINE: None}


def run(annotations, puzzle=None, committed=HEAD, **kw):
    """({id: hint}, ids kept, {id: item}) after apply_also on a copy of `puzzle`."""
    puzzle, held = copy.deepcopy(puzzle or PUZZLE), []
    A.apply_also(puzzle, annotations, [], committed=copy.deepcopy(committed), held=held, **kw)
    items = {FURTHER: puzzle["entries"][0]["alsoClued"][0], LINE: puzzle["offGrid"][0]}
    return {k: v.get("annotation") for k, v in items.items()}, held, items


got, held, _ = run(NULLS)
check("a null keeps a committed hint", got == BOTH and held == [FURTHER, LINE])

mended = copy.deepcopy(PUZZLE)
mended["offGrid"][0]["annotation"] = hint("the run's own")
mended["entries"][0]["alsoClued"][0]["annotation"] = hint("the run's own")
check("and puts the committed copy back", run(NULLS, mended)[0] == BOTH)

got, held, items = run(NULLS, withheld={k: {"why": "cut short in print", "recheck": None} for k in NULLS})
check("withheld removes it and keeps the reason",
      got == NEITHER and not held and all(A.WITHHELD in item for item in items.values()))

got, held, _ = run(NULLS, only=["22-across"])
check("a scoped run leaves the others", got == BOTH and not held)
check("and writes nothing new to them", run({FURTHER: hint("new"), LINE: hint("new")}, only=[])[0] == BOTH)

changed = copy.deepcopy(PUZZLE)
changed["entries"][0]["solution"], changed["offGrid"][0]["solution"] = "SEAT", "WRAITH"
check("a changed answer loses the hint", run(NULLS, changed)[0] == NEITHER)

reworded = copy.deepcopy(PUZZLE)
reworded["entries"][0]["alsoClued"][0]["text"], reworded["offGrid"][0]["clue"]["text"] = "Annoys", "Ill luck"
check("and so does a changed clue", run(NULLS, reworded)[0] == NEITHER)

check("a run's own uncommitted hint may be nulled", run(NULLS, committed={})[0] == NEITHER)

raise SystemExit(bool(fails))
