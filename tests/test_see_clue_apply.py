#!/usr/bin/env python3
# apply_annotations stamps a bare "See N" light the clue at N clues (tools/see_clue.py): a model's
# bare null or withheld word on it is released, the stamp is no writer's work (annotatedBy stays
# unset), and a stamp is settled for the shape queue. times-6100's 15-down "See 10" is clued by
# 10-across "He practises multiple 15".
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import shutil
import tempfile
from pathlib import Path
import apply_annotations as A
import fetch_puzzle as F
import groups
import shape_queue

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def light(path, eid="15-down"):
    return next(e for e in F.read_puzzle_file(path)["entries"] if groups.entry_id(e) == eid)


tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp
shape_queue.PATH = tmp / "none.json"
try:
    path = tmp / "times-6100.json"
    shutil.copy(F.resolve_puzzle("times-6100"), path)
    p = F.read_puzzle_file(path)
    for e in p["entries"]:
        e.pop("annotation", None)
        e.pop(F.WITHHELD, None)
    p.pop("annotatedBy", None)
    F.write_puzzle_file(path, p)

    def nulls(**given):
        return {**{groups.entry_id(e): None for e in F.read_puzzle_file(path)["entries"]}, **given}

    A.apply(path, nulls(), by="human")
    e = light(path)
    check("a bare null on the light lands the stamp", e.get("annotation") == {"seeClue": "10-across"})
    check("the stamp credits no annotator", "annotatedBy" not in F.read_puzzle_file(path))

    p = F.read_puzzle_file(path)
    for e in p["entries"]:
        e.pop("annotation", None)
    next(e for e in p["entries"] if groups.entry_id(e) == "15-down")[F.WITHHELD] = {"why": "no clue words",
                                                                                     "clue": "See 10"}
    F.write_puzzle_file(path, p)
    A.apply(path, nulls(**{"15-down": {"withheld": "no clue words of its own"}}), by="human")
    e = light(path)
    check("a withheld word on the light is released by the stamp",
          e.get("annotation") == {"seeClue": "10-across"} and F.WITHHELD not in e)

    check("the shape queue has nothing to redo on a stamp",
          shape_queue.settled(e, "bareInitial: a leaf gives the first letter", F.read_puzzle_file(path)))
    A.apply(path, nulls(), by="human")
    check("applying again leaves the stamp", light(path).get("annotation") == {"seeClue": "10-across"})
finally:
    shutil.rmtree(tmp, ignore_errors=True)

sys.exit(1 if fails else 0)
