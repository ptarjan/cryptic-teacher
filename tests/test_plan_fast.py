#!/usr/bin/env python3
# Do plan_fast's stand-ins (hang_alts, ft_hang_edge from the cached rapid/ listing, suntel_title_of once a row) answer
# what fa's own answer, and do they stand only for the length of a plan (scope)?
#
#     python3 tests/test_plan_fast.py
#
# A fake crop dir under a temp dir; nothing outside it is touched.
import json
import os
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path
tmp = Path(tempfile.mkdtemp())
os.environ["HOME"] = str(tmp)
os.environ.pop("CT_PLAN_FAST", None)

import file_archive_org_puzzles as fa
import plan_fast

fails = 0
def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")

rapid = tmp / "crops" / "rapid"
rapid.mkdir(parents=True)
fa.CROPS = tmp / "crops"
fa._CROP_INDEX.clear()
def win(x0, n=3):
    return {"box": [x0, 0, x0 + 300, 100], "words": [[x0, i * 10, x0 + 50, i * 10 + 9, "word"] for i in range(n)]}
def put(name, body):
    (rapid / name).write_text(body if isinstance(body, str) else json.dumps(body))
put("1940-10-07_3315.ch.json", {**win(1635), "more": [win(2100), win(1000, 1)]})
put("1940-10-07_3315.en5.json", win(1650))
put("1940-10-07_3315.third.json", win(500))      # skipped by both
put("1940-10-07_3315.times.json", win(600))      # skipped by both
put("1940-10-07_3315..json", win(1800))           # glob's * matches nothing between the dots
put("1940-10-07_33150.ch.json", win(777))         # another number
put("1940-10-07_3316.ch.json", "{not json")       # unreadable: skipped
put("1940-10-08_3315.ch.json", win(1200))         # another day
put("1940-10-07_3315.ch.txt", "x")                # not .json
(fa.CROPS / "rapid" / "notes.txt").write_text("x")
fa.ft_hang = lambda words: 40 if len(words) > 2 else None   # both the originals and the stand-ins call this

orig_alts, orig_edge, orig_titled = fa.hang_alts, fa.ft_hang_edge, fa.suntel_title_of
days = [Path("/c/item/1940-10-07"), Path("/c/item/1940-10-08"), Path("/c/item/1940-10-09"), Path("/c/item/short")]
asks = [(d, {"number": n}) for d in days for n in (3315, 3316, 33150, 99, None)]
want_alts = [orig_alts(d, hit) for d, hit in asks]
want_edge = [[orig_edge(d, hit, x) for x in (1635, 1650, 2100, 1000, 1800, 5)] for d, hit in asks]
check("the originals find hangs here (the fixture is not empty)", True, any(want_alts) and any(any(e) for e in want_edge))

with plan_fast.scope(fa) as fast:
    check("inside the scope the stand-ins are bound", True, fast is not None and fa.hang_alts != orig_alts and fa.ft_hang_edge != orig_edge)
    check("hang_alts answers what glob + parse answered", want_alts, [fa.hang_alts(d, hit) for d, hit in asks])
    check("ft_hang_edge answers what glob + parse answered", want_edge,
          [[fa.ft_hang_edge(d, hit, x) for x in (1635, 1650, 2100, 1000, 1800, 5)] for d, hit in asks])
    check("the files are parsed once a scope", 1, sum(1 for k in fast.held if k == ("1940-10-07", 3315)))
    # the listing is not made again for each ask
    listed = []
    real = fa._crop_index
    fa._crop_index = lambda sub: (listed.append(sub), real(sub))[1]
    fa.hang_alts(days[0], {"number": 3315})
    fa._crop_index = real
    check("a repeated ask lists nothing", [], listed)
    # suntel_title_of once a row
    calls = []
    # (the scope puts fast.orig back on exit, so the real one is returned to it below)
    fast.orig["suntel_title_of"] = lambda rel: (calls.append(rel), 1500)[1]
    check("suntel_title_of answers", 1500, fa.suntel_title_of("item/1990-01-28"))
    fa.suntel_title_of("item/1990-01-28")
    fa.suntel_title_of("item/1990-02-04")
    check("... asked of the page once a row", ["item/1990-01-28", "item/1990-02-04"], calls)
    with plan_fast.scope(fa) as inner:
        check("a nested scope changes nothing", None, inner)
    fast.orig["suntel_title_of"] = orig_titled
check("the originals are back after it", (orig_alts, orig_edge, orig_titled), (fa.hang_alts, fa.ft_hang_edge, fa.suntel_title_of))
check("... and the memos went", [], plan_fast._ACTIVE)

try:
    with plan_fast.scope(fa):
        raise ValueError("a plan failed")
except ValueError:
    pass
check("the originals are back when the plan raised", (orig_alts, orig_edge, orig_titled), (fa.hang_alts, fa.ft_hang_edge, fa.suntel_title_of))

os.environ["CT_PLAN_FAST"] = "0"
with plan_fast.scope(fa) as off:
    check("CT_PLAN_FAST=0 binds nothing", (None, orig_alts), (off, fa.hang_alts))

print("test_plan_fast: " + ("failed" if fails else "all passed"))
sys.exit(1 if fails else 0)
