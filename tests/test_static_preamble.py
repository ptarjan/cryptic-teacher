#!/usr/bin/env python3
# A static puzzle page shows the special instructions the solver shows: the
# printed preamble, or else the preambleReport, labelled as not the printed
# wording. Without them "Method: three letters appear disguised" clues cannot
# be read. Fixtures only: no corpus needed.
import _path  # puts tools/ on sys.path

import build_seo_pages as B
import page_puzzle
from _check import detailed_got as check, fails

page_puzzle.site_card_alt = lambda: "A cryptic clue explained in three steps."  # the real one reads the corpus
puz = {"id": "x-1", "series": "everyman", "number": 4172, "setter": None, "date": "2026-10-04", "name": "x",
       "entries": [{"number": 9, "direction": "down", "clue": {"text": "Pet (3)"}, "solution": "CAT"}],
       "dimensions": {"cols": 15, "rows": 15}}
REPORT = {"from": "blog", "url": "https://example.org/a", "text": "The theme is rivers."}


def body(**extra):
    return B.puzzle_page({**puz, **extra}, None, None, None).split("</head>")[1]


got = body(preamble="Method: <three> letters appear disguised.")
check("the printed preamble, escaped, above the clues",
      "Method: &lt;three&gt; letters appear disguised." in got.split("Across")[0].split("Down")[0], got)
got = body(preambleReport=REPORT)
check("a blog's report is labelled and linked", "not the printed wording" in got and "The theme is rivers." in got
      and 'href="https://example.org/a"' in got, got)
got = body(preambleReport={"from": "answers", "text": "All rivers."})
check("our own report says so", "worked them out from the answers" in got and "All rivers." in got, got)
got = body(preamble="Printed words.", preambleReport=REPORT)
check("the report wins, as in the solver", "The theme is rivers." in got and "Printed words." not in got, got)
got = body(preamble="Printed words.", preambleReport={"from": "answers", "beside": True, "text": "All rivers."})
check("one beside the printed preamble is not shown", "Printed words." in got and "All rivers." not in got, got)
got = body(preamble="Printed words.", paperErrorNote="A bar is <missing>.")
check("our note of the paper's error, marked ours, beside the printed preamble",
      "Printed words." in got and "not the paper's words): A bar is &lt;missing&gt;." in got, got)
got = body(preamble="On bells: 1 & 2: ring them.", preambleTable={"after": "bells: 1 & 2:", "rows": [["1 2", "<3"], ["2 1", "4"]]})
check("a table stands under its words of the preamble, which runs on after it",
      '1 &amp; 2:</p>\n<table><tr><td>1 2</td><td>&lt;3</td></tr><tr><td>2 1</td><td>4</td></tr></table>\n'
      '<p class="s-preamble">ring them.</p>' in got, got)
check("a table ruled in boxes is", '<table class="boxed"><tr><td>P</td>' in body(
    preamble="Key: go.", preambleTable={"after": "Key:", "boxed": True, "rows": [["P", "Q"], ["R", "S"]]}))
got = B.puzzle_page({**puz, "entries": [{**puz["entries"][0], "alsoClued": [{"text": "Second <one>"}]}]}, None, None, None)
check("a light's further clue is on the page after its first", "<h3>Second &lt;one&gt;</h3>" in got.partition("Pet (3)</h3>")[2], got)
check("nothing without either", "s-preamble" not in body())

raise SystemExit(1 if fails else 0)
