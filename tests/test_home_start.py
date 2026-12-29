#!/usr/bin/env python3
# The home page's generated parts: the puzzle it hands a newcomer, and the links
# to it from every generated page (page_home.py, page_html.masthead).
#
#     python3 tests/test_home_start.py
#
# A synthetic index, so nothing here reads the corpus.
import json
import re
import sys
from datetime import date

import _path  # puts tools/ on sys.path
import build_seo_pages as B
import page_html

TODAY = date(2026, 12, 29)
fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


def row(series, number, day, index, band="Gentle", **more):
    return {"id": f"{series}-{number}", "series": series, "number": number, "date": day, "hasSolutions": True,
            "annotated": True, "solutionsUnofficial": False, "difficulty": {"band": band, "index": index}, **more}


easy = row("quiptic", 1413, "2026-12-20", 0.42)
odd = [
    row("cryptic", 30201, "2026-12-29", 0.10, tags=["pangram"]),
    row("cryptic", 30200, "2026-12-28", 0.11, annotated=False),
    row("cryptic", 30199, "2026-12-27", 0.12, solutionsUnofficial="prize"),
    row("cryptic", 30198, "2026-12-26", 0.13, blog="fifteensquared"),
    row("cryptic", 30197, "2026-12-25", 0.14, band="Moderate"),
    row("cryptic", 29000, "2022-12-25", 0.15),
]
harder = row("times", 29729, "2026-12-18", 0.50)
unrated = dict(row("times", 29738, "2026-12-29", 0), difficulty=None)
idx = {"puzzles": [*odd, harder, unrated, easy]}

check("the start is the easiest recent ordinary puzzle", B.start_puzzle(idx, TODAY) is easy)
front = B.homepage_front(idx, TODAY)
check("its button opens the solver with the walk and names the paper",
      f'href="{B.BASE}/?p=quiptic-1413&amp;walk=1"' in front and "Guardian Quiptic No 1,413" in front)
check("with none to offer there is no button", "<a" not in B.homepage_front({"puzzles": odd}, TODAY))
page = (B.ROOT / "index.html").read_text(encoding="utf-8")
check("index.html has the one place for it", len(re.findall(r"<!-- FRONT-START .*?<!-- FRONT-END -->", page, re.S)) == 1)


def refused(text):
    """Whether copy about the whole site may not say this, in a collection of three papers."""
    three = {"puzzles": [easy, harder, row("listener", 4800, "2026-12-20", 0.9)]}
    try:
        B.assert_names_all_papers("the test's copy", text, three)
    except SystemExit:
        return True
    return False


check("copy that names one paper of several is refused", refused("Hints for the Listener's crossword"))
check("a script's addEventListener names no paper", not refused("window.addEventListener('hashchange', f)"))

crumbs = [("Cryptic Teacher", "/"), ("Learn", "/learn/")]
head = page_html.masthead(crumbs)
check("a generated page's title and first crumb link the home page", head.count(f'href="{B.BASE}/#home"') == 2)
trail = json.dumps(page_html.breadcrumb_ld(crumbs))
check("and search engines are given the plain address", f'"{B.BASE}/"' in trail and "#home" not in trail)
sys.exit(1 if fails else 0)
