#!/usr/bin/env python3
# furniture_words: the issue's dateline, a running head and a solution grid's letters a reader ran onto a clue are
# cut on the readers' cached words; a clue that prints a date, "solution" or spaced letters itself keeps them.
#
#     python3 tests/test_furniture_words.py
import _path  # puts tools/ on sys.path
from pathlib import Path
from unittest import mock

import furniture_words as F
import validate_committed as V
from _check import indented as check, fails


def box(x0, y0, x1, y1, text):
    return (x0, y0, x1, y1, text)


# Nation 1966: the dateline stands alone under the column's last clue.
NATION = [[box(68, 3337, 837, 3383, "2 The glory of an April day,according"), box(53, 3453, 605, 3493, "THE NATION/June 27,1966")]]
GLORY = 'The glory of an April day, according to "Two Gentlemen from Verona. THE NATION/June 27,1966'
check("the page's own dateline and its title are cut", F.cut(GLORY, NATION, "1966-06-27")
      == 'The glory of an April day, according to "Two Gentlemen from Verona.')
check("a date that is not the puzzle's is left", F.cut(GLORY, NATION, "1966-07-04") is None)
MID = [[box(101, 3432, 882, 3481, "3 Coming to no real arrangement of"), box(95, 3523, 525, 3571, "November 17, 1956")]]
check("a dateline between a clue's lines is cut", F.cut("Coming to no real arrangement of November 17,1956 an arrangement.", MID, "1956-11-17")
      == "Coming to no real arrangement of an arrangement.")
check("a month the reader slipped on is still the month", F.cut("it! Nouember 10,1956", [[box(137, 3663, 556, 3710, "Nouember 10,1956")]], "1956-11-10") == "it!")
LINE = [[box(100, 100, 900, 140, "Stye ready to be operated on on October 1, 1975")]]
check("a date the clue's own line holds stays", F.cut("Stye ready to be operated on on October 1, 1975", LINE, "1975-10-01") is None)
check("no cached words, nothing cut", F.cut(GLORY, [], "1966-06-27") is None)
check("a clue that is only the footer stands", F.cut("England, Tuesday, November 18, 1947.", [[box(0, 0, 900, 40, "E.C.4, England, Tuesday, November 18, 1947.")]], "1947-11-18") is None)

# Running heads over the solution grid and the clue list.
FT = [[box(1885, 4846, 2082, 4874, "Solution 11,292"), box(1411, 4911, 1768, 4942, "7 Wood piles round a corner")]]
check("a solution head is cut", F.cut("A number being endlessly Solution 11,292 ambitious", FT, "2003-08-08") == "A number being endlessly ambitious")
check("a short head is cut by a longer box", F.cut("Heady stuff preceding high Solution 11 ness", [[box(1885, 4846, 2082, 4874, "Solution 11,192")]], "2003-04-11")
      == "Heady stuff preceding high ness")
check("the word solution alone is no head", F.cut("The solution is near", [[box(0, 0, 90, 20, "Solution")]], "2003-04-11") is None)
YES = [[box(913, 2160, 1154, 2178, "Yesterday'ssolution 24,902")]]
check("a yesterday's-solution head is cut", F.cut("Aim towards something on a Yesterday's solution 24,902 church?", YES, "2011-07-16") == "Aim towards something on a church?")
CW = [[box(2689, 4227, 2903, 4247, "CROSS-WORD No.")]]
check("a clue-list title is cut", F.cut("This make of motor should certainly be English. CROSS-WORD No.", CW, "1935-02-17")
      == "This make of motor should certainly be English.")
HELD = CW + [[box(0, 0, 900, 40, "motor should certainly be English. CROSS-WORD No. 5")]]
check("a head the clue's own line holds stays", F.cut("This make of motor should certainly be English. CROSS-WORD No.", HELD, "1935-02-17") is None)

# A solution grid's letters stand a column from the clue's words, on the clue's row.
GRID = [[box(1411, 4911, 1768, 4942, "Wood piles round a corner"), box(1875, 4921, 1894, 4940, "U"), box(1924, 4920, 1945, 4942, "L"),
         box(2020, 4919, 2040, 4942, "C"), box(2066, 4919, 2088, 4942, "Y")]]
check("grid letters on the clue's row are cut", F.cut("Wood piles round a corner U L C Y", GRID, "2002-01-23") == "Wood piles round a corner")
SPACED = [[box(0, 0, 500, 30, "Hearty leader heads off the"), box(520, 0, 540, 30, "B"), box(560, 0, 580, 30, "A"),
           box(600, 0, 620, 30, "O"), box(640, 0, 660, 30, "R")]]
