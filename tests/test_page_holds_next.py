"""PAGE_HOLDS_NEXT: a page whose scan is already filed as No N+1 keeps it when its stored title reads N (last week's
solution heading), and no other page is moved."""
import datetime
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
from _check import plain as check, fails

HELD = {2753: "1977-12-11", 2758: "1978-01-22", 2759: "1978-01-29", 2776: "1978-06-11", 2777: "1978-06-18",
        2778: "1978-06-25"}
DATES = fa.Held({n: datetime.date.fromisoformat(d) for n, d in HELD.items()})
PAGES = {(f"page/{d}", d): [n] for n, d in HELD.items()}
fa.held_dates = lambda series: DATES
fa.held_scans = lambda series: PAGES
fa.held_gale_docs = lambda series: {}
fa.page_url = lambda d, found, leaf: f"page/{found['date']}"
fa.sunday_label = lambda *a: None  # SUNDAY_LABEL_NEXT reads the real page cache (test_sunday_label covers it)


def number(day, title, solutions=()):
    hit = {"number": title, "leaf": 0, "box": [0, 0, 1, 1]}
    found = {"date": day, "item": f"GaleSundayTimes{day[:4]}UKEnglish", "puzzles": [hit],
             "solutions": [{"number": n, "leaf": 0} for n in solutions]}
    return fa.filed_number(Path("/nonexistent") / found["item"] / day, found, hit)


got = number("1978-01-22", 2757)
check(f"a page filed as 2758 and titled 2757 keeps 2758 across the Christmas gap: {got}", got[0] == 2758 and not got[2])
got = number("1978-06-18", 2776)
check(f"and where the title is the number filed a week back: {got}", got[0] == 2777 and not got[2])
got = number("1978-01-22", 2758)
check(f"a title that is the filed number stands: {got}", got[0] == 2758 and not got[2])
got = number("1978-01-15", 2756)
check(f"a page filed under nothing keeps its title: {got}", got[0] == 2756)
got = number("1978-06-18", 2776, solutions=[2775])
check(f"a title its own solution heading vouches is not moved: {got}", got[0] != 2777)
PAGES[("page/1978-01-29", "1978-01-29")] = [2759, 2760]
got = number("1978-01-29", 2759)
check(f"a page holding its title and the next keeps its title: {got}", got[0] == 2759)

if fails:
    print("test_page_holds_next: failed")
    sys.exit(1)
print("test_page_holds_next: all passed")
