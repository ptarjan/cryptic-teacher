#!/usr/bin/env python3
# Does tools/gale_docs.crossword pick the Telegraph's daily "Crossword / 21,0NN"
# (or "Prize Crossword") over its competition articles?
#
#     python3 tests/test_gale_telegraph_pick.py
import _path  # puts tools/ on sys.path
import datetime
import gale_docs

DAILY = "Crossword / 21,053"


def pick(titles):
    k = gale_docs.crossword("TGRH", titles)
    return None if k is None else titles[k]


# The wrong articles came first in the contents on 1993-09-27..10-30.
assert pick(["How to Crack the Cryptic Crossword and Win £5,000", DAILY]) == DAILY
assert pick(["£5,000 answer for first win to Crossword", "Crossword Competition / 14", DAILY]) == DAILY
assert pick(["How to Crack the Cryptic Crossword Answers", "Prize Crossword"]) == "Prize Crossword"
assert pick(["Crossword Competition / 14", "Crossword / 21,070", "Prize Crossword"]) == "Crossword / 21,070"
# No daily title: the old behaviour (first title naming a crossword).
assert pick(["Weather", "How to Crack the Cryptic Crossword and Win £5,000"]) == \
    "How to Crack the Cryptic Crossword and Win £5,000"
assert pick(["Weather"]) is None
# gale_inbox.misfiled's test: a title with no puzzle number is a competition article.
for t in ("Crossword / 21,053", "Prize Crossword", "No. 12,212 across", "Crossword", "Today's Crossword Puzzle"):
    assert gale_docs.numbered(t), t
for t in ("How to Crack the Cryptic Crossword and Win £5,000", "Crossword Competition / 14",
          "£5,000 answer for first win in crossword competition", "How to Crack the Cryptic Crossword Answers"):
    assert not gale_docs.numbered(t), t
# The 1950s-80s clue heading with OCR's separators ("No. 10.146 across" 1958-07-03, "No. 15. 256 across" 1975-01-10).
for t in ("No. 10.146 across", "No. 15. 256 across", "No- 12,345 across", "Mo. 12,345 across", "No, 12,345 across",
          "No. 99,99 across", "No. 12,345B across", "No. 12,345Across", "No. 10,146 across"):
    assert gale_docs.ACROSS.search(t), t
    assert pick(["Flood Belt Stretches across England", "Quick Crossword", t]) == t, t
    assert gale_docs.numbered(t), t
for t in ("Flood Belt Stretches across England", "Across", "Getting across London", "Quick Crossword across"):
    assert not gale_docs.ACROSS.search(t), t
# The 1971-78 solution page is a candidate only when the day has no puzzle title.
SOL = "Solution to Last Week's Crossword"
assert pick(["Weather", SOL]) == SOL
assert pick(["Weather", "Crossword Solution"]) == "Crossword Solution"
assert pick([SOL, "No. 15,256 across"]) == "No. 15,256 across"
assert gale_docs.crosswords("TGRH", [SOL, "No. 15,256 across"]) == [1, 0]
assert gale_docs.numbered(SOL) and gale_docs.numbered("Crossword Solution")
assert pick(["Giant Christmas Crossword Solution"]) is None
assert pick(["Winners of the Crossword"]) is None
# A Sunday issue never takes a solution notice as its puzzle.
assert gale_docs.crossword("TGRH", ["Crossword Solution"], sunday=True) is None
assert gale_docs.MATCHER["TGRH"] >= 10
# 1939-86's puzzle titled by its bare number, taken when the number is the date's.
for d, t in (("1939-12-28", "No. 4,428"), ("1940-01-03", "No. 4,433"), ("1941-07-02", "No. 4,897"),
             ("1944-07-05", "No. 5,830"), ("1945-04-25", "No. 6,079"), ("1945-05-28", "No. 6,106"),
             ("1946-03-12", "No. 6351"), ("1953-03-20", "No. 8528"), ("1954-01-04", "No. 8773"),
             ("1973-06-26", "No. 14,780"), ("1986-04-18", "No. 18,737"), ("1986-08-22", "No. 18,845")):
    day = datetime.date.fromisoformat(d)
    titles = ["Rhine Crossed at Hueningen", "Quick Crossword", t]
    assert gale_docs.crosswords("TGRH", titles, day=day) == [2], (d, t)
    assert gale_docs.numbered(t), t
# A number that is not the date's (a house, a lottery), no date, another paper or a Sunday: not taken.
day = datetime.date(1954, 1, 4)
for t in ("No. 10", "No. 1,234", "No. 8,900", "No. 87730", "No. 8773 Squadron"):
    assert gale_docs.crossword("TGRH", [t], day=day) is None, t
assert gale_docs.crossword("TGRH", ["No. 8773"]) is None
assert gale_docs.crossword("TTDA", ["No. 8773"], day=day) is None
assert gale_docs.crossword("TGRH", ["No. 8773"], sunday=True, day=day) is None
assert gale_docs.crossword("TGRH", ["Quick Crossword 128"], day=day) is None
# The entry names that article, not the page's first.
dvi = {"originalDocument": {"articleTableOfContents": [
    {"docId": "A", "docTitle": "Child Killed", "startingPage": 10},
    {"docId": "B", "docTitle": "No. 8773", "startingPage": 10}]},
    "pageDocuments": [{"pageNumber": 10, "mediaRecordId": "R"}]}
e = gale_docs.entry("TGRH", dvi, day=day)
assert (e["doc"], e["title"]) == ("B", "No. 8773"), e
# The bump to 10 is for misses: a find of matcher 9 is not looked up again.
assert gale_docs.stale("TGRH", {"why": gale_docs.NO_CROSSWORD, "matcher": 9})
assert not gale_docs.stale("TGRH", {"doc": "A", "title": "Big Book of Crosswords", "alone": True, "matcher": 9})
assert gale_docs.stale("TGRH", {"doc": "A", "title": "Big Book of Crosswords", "matcher": 8})
# A feature's number is not the puzzle's (1935-05-23, 1941-11-05, 1961-03-20): the puzzle outranks it, and an
# older entry that kept one is looked up again.
for about, puzzle in (("3,001st Crossword", "Crossword Puzzle No. 3,001"), ("5,000 Crosswords", "No. 5,005 across"),
                      ("1942 Crossword", "No. 10,987 across")):
    assert pick([about, puzzle]) == puzzle, about
    assert not gale_docs.numbered(about), about
    assert gale_docs.stale("TGRH", {"doc": "A", "title": about, "matcher": 2}), about
assert gale_docs.stale("TGRH", {"doc": "A", "title": "19,000th Crossword Competition", "matcher": 10})
assert pick(["Crossword Puzzle", "Today's Crossword Puzzle No. 1,375"]) == "Today's Crossword Puzzle No. 1,375"
print("ok")
