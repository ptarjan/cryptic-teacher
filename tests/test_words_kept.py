#!/usr/bin/env python3
# Is a shorter reread of a held clue refused when both cached readers print the words it dropped in the clue's own lines?
#
#     python3 tests/test_words_kept.py
#
# ftcryptic-8057 9-down printed "Open the door on a French Watergate (6)"; a reread filed "Open the door of Watergate" over it, though
# both readers (ch, en5) print "on a French" in the clue's line. Most rereads that drop words are right (a neighbour clue's words or a
# speck the readers do not print in the clue's lines): words_kept (WORDS_KEPT) refuses only the first kind, whatever the paper.
import _path  # puts tools/ on sys.path
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="words_kept_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import file_archive_org_puzzles as fa

fails = 0
def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


W8057 = ("Open the door on a French Watergate", "Open the door of Watergate")
check("words dropped and swapped are the dropped ones", fa.words_dropped(*W8057) == ["on", "a", "french"], fa.words_dropped(*W8057))
check("a word taken from the middle", fa.words_dropped("Slipshod editing made light of", "Slipshod editing light of") == ["made"])
check("a lone letter word", fa.words_dropped("Dislike having to declare I introduced boy", "Dislike having to declare introduced boy") == ["i"])
check("a clue not shorter drops none", fa.words_dropped("Share out article", "Share out the article") == [])
check("a blank reread drops none", fa.words_dropped("Share out article", "") == [])
check("a word respaced is no word dropped", fa.words_dropped("Exam on book work today", "Exam on bookwork") == ["today"])
check("a word split is no word dropped", fa.words_dropped("Soothing hydro gen", "Soothing hydrogen") == [])
check("a word a letter off is no word dropped", fa.words_dropped("Open the Frencb door", "Open the French") == ["door"])
check("a misread word is kept, the others dropped", fa.words_dropped("Open Frencb the door", "Open French door") == ["the"], fa.words_dropped("Open Frencb the door", "Open French door"))

both = [["open", "the", "door", "on", "a", "french", "watergate", "6"], ["open", "the", "door", "on", "a", "french", "watergate", "6"]]
check("both readers print the dropped words: kept", fa.words_printed(*W8057, both))
check("one reader does not hold the clue's lines: reread stands", not fa.words_printed(*W8057, [both[0], None]))
check("one reader prints no 'french': reread stands", not fa.words_printed(*W8057, [both[0], ["open", "the", "door", "on", "a", "watergate", "6"]]))
check("a lone reader's span is no two readers", not fa.words_printed(*W8057, [both[0]]))
check("a word a letter off counts as printed", fa.words_printed(*W8057, [both[0], ["open", "the", "door", "on", "a", "frencb", "watergate", "6"]]))
check("a dropped word run into its neighbour counts as printed",
      fa.words_printed("Share out article left by chance", "Share out article chance",
                       [["share", "article", "left", "by", "chance", "5"], ["share", "articleleft", "by", "chance", "5"]]))
check("a word the reread keeps once is not printed for the one it dropped",
      not fa.words_printed("Eve lost at tennis the combination the", "Eve lost at tennis combination the",
                           [["eve", "lost", "at", "tennis", "combination", "the"]] * 2))
check("a stray word the readers do not print in the clue's lines: reread stands",
      not fa.words_printed("Satan is the whole head the part", "Satan is the whole the part",
                           [["satan", "is", "the", "whole", "the", "part"]] * 2))

# words_kept: the readers named by READ_KEY (only for the page the held file's number says), no cached readers keep nothing
held = {"text": W8057[0], "enumeration": "6"}
now = {"text": W8057[1], "enumeration": "6"}
saved = fa.readers_of, fa.clue_spans
try:
    fa.readers_of = lambda key: [[("w",)], [("w",)]]
    fa.clue_spans = lambda readers, number, head: both
    check("kept with the page's key", fa.words_kept(held, now, 9, 8057, key="1993-01-22_1620_8057"))
    check("the key of another puzzle keeps nothing", not fa.words_kept(held, now, 9, 8057, key="1993-01-22_1620_8058"))
    check("no key keeps nothing", not fa.words_kept(held, now, 9, 8057))
    fa.READ_KEY.set("1993-01-22_1620_8057")
    check("READ_KEY is the key", fa.words_kept(held, now, 9, 8057))
    check("a reread not shorter is not kept", not fa.words_kept(now, held, 9, 8057))
    fa.readers_of = lambda key: [[], []]
    fa.clue_spans = lambda readers, number, head: [None, None]
    check("no cached page keeps nothing", not fa.words_kept(held, now, 9, 8057))
finally:
    fa.readers_of, fa.clue_spans = saved

print("FAIL" if fails else "all ok")
sys.exit(1 if fails else 0)
