"""LINKED_HEAD: the reason's due() and the linked run's tail numbers cut from the clue's words (plain script, no pytest)."""
import importlib.util
import os

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

spec = importlib.util.spec_from_file_location(
    "linked_head", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "reasons", "20261202_2359_linked_head.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
v = {"imageDisagrees": "12-across: the enumeration reads as ['8'], the grid holds 4 letters",
     "blank": {"14-across": "no reading laid a clue on it"}}
row = {"edition": "GaleTimes1949UKEnglish/1949-06-24", "inputs": "x", "readAt": "2026-11-15T15:20:27+00:00", "verdicts": [v]}
assert mod.due(row)
assert not mod.due({**row, "readAt": "2999-01-01T00:00:00+00:00"})
assert not mod.due({**row, "verdicts": [{**v, "blank": {"14-down": "no reading laid a clue on it"}}]})
assert not mod.due({**row, "edition": "GaleFT1949UKEnglish/1949-06-24"})
assert fa.linked_tail_numbers("14 Alfred's company goes short", [14]) == "Alfred's company goes short"
assert fa.linked_tail_numbers("14th of July (8)", [14]) == "14th of July (8)"
assert fa.linked_tail_numbers("Alfred's 14 company", [14]) == "Alfred's 14 company"
print("ok")
