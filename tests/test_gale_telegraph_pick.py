#!/usr/bin/env python3
# Does tools/gale_docs.crossword pick the Telegraph's daily "Crossword / 21,0NN"
# (or "Prize Crossword") over its competition articles?
#
#     python3 tests/test_gale_telegraph_pick.py
import _path  # puts tools/ on sys.path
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
assert gale_docs.MATCHER["TGRH"] >= 9
print("ok")