check("letters a word's space from the clue's words stay", F.cut("Hearty leader heads off the B A O R", SPACED, "1950-01-01") is None)
ONE = [[box(0, 0, 900, 30, "A B C D F or G: play it again!")]]
check("letters a line holds together stay", F.cut("Must be A B C D F or G: play it again!", ONE, "1950-01-01") is None)
ELSEWHERE = [[box(375, 4824, 1045, 4856, "The snack that suited Barrie strangely enough to"), box(1526, 5315, 1545, 5332, "A"), box(1570, 5314, 1587, 5333, "T")]]
check("letters on another row stay", F.cut("The snack that suited Barrie strangely enough to a T", ELSEWHERE, "1964-10-04") is None)

# Capital fragments the grid prints beside the proven letters go with them; a clue's own capitals stay.
FRAG = [[box(1411, 5030, 1740, 5062, "Cromwell introduces Law- renee to university official"), box(1777, 5043, 1798, 5061, "E"),
         box(1818, 5042, 1843, 5060, "B"), box(1900, 5041, 2107, 5062, "NENPC")]]
check("a capital fragment in a box of its own beside the letters is cut", F.cut("Cromwell introduces Law- E B NENPC renee to university official",
      FRAG, "2004-01-01") == "Cromwell introduces Lawrenee to university official")
check("a fragment with no letters proved is left", F.cut("Cromwell introduces Law- NENPC renee to university official", FRAG, "2004-01-01") is None)
BBC = [[box(1411, 5030, 1740, 5062, "Cromwell introduces the BBC to university official"), box(1777, 5043, 1798, 5061, "E"),
        box(1818, 5042, 1843, 5060, "B"), box(1900, 5041, 2107, 5062, "NENPC")]]
check("a capital word of the clue's own line stays", F.cut("Cromwell introduces the E B BBC to university official", BBC, "2004-01-01")
      == "Cromwell introduces the BBC to university official")
LONE = [[box(1411, 5030, 1740, 5062, "A version of maths it requires special"), box(1777, 5043, 1798, 5061, "S"),
         box(1818, 5042, 1843, 5060, "V"), box(1780, 5090, 1800, 5110, "S")]]
check("a lone capital stacked over the letters is cut", F.cut("A version of maths it S V requires special S treatment", LONE, "2004-01-01")
      == "A version of maths it requires special treatment")
check("a dash between two cuts goes with them", F.cut("Couturier has need of rings I manufactured R S — FORME",
      [[box(1411, 5030, 1740, 5062, "Couturier has need of rings I manufactured"), box(1777, 5043, 1798, 5061, "R"),
        box(1818, 5042, 1843, 5060, "S"), box(1900, 5041, 2107, 5062, "FORME")]], "2004-01-01") == "Couturier has need of rings I manufactured")

# A cut inside a word the print broke over a line end makes it whole again.
check("a word the head broke is joined across its hyphen", F.cut("French community that set- Solution 11,539 tles in the outskirts of Leeds",
      [[box(1885, 4846, 2082, 4874, "Solution 11,539")]], "2004-03-12") == "French community that settles in the outskirts of Leeds")
check("a lower-case a is the article, not a cell's letter", F.cut("Mechanical device obtained at a s ance",
      [[box(375, 4824, 1045, 4856, "Mechanical device obtained at"), box(1526, 5315, 1545, 5332, "a"), box(1570, 5314, 1587, 5333, "s")]], "1964-10-04") is None)

# What validate_committed measures a correction against: the run shapes this module knows, nothing else.
check("stripped drops a head, a date and capital letters", F.stripped("Hero who fell sick, Solution 11,534 pains all U L C Y around June 7, 1944")
      == "Hero who fell sick, pains all around")
check("stripped keeps spaced words and lower-case letters", F.stripped("Mechanical device at a s ance") == "Mechanical device at a s ance")
check("a furniture correction is no reworded clue", V.ocr_misread_edits("Wood piles round a corner U L C Y", "Wood piles round a corner") == 0)
check("another rewording still counts", V.ocr_misread_edits("Wood piles round a corner U L C Y", "Wood piles round a cornet") == 1)

# Two cuts in one clue (independent-6982 7-down): the hint leaves between them move by both cuts before them, and a
# cut that would change what the annotation quotes is refused, the clue left as filed.
import count_leak
import label_words

