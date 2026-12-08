#!/usr/bin/env python3
# Does fetch_anagrammer read a saved anagrammer.com page into (clue, answer) rows, tell a blocked page
# from a missing one, and build the page URL?
#
#     python3 tests/test_fetch_anagrammer.py
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
import fetch_anagrammer as f

fails = 0


def check(what, want, got):
    global fails
    print(("ok   " if want == got else "FAIL ") + what
          + ("" if want == got else f": expected {str(want)[:60]!r}, got {str(got)[:60]!r}"))
    fails += want != got


page = (Path(__file__).parent / "fixtures" / "anagrammer_telegraph_2008-01-06.html").read_text()
rows = f.parse_rows(page)
check("rows", 8, len(rows))
check("first row", ("''Complete with twirling cane,'' is what I said", "UTTERANCE"), rows[0])
check("one block", 1, f.blocks(rows))
check("two blocks", 2, f.blocks([("b", "X"), ("c", "Y"), ("a", "Z")]))
check("classify ok", "ok", f.classify(200, "t", "x", page))
check("classify missing", "missing", f.classify(200, "t", "No answers available for this date.", "<html></html>"))
check("classify 404", "missing", f.classify(404, "t", "", ""))
for st, title, text in ((403, "t", ""), (429, "t", ""), (200, "Just a moment...", ""),
                        (200, "t", "Verify you are human"), (200, "t", "plain page")):
    try:
        f.classify(st, title, text, "<html></html>")
        check(f"stops on {st} {title} {text}", "Stop", "no stop")
    except f.Stop:
        check(f"stops on {st} {title} {text}", True, True)
check("url", "https://www.anagrammer.com/crossword/answers/21/The_Times_-_Cryptic/Mar-05-2016",
      f.page_url("times", "2016-03-05"))
sys.exit(1 if fails else 0)
