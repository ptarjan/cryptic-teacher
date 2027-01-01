#!/usr/bin/env python3
# A page that lists puzzles shows puzzles, not prose about them. What a badge means is
# said on the badge (title, web/tips.js), so the words around the rows are capped here.
# A paper's own description (tools/data/series_blurbs.json) is counted apart: it says what
# the paper is like, and has a cap of its own.
#
#     python3 tests/test_page_words.py
#
# A synthetic index, so nothing here reads the corpus or writes to the tree.
import html
import re
import sys
from datetime import date, timedelta

import _path  # puts tools/ on sys.path
import build_seo_pages as B
import setters
import site_words
from _check import indented as check, fails

CAP = 25         # words of helper prose on one page, all its paragraphs together
BLURB_CAP = 40   # words of one paper's description


def text(markup):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def helper_prose(page, blurbs=()):
    """The paragraphs of a page's main part, without its rows, year links, buttons and papers' descriptions."""
    body = page.split("<main", 1)[-1].split("<footer", 1)[0]
    for blurb in blurbs:
        body = body.replace(blurb, "")
    body = re.sub(r"<(ul|ol|nav|header|table|figure|svg|details)\b.*?</\1>", " ", body, flags=re.S)
    paras = re.findall(r"<p\b([^>]*)>(.*?)</p>", body, flags=re.S)
    return [text(words) for attrs, words in paras if not re.search(r"s-years|s-cta", attrs)]


def puz(i, series, day):
    return {"id": f"{series}-{i}", "series": series, "number": i, "date": day.isoformat(), "setter": "Arachne",
            "hasSolutions": True, "joy": "loved", "annotated": i % 2 == 0,
            "difficulty": {"percentile": 10 * (i % 10), "band": "Tough" if i % 10 >= 5 else "Gentle"}}


d0 = date(2025, 1, 1)
rows = [puz(i, s, d0 + timedelta(days=i)) for s in ("times", "cryptic") for i in range(30)]
idx = {"puzzles": B.newest_first(rows)}
years = B.listings(idx)["times"]
blurbs = [B.series_blurb(s, ps, **kw) for s in ("times", "cryptic")
          for ps in [[p for p in idx["puzzles"] if p["series"] == s]] for kw in ({}, {"books_listed": False})]
B.set_setters(idx)
pages = {
    "all puzzles": B.hub_page(idx),
    "a paper": B.series_page("times", years, date(2030, 1, 1)),
    "a year": B.listing_page("times", "2025", years["2025"], None, None),
    "a setter": B.setter_page("arachne", *setters.groups(rows)["arachne"]),
    "a difficulty label": B.label_page("diff", "tough", idx),
    "an enjoyment label": B.label_page("joy", "loved", idx),
}
for name, page in pages.items():
    said = helper_prose(page, blurbs)
    count = sum(len(p.split()) for p in said)
    check(f"{name}: {count} words of helper prose, at most {CAP}" + ("" if count <= CAP else f": {said}"), count <= CAP)
    check(f"{name}: no clauses strung together by semicolons", not any(";" in p for p in said))
    check(f"{name}: the rows are there", "s-index" in page or "s-series" in page)

# The counter itself: a paragraph before the rows counts, a row does not.
probe = '<main><p>full hints: every clue explained</p><ul class="s-index"><li><p>a row</p></li></ul></main><footer><p>x</p></footer>'
check("a paragraph is counted and a row is not", helper_prose(probe) == ["full hints: every clue explained"])

for series, words in site_words.series_blurbs().items():
    n = len(text(words).split())
    check(f"{series}'s description is {n} words, at most {BLURB_CAP}", n <= BLURB_CAP)

sys.exit(1 if fails else 0)
