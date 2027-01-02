#!/usr/bin/env python3
# A reread may not take a clue's words out of the file: words deleted from a held clue must stand in another clue
# of the reread (drops_orphans), and a held clue's one stray quote is no sign of a cut end (reread_clean paired=False).
# 12-05 audit: times-1162 18d "A great help if you", telegraph-2197 1d "In two ways this", times-1752 6d "Saintly".
import _path  # puts tools/ on sys.path
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="reread_orphans_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import file_archive_org_puzzles as fa
from _check import detailed as check, fails


check("words that stand nowhere else are lost",
      fa.drops_orphans("A great help if you want to get game crest?", "A great help if you",
                       {"21-down": "The Alpine Club's crest?"}))
check("a clue read short, its tail nowhere",
      fa.drops_orphans("In two ways this may cool one in hot weather", "In two ways this", {"2-down": "Form of public prayer"}))
check("moved words are not lost",
      not fa.drops_orphans("Sing and put sub takes a girl on stance into it", "Sing and put substance into it",
                           {"3-down": "Hotel takes a girl on holiday"}))
check("a replaced word is a mend, not a loss",
      not fa.drops_orphans("Lace is displayed", "Late is displayed", {}))
check("a note is no loss", not fa.drops_orphans("Send 6 across (anag wick suit three.)", "Send 6 across (anag.)", {}))

# CUT_FRAGMENT (times-2042 7d): "gests conviction" is the end of 1 down's "suggests conviction", its line cut "sug-".
check("a cut word's second half and the run after it stand in the neighbour's clue",
      not fa.drops_orphans("What to do with gests conviction mistletoe at Christ", "What to do with mistletoe at Christmas",
                           {"1-down": "Broadly, it suggests conviction"}))
check("a lone fragment is no placed word",
      fa.drops_orphans("What to do with gests mistletoe", "What to do with mistletoe", {"1-down": "Broadly, it suggests conviction"}))
check("the run must follow the word there",
      fa.drops_orphans("What to do with gests lunch mistletoe", "What to do with mistletoe", {"1-down": "Broadly, it suggests conviction"}))

held = 'In Utopia, not China, creditors offer a second loan" (hidden)'
check("one stray quote does not unclean a held clue when pairing is off",
      fa.reread_clean(held, None, None, {}, paired=False) or not fa.reread_clean(held, None, None, {}, paired=True))
# times-3916 12a: the next column's DOWN heading run into the clue, its first line lost.
NEIGH = 'Does it tell when to say "Neigh "?'
check("held words that gave way to a column heading are lost", fa.drops_orphans(NEIGH, "Down Neigh?", {}))
check("a clue that opens on Down is its own words, and a word misread as one is mended",
      not fa.drops_orphans("Down in the mouth, perhps", "Down in the mouth, perhaps", {})
      and not fa.drops_orphans("Dawn in the mouth", "Down in the mouth", {})
      and not fa.drops_orphans("Dow n in the mouth", "Down in the mouth", {}))
check("a few of the held clue's words are that clue cut, another clue's are not",
      fa.cut_short(NEIGH, "Neigh?", {}) and fa.cut_short(NEIGH, "Down Neigh?", {})
      and not fa.cut_short("Bill's relations", "Virtue", {}))

check("pairing still asked by default", not fa.reread_clean('Not paired" here', None, None, {}))

# SUDOKU_TEXT: a sudoku printed beside the last down clue is no clue (ftcryptic-13031 CASTE, -13084 NEE, -12890 OWNER, -13386 MUFTI)
SUDOKUS = ["6 1 3 4 8 6 3 2 5 7 86 7 9 5 4 1 91 2 8 7 3 6 13 4 5 2 9 8", "9 5 3 2 47 8 5 37 8 4 1 49 5 6 8 62 3 5 2 7 9",
           "1 8 2 3 9 7 2 47 8 5 2 9 3 51 4 9 6 8 86 2 3 5 4 1", "2 1 75 9 64 8 93 2 7 4 57 4 8 6 9 38 6 4 1 2 92 1 5 7 3 86 3 1 9 5"]
check("a sudoku's digits are refused as a clue (blank light)", all(fa.ocr_clues.fault(t, "5", 5) for t in SUDOKUS))
check("a clue with words and figures stays", not fa.ocr_clues.fault("Chap first picked from 10 11 5 6 7 14 12 15 4", "5", 5))
check("a clue that is a number or a mark stays", not any(fa.ocr_clues.fault(t, "4", 4) for t in ("1066", "7", "...", "1 2 3", "7 5")))
check("held digits are a fault of the file", "23-down" in fa.faults({"entries": [
    {"number": 23, "direction": "down", "length": 5, "clue": {"text": SUDOKUS[0], "enumeration": "5"}}]}))
check("a clean reread corrects held digits", all(fa.corrects(t, "Social order of Hindus is the last of sets (5)") for t in SUDOKUS))
check("a sudoku's digits correct nothing", not fa.corrects("Social order", SUDOKUS[0]))

print("FAIL" if fails else "all ok")
sys.exit(1 if fails else 0)
