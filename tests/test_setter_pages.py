#!/usr/bin/env python3
# A setter has a page (/setters/<slug>/) when they have setters.MIN_PUZZLES puzzles; one
# pseudonym used in two papers is one page; a byline that names nobody has none; a page
# lists puzzles by paper, newest first, each with its date and badges; and the label
# pages' rows are in newest-first order too, whatever order the index holds them in.
#
#     python3 tests/test_setter_pages.py
import re
import sys
from datetime import date, timedelta

import _path  # puts tools/ on sys.path
import build_seo_pages as B
import setters

got = {}
SERIES = ("cryptic", "toughie", "sundaytough")


def puz(i, series, setter, day, joy=None, band=None):
    p = {"id": f"{series}-{i}", "series": series, "number": i, "date": day.isoformat(), "setter": setter}
    if joy:
        p["joy"] = joy
    if band:
        p["difficulty"] = {"band": band}
    return p


d0 = date(2020, 1, 1)
rows = []
# Arachne signs in two papers and with two spellings; Paul has 4 puzzles; the rest name nobody.
for i in range(3):
    rows.append(puz(i, "cryptic", "Arachne", d0 + timedelta(days=i), "loved", "Tough"))
for i in range(3, 6):
    rows.append(puz(i, "toughie", "ARACHNE ", d0 + timedelta(days=i * 7), "liked", "Tough"))
for i in range(4):
    rows.append(puz(100 + i, "cryptic", "Paul", d0))
for name in ("Anonymous", "The Guardian Editor", "unknown", "", None, "Guardian"):
    for i in range(6):
        rows.append(puz(200 + i, "cryptic", name, d0))
found = setters.groups(rows)

got["MERGED"] = sorted(found) == ["arachne"] and len(found["arachne"][1]) == 6
got["NAME_IS_COMMONEST_SPELLING"] = found["arachne"][0] == "Arachne"
got["SLUG_FOLDS"] = setters.slug("Dr. Zoë  O'Brien") == "dr-zoe-o-brien"
got["TABLE_BY_SPELLING"] = setters.table(rows) == {"ARACHNE": "arachne", "ARACHNE ": "arachne", "Arachne": "arachne"}

B.set_setters({"puzzles": rows})
page = B.setter_page("arachne", *found["arachne"])
got["PAGE_NAMES_BOTH_PAPERS"] = "Guardian" in page and "Toughie" in page and "6 puzzles" in page
got["PAGE_TYPICAL"] = bool(re.search(r"Typical difficulty: <a class=\"badge diff diff-tough\"", page)) and \
    bool(re.search(r"Typical enjoyment: <a class=\"badge joy joy-", page))
days = re.findall(r"<span class=\"p-meta\">([^<]*)</span>", page)
got["PAGE_NEWEST_FIRST"] = days == [B.row_date(p) for p in B.newest_first(rows[:3]) + B.newest_first(rows[3:6])]
# Label and setter pages are for readers: their rows open the app.
for _rel, _text in (("setters/arachne", page), ("enjoyment/loved", B.label_page("joy", "loved", {"puzzles": rows}))):
    B.assert_no_answer_links(B.ROOT / _rel / "index.html", _text)
got["ROWS_HAVE_PLAIN_BADGES"] = "<span class=\"badge joy joy-loved\">" in page and "<a class=\"badge diff" not in \
    "".join(re.findall(r"<li>.*?</li>", page))
got["LINKED_ONLY_WITH_PAGE"] = B.setter_link("ARACHNE ").startswith("<a ") and B.setter_link("Paul") == "Paul" \
    and B.setter_link("Anonymous") == "Anonymous"
index = B.setters_index(B._SETTERS)
got["INDEX_LISTS"] = 'href="https://' in index and "/setters/arachne/" in index and "/setters/paul/" not in index

# A label page lists newest first whatever order the index holds, and shows date and the other badge.
shuffled = [puz(i, "toughie", "X", d0 + timedelta(days=(i * 37) % 11), "loved", "Brutal") for i in range(8)]
label = B.label_page("joy", "loved", {"puzzles": shuffled})
shown = re.findall(r"<span class=\"p-meta\">([^<]*)</span>", label)
got["LABEL_NEWEST_FIRST"] = len(shown) == 8 and shown == [B.row_date(p) for p in B.newest_first(shuffled)] \
    and [p["date"] for p in B.newest_first(shuffled)] == sorted((p["date"] for p in shuffled), reverse=True)
got["LABEL_ROWS_OTHER_BADGE"] = "<span class=\"badge diff diff-brutal\">" in label

B._SETTERS.clear()
got["NO_PAGES_NO_LINKS"] = B.setter_link("Arachne") == "Arachne"

bad = [k for k, v in got.items() if not v]
for k, v in got.items():
    print(("ok   " if v else "FAIL ") + k)
sys.exit(1 if bad else 0)