STRAY = "Hanging due to setback A U of one pardon, refusals B A being ignored"
CLEAN = "Hanging due to setback of one pardon, refusals being ignored"
check("two cuts shift what stands after them by both", count_leak.offsets_cuts(STRAY, CLEAN)[STRAY.index("pardon")] == CLEAN.index("pardon")
      and count_leak.offsets_cuts(STRAY, CLEAN)[STRAY.index("being")] == CLEAN.index("being")
      and count_leak.offsets_cuts(STRAY, CLEAN)[STRAY.index("one")] == CLEAN.index("one"))
check("one cut is mapped as it was", count_leak.offsets_cuts("Down Standing by", "Standing by")[5] == 0)


def leaf(text, words, **more):
    return {"words": words, "at": text.index(words), **more}


def drape(text):
    return {"number": 7, "direction": "down", "clue": {"text": text, "enumeration": "5"}, "solution": "DRAPE",
            "annotation": {"definitions": [{"text": "Hanging", "at": 0}], "wordplay": {"op": "deletion", "parts": [
                {"op": "charade", "parts": [leaf(text, "one"), leaf(text, "pardon")]}, leaf(text, "refusals", gives="NONO")],
                "indicators": [{"text": "being ignored", "at": text.index("being ignored")}]}}}


cut_entry = label_words.recut(drape(STRAY), CLEAN)
leaves = cut_entry["annotation"]["wordplay"]["parts"]
check("a two-cut clue keeps every leaf's words where they stand now",
      cut_entry["clue"]["text"] == CLEAN and leaves[0]["parts"][0] == {"words": "one", "at": CLEAN.index("one")}
      and leaves[0]["parts"][1] == {"words": "pardon", "at": CLEAN.index("pardon")}
      and leaves[1]["words"] == "refusals" and leaves[1]["at"] == CLEAN.index("refusals")
      and cut_entry["annotation"]["wordplay"]["indicators"][0]["at"] == CLEAN.index("being ignored"))
over = drape(STRAY)
over["annotation"]["wordplay"]["parts"][1]["words"] = "refusals B A"
check("a leaf whose words the cut would change refuses the mend", label_words.recut(over, CLEAN) is None)
puzzle = {"date": "2009-11-04", "entries": [drape(STRAY), over]}
out = label_words.swapped(puzzle, puzzle["entries"], 1, CLEAN)
check("a refused cut leaves the entry as filed", out is None)
refused = []
touch = drape(STRAY)
touch["annotation"]["definitions"] = [{"text": "setback A U of", "at": STRAY.index("setback")}]
check("mended reports the refused light and keeps its clue", F.mended({"date": "2009-11-04", "entries": [touch]},
      [[box(1000, 100, 1100, 120, "A"), box(1150, 100, 1170, 120, "U"), box(10, 100, 900, 125, "Hanging due to setback of one pardon, refusals being ignored")]],
      refused)["entries"][0]["clue"]["text"] == STRAY and refused == [0])

# A puzzle: the cut moves the hint offsets, other clues stay, the same object comes back when nothing is cut.
entry = {"number": 4, "direction": "down", "clue": {"text": "A number being endlessly Solution 11,292 ambitious", "enumeration": "7"},
         "annotation": {"definitions": [{"text": "ambitious", "at": 41}]}}
other = {"number": 5, "direction": "down", "clue": {"text": "Plain clue", "enumeration": "5"}}
puzzle = {"date": "2003-08-08", "entries": [entry, other]}
out = F.mended(puzzle, FT)
check("mended cuts the clue", out["entries"][0]["clue"]["text"] == "A number being endlessly ambitious")
check("mended moves the hint offset", out["entries"][0]["annotation"]["definitions"][0]["at"] == 25)
check("mended leaves the other clue", out["entries"][1] is other)
check("mended returns the puzzle when nothing is cut", F.mended({"date": "2003-08-08", "entries": [other]}, FT) is not None
      and F.mended(puzzle, []) is puzzle)

# The scan filer's read puts it to work on what it read.
import file_archive_org_puzzles as fa


def filed(puzzle, windows):
    """The puzzle read_puzzle files where the page's read gave `puzzle` and the readers' cached words are `windows`."""
    with mock.patch.object(fa, "_read_puzzle", lambda *a, **k: ({"number": 1}, puzzle)), \
            mock.patch.object(fa.heading_words, "readings", lambda *a, **k: windows):
        return fa.read_puzzle(Path("GaleTimes1994UKEnglish/1994-12-28"), {}, {"number": 1, "leaf": 1}, {})[1]


check("read_puzzle cuts the furniture from the puzzle it read",
      [e["clue"]["text"] for e in filed(puzzle, FT)["entries"]] == ["A number being endlessly ambitious", "Plain clue"])
raise SystemExit(1 if fails else 0)
