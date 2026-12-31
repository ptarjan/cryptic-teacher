# Does a replay that merges a publication with a second look on the same model solve leave a record
# provenance.check accepts? book-7021 (12-31): book_keys published it while a run added solutions.looked.
#
#     python3 tests/test_merge_published.py
import sys

import _path  # puts tools/ on sys.path
from _check import indented as check, fails
import json_merge

SOLVE = {"origin": "model", "model": "m", "date": "2026-12-31", "check": "c"}
PUBLISHED = {"origin": "published", "previousOrigin": "model"}
LOOKED = {"looked": {"1-across": {"answer": "AB", "sure": 90, "flag": False}}}


def pz(solutions):
    return {"id": "x-9", "solutions": solutions, "entries": [{"number": 1, "direction": "across", "solution": "AB"}]}


for name, a, b in (("the publication replayed onto the look", {**SOLVE, **LOOKED}, PUBLISHED),
                   ("the look replayed onto the publication", PUBLISHED, {**SOLVE, **LOOKED})):
    got = json_merge.merge_puzzle(pz(SOLVE), pz(a), pz(b))["solutions"]
    check(f"{name}: the published record alone stands", got == PUBLISHED)
both = json_merge.merge_puzzle(pz(SOLVE), pz({**SOLVE, **LOOKED}), pz({**SOLVE, "officialKey": "never"}))["solutions"]
check("an unpublished solve keeps what each side added", both == {**SOLVE, **LOOKED, "officialKey": "never"})
sys.exit(1 if fails else 0)
