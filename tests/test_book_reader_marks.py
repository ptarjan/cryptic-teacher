#!/usr/bin/env python3
# What a book's scan does to a clue page's counts, numbers, headings and columns, and what
# tools/parse_penguin_book.py puts back only where the page itself leaves one reading.
#
#     python3 tests/test_book_reader_marks.py
#
# Fixtures are synthetic, written in the layouts rather than copied from scans.
import _path  # puts tools/ on sys.path
import book_text
import grid_verdict
import light_spec
import parse_penguin_book as ppb
from _check import silent_noted_got_want as check, fails as failed


def clue(count, number=None, text="some words"):
    return {"number": number, "clue": text, "enumeration": count}


def counts(clues):
    return [c["enumeration"] for c in clues]


# Counts broken over a line, or with a comma read as another mark.
check("broken after its mark", ppb.mend_marks("ill at Ascot (4—\n5).\nNext"), "ill at Ascot (4—5).\nNext")
check("two counts are two", ppb.mend_marks("fine (8\n5) more"), "fine (8\n5) more")
check("slash", ppb.mend_marks("dealt with separately (9/4)"), "dealt with separately (9,4)")
check("quote", ppb.mend_marks("dispersing files (4’ 1-4)"), "dispersing files (4,1-4)")
check("a quote that is a figure's damage", ppb.mend_marks("necessity (2,45'5)"), "necessity (2,45'5)")
check("Cyrillic look-alikes", ppb.mend_marks("\u0433\u0435\u0441\u043e\u0433\u0434 attempt (3)"), "record attempt (3)")
check("a Cyrillic word of other letters", ppb.mend_marks("\u043c\u0438\u0440 (3)"), "\u043c\u0438\u0440 (3)")
check("letter after a count", ppb.restore_count("brute to disprove (5) é"), "brute to disprove (5)")

check("letters and a rule after a count", ppb.restore_count("24 Weed found in bed (5) Al |"), "24 Weed found in bed (5)")
check("words after a count", ppb.restore_count("Weed (5) in bed |"), "Weed (5) in bed |")
check("a bar at a figure is 1", ppb.mend_marks("about |00 parts (9)"), "about 100 parts (9)")
check("a bar at a comma is I", ppb.mend_marks("Patricia and |, after (6)"), "Patricia and I, after (6)")
check("a rule before a number", ppb.mend_marks("| 12 Retired sailor (5)"), "| 12 Retired sailor (5)")
stats = ppb._clue_stats([clue("5", "1"), clue(None, "8", "See 21"), clue(None, "9", "Lost its count")])
check("a cross-reference has lost no count", stats["enumerated"], 2)

# Numbers and cross-references.
check("rule after a number", ppb.mend_marks("25 ~=—see 17dn"), "25 see 17dn")
check("a blank is the clue's", ppb.mend_marks("21 ----- Khan (5)"), "21 ----- Khan (5)")
check("a rule on the next line is not the number's", ppb.mend_marks("66\n=\now"), "66\n=\now")
check("l before a direction", ppb.mend_marks("17, lac, 25ac Persons (3,4)"), "17, 1ac, 25ac Persons (3,4)")
check("a label's number spaced", ppb.mend_marks("5, 20dn, 1 7ac, 23ac King (7,2)"), "5, 20dn, 17ac, 23ac King (7,2)")
check("a label's l", ppb.mend_marks("5, 2dn, I 2ac, 2lac Disclose (3,3)"), "5, 2dn, 12ac, 21ac Disclose (3,3)")
check("see l", ppb.mend_marks("9 Seel2\n8 See2l"), "9 See 12\n8 See 21")

# Counts whose marks are gone: put back when the opposite light says so, else left.
across = [clue("7"), clue("23,3"), clue("5"), clue("8"), clue("7")]
down = [clue("5"), clue("5")]
check("joined figures", (book_text.joined_counts(across, down), counts(across)), (1, ["7", "2,3,3", "5", "8", "7"]))
across = [clue("7"), clue("23,3"), clue("5"), clue(None), clue("7")]
check("no light to answer it", (book_text.joined_counts(across, down), counts(across)[1]), (0, "23,3"))
across = [clue("7"), clue("23,3"), clue("5"), clue("9"), clue("7")]
check("the opposite light differs", (book_text.joined_counts(across, down), counts(across)[1]), (0, "23,3"))
across = [clue("7"), clue("3-23"), clue("5"), clue("8"), clue("7")]
check("the count's own mark", (book_text.joined_counts(across, down), counts(across)[1]), (1, "3-2-3"))

# Down heading lost: the one cut that makes a grid's lists, and none when two do.
lens = [6, 8, 7, 5, 9, 5, 7, 8, 6] + [7, 7, 4, 4, 9, 9, 5, 5, 11]
check("cut by shape", ppb.cut_by_shape([clue(str(n)) for n in lens]), 9)
check("two cuts are none", ppb.cut_by_shape([clue("7")] * 20), None)
check("a count missing is none", ppb.cut_by_shape([clue(str(n)) for n in lens[:-1]] + [clue(None)]), None)

# Across heading lost over a whole list.
page = ["The Daily", "cross", "Fluke blue and red (4)"] + [f"Another good clue here ({n})" for n in range(3, 11)]
check("across lost", ppb.lost_across([*page, "Down", "More words (5)"]), 2)
check("a flat list is no pair", ppb.lost_across(page), None)

