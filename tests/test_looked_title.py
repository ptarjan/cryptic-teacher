"""LOOKED_TITLE: a number looked at on the page's own heading (--seen) is not overruled by a misprinted Gale citation,
and still has to fit the filed weekly run."""
import datetime
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
from _check import plain as check, fails

DATES = fa.Held({n: datetime.date.fromisoformat(d) for n, d in {2092: "1965-03-07", 2094: "1965-03-21"}.items()})
fa.held_dates = lambda series: DATES
fa.held_scans = lambda series: {}
fa.held_gale_docs = lambda series: {}
fa.page_url = lambda d, found, leaf: "page"
fa.sunday_label = lambda *a: None
fa.gale_cited_number = lambda d, day, paper: 2098


def number(title, **looked):
    hit = {"number": title, "leaf": 0, "box": [0, 0, 1, 1], **looked}
    found = {"date": "1965-03-14", "item": "GaleSundayTimes1965UKEnglish", "puzzles": [hit], "solutions": []}
    return fa.filed_number(Path("/nonexistent") / found["item"] / "1965-03-14", found, hit)


got = number(2093)
check(f"unlooked, the citation is taken and breaks the run: {got}", got[0] is None and "2098" in got[2])
got = number(2093, looked=True)
check(f"a looked-at title stands against the citation: {got}", got[0] == 2093 and not got[2])
got = number(2095, looked=True)
check(f"a looked-at title off the weekly run is still refused: {got}", got[0] is None)

if fails:
    print("test_looked_title: failed")
    sys.exit(1)
print("test_looked_title: all passed")
