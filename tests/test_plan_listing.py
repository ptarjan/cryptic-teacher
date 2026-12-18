#!/usr/bin/env python3
# Does plan_listing answer glob.glob(dir/prefix*suffix) as glob.glob does (the same names), take the names off one listing, leave
# every other pattern to glob.glob, and does plan_verdicts.staggered keep every date within MAX_AGE and spread them?
#
#     python3 tests/test_plan_listing.py
#
# A temp directory of empty files; nothing outside it is touched.
import glob
import os
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path

import plan_listing
import plan_verdicts

fails = 0


def check(what, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {what}: want {want!r}, got {got!r}")


tmp = Path(tempfile.mkdtemp())
names = ["1999-01-02_5.a.json", "1999-01-02_5.b.third.json", "1999-01-02_5.json", "1999-01-02_55.a.json", "1999-01-02_6.a.json",
         "1999-01-03_5.a.json", ".1999-01-02_5.hidden.json", "1999-01-02_5.a.png", "zz"]
for n in names:
    (tmp / n).write_text("")
real = glob.glob
patterns = [str(tmp / "1999-01-02_5.*.json"), str(tmp / "1999-01-02_5.*"), str(tmp / "1999-01-02_5*"), str(tmp / "nothing_*.json"),
            str(tmp / "1999-01-0?_5.*.json"), str(tmp / "*.json"), str(tmp / "1999-01-02_[56].*.json"), str(tmp / "1999-*-02_5.*.json"),
            str(tmp / "zz*"), str(tmp / "z*z")]
fast = {p: plan_listing.split(p) for p in patterns}
check("one star after a fixed prefix is answered here", [True, True, True, True, False, False, False, False, True, True],
      [fast[p] is not None for p in patterns])
check("a pattern with one star splits to dir, prefix, suffix", (str(tmp), "1999-01-02_5.", ".json"), plan_listing.split(patterns[0]))
plan_listing._REAL.append(real)
try:
    for p in patterns:
        check(f"same names as glob.glob for {Path(p).name}", sorted(real(p)), sorted(plan_listing.fast_glob(p)))
    check("an unlisted dir gives no names", [], plan_listing.fast_glob(str(tmp / "gone" / "a*.json")))
    check("a keyword goes to glob.glob", sorted(real("*.json", root_dir=str(tmp))), sorted(plan_listing.fast_glob("*.json", root_dir=str(tmp))))
    (tmp / "1999-01-02_5.new.json").write_text("")
    check("a listing taken a moment ago still stands", False, str(tmp / "1999-01-02_5.new.json") in plan_listing.fast_glob(patterns[0]))
    plan_listing._LISTS.clear()
    check("a listing taken again sees the new file", True, str(tmp / "1999-01-02_5.new.json") in plan_listing.fast_glob(patterns[0]))
    old = plan_listing.LISTING_SECONDS
    plan_listing.LISTING_SECONDS = 0
    check("an expired listing is taken again", True, str(tmp / "1999-01-02_5.new.json") in plan_listing.fast_glob(patterns[0]))
    plan_listing.LISTING_SECONDS = old
finally:
    plan_listing._REAL.clear()
    plan_listing._LISTS.clear()

now = 1_000_000_000.0
dates = [plan_verdicts.staggered(f"Item{i}/1999-01-{i % 28 + 1:02d}", now) for i in range(2000)]
check("every staggered date is not after now and within STAGGER of MAX_AGE before it", True,
      all(now - plan_verdicts.STAGGER * plan_verdicts.MAX_AGE <= d <= now for d in dates))
check("the dates spread over the span", True, max(dates) - min(dates) > 0.7 * plan_verdicts.STAGGER * plan_verdicts.MAX_AGE)
check("the same name is dated the same", plan_verdicts.staggered("a/b", now), plan_verdicts.staggered("a/b", now))
check("an answer is never kept longer than MAX_AGE from the day it was worked out", True,
      all(now + plan_verdicts.MAX_AGE - d >= plan_verdicts.MAX_AGE * (1 - plan_verdicts.STAGGER) - 1 for d in dates))

print("test_plan_listing: " + ("failed" if fails else "all passed"))
sys.exit(1 if fails else 0)