# Two columns read across the page.
leaf = "\n".join(["17", "ACROSS DOWN", "1 Keeps coppers supplied (9) 2 Get better soldiers to give",
                  "9 Detail to make a mite miserable (7) protection (7)", "10 Article about foreign 3 Source of cash (7)",
                  "nobility (7) 4 Daring (4-4)"])
check("columns parted", ppb.part_columns(leaf).split("\n"),
      ["17", "ACROSS", "1 Keeps coppers supplied (9)", "9 Detail to make a mite miserable (7)", "10 Article about foreign",
       "nobility (7)", "DOWN", "2 Get better soldiers to give", "protection (7)", "3 Source of cash (7)", "4 Daring (4-4)"])
doubt = leaf.replace("9 Detail to make a mite miserable (7) protection (7)", "9 Detail to make a mite protection (7)")
check("a line that parts two ways leaves the page", ppb.part_columns(doubt), doubt)

# The page's noise at a list's end, and a clue there that only lost its count.
across, down = [clue("7"), clue("5"), clue("7"), clue(None, text="aes |")], [clue("5"), clue("5")]
ppb.drop_page_scrap(across, down)
check("scrap dropped", len(across), 3)
across = [clue("7"), clue("5"), clue(None, text="Paul")]
ppb.drop_page_scrap(across, down)
check("a light it needs stays", len(across), 3)
across = [clue("7", "1"), clue("4,2,7", "5,8"), clue("9", "10"), clue("5", "12"), clue("7", "13")]
check("a linked clue's lights", ppb._light_lengths(across), [7, None, None, 9, 5, 7])
check("no place for one among unnumbered clues", ppb._light_lengths([clue("4,2,7", "5,8"), clue("9"), clue("5", "12")]),
      [None, 9, 5])
across = [clue("7", "1"), clue("4,2,7", "5,8"), clue("5", "10"), clue("7", "13")]
down = [clue("5"), clue("5"), clue(None, text="eo 20 Aire One")]
ppb.drop_page_scrap(across, down)
check("scrap dropped beside a linked clue in the other list", len(down), 2)
across, down = [clue("5"), clue("5")], [clue("4,4", "1,3"), clue("5"), clue("5"), clue(None, text="Paul")]
ppb.drop_page_scrap(across, down)
check("a linked clue in its own list excuses nothing", len(down), 4)

# Marks inside a clue's words.
check("backslash", book_text.mended("A\\little girl went home", "5"), "A little girl went home")
check("bar", book_text.mended("Am|led to the river", "5"), "Am I led to the river")
check("a clue's number last is no exclamation mark", book_text.mended("Colour like 7 and 1", "5"), "Colour like 7 and 1")
check("a cross-reference to 1", book_text.mended("See 1", None), "See 1")

# A count of two lights apart, and a first word that opens with l.
check("lights apart", ppb.mend_marks("Twins (8 and 8)\nRun (3,6 and 5,4)"), "Twins (8,8)\nRun (3,6,5,4)")
clues = [ppb.parse_clue_chunk(c) for c in ("8 Gaullist smart about artist (6)", "9 7 skin turns up, though tired (8)",
                                            "10 Overture, for example (6)")]
check("a clue opening with another's number", [(c["number"], c["clue"]) for c in ppb.number_before_number(clues)][1],
      ("9", "7 skin turns up, though tired"))
clues[1] = ppb.parse_clue_chunk("7 5 men and a boy (8)")
check("two numbers out of turn", ppb.number_before_number(clues)[1]["clue"], "7 5 men and a boy")
check("two answers to one clue", ppb.mend_marks("Jesse of US (5 or 7).\nBuy 5 or 7"), "Jesse of US (5,7).\nBuy 5 or 7")
check("a count's 'and' in the words", ppb.mend_marks("Five (8 and 8) more"), "Five (8 and 8) more")
check("little", light_spec.LEADING_LABEL_RE.sub("", "little to eat"), "little to eat")

# The clue numbers scanned as a column of their own above the lists.
lists = ["ACROSS", "Keeps coppers supplied (9)", "Article about foreign", "nobility (7)", "DOWN", "Get better soldiers (7)", "See 1"]
numbered = ["ACROSS", "1 Keeps coppers supplied (9)", "9,24 Article about foreign nobility (7)", "DOWN",
            "2 Get better soldiers (7)", "3 See 1"]
check("number column", [ln for ln in ppb.place_number_column(["1", "9", ",24", "2", "3", *lists]) if ln], numbered)
check("page number over it", [ln for ln in ppb.place_number_column(["57", "1", "9", ",24", "2", "3", *lists]) if ln],
      numbered)
short = ["1", "9", "2", *lists]
check("a column short of a label leaves the page", ppb.place_number_column(short), short)

# What a scan makes of the Down heading is no part of the clue under it.
check("a heading's scraps", ppb.is_page_scrap("i be oecleu al ee RS Si aes"), True)
check("a clue's words", ppb.is_page_scrap("papers from the oecleu"), False)
check("a list's scraps", ppb.segment_clues(["29 Servant to be there (9)", "i be oecleu al ee", "2 Engineer's turn (6)"]),
      ["29 Servant to be there (9)", "2 Engineer's turn (6)"])

# A word diamond, 9x9: seven lights each way and no other shape.
diamond = [(None, n) for n in (3, 5, 7, 9, 7, 5, 3)]
check("word diamond", grid_verdict.screen_spec(diamond, diamond, 9), [])
check("a diamond short of a light", bool(grid_verdict.screen_spec(diamond, diamond[1:], 9)), True)
check("a diamond is no 15x15", bool(grid_verdict.screen_spec(diamond, diamond)), True)
raise SystemExit(1 if failed else 0)
