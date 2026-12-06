#!/usr/bin/env python3
# Does reprints.carried give an unsolved copy its other print's answers and
# solutions block (a model solve stays model, an official key stays published),
# let a model fill take a published key, and leave every other pair alone?
#
#     python3 tests/test_carry_reprints.py
import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent / "tools")
import _path  # puts tools/ on sys.path
import reprints as R

fails = 0


def run(cases):
    global fails
    for what, have, want in cases:
        ok = have == want
        fails += not ok
        print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want!r}, got {have!r}"))


def puzzle(pid, origin, answers, **solutions):
    entries = [{"number": n, "direction": "across", "position": {"x": 0, "y": n}, "length": 3,
                "clue": {"text": f"clue {n} {pid}", "enumeration": "3"},
                **({"solution": a} if a else {})} for n, a in enumerate(answers, 1)]
    return {"id": pid, "dimensions": {"cols": 3, "rows": 3}, "entries": entries,
            "solutions": {"origin": origin, **solutions}}


unsolved = puzzle("book-1", "unsolved", [None, None])
model = puzzle("sundaytimes-1", "model", ["CAT", "DOG"], model="opus", date="2026-12-01", check="2 entries")
published = puzzle("sundaytimes-2", "published", ["CAT", "DOG"])
got = R.carried(unsolved, model)
run((
    ("answers carried", [e["solution"] for e in got["entries"]], ["CAT", "DOG"]),
    ("model stays model", got["solutions"]["origin"], "model"),
    ("model detail kept", got["solutions"]["model"], "opus"),
    ("check says where from", "sundaytimes-1" in got["solutions"]["check"], True),
    ("clue words stay", got["entries"][0]["clue"]["text"], "clue 1 book-1"),
    ("published stays published", R.carried(unsolved, published)["solutions"], {"origin": "published"}),
    ("model takes the key", R.carried(model, published)["solutions"], {"origin": "published"}),
    ("published is not overwritten", R.carried(published, model), None),
    ("two unsolved carry nothing", R.carried(unsolved, puzzle("book-2", "unsolved", [None, None])), None),
    ("a model never replaces a model", R.carried(model, puzzle("x-1", "model", ["CAT", "DOG"])), None),
))
sys.exit(1 if fails else 0)
