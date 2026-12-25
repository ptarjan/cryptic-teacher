#!/usr/bin/env python3
# HELD_WHOLE: the checks that held clean pages unfiled, each by its owner (not run by the author: pure functions on made-up data).
#
#     python3 tests/test_held_whole.py
#
# - ocr_clues.suspect: a repeated word asPrinted keeps stands; a lone letter does not, whatever the readers print.
# - crop_window.clipped_edge: a clear gutter from the window's own right edge is no clip; ink past the edge, then a gutter, is.
# - fa.linked_by_count / count_faults: a count that cuts into the leader and the "See N" lights at it is a linked answer (the leader's own
#   words may name the partners); a count that fits no lights is not.
# - fa.cut_rejudged: a cut light the unfiled copy replaced is judged again by the cached readers; no key, no change.
# - ocr_clues.unspecked: a lone underscore between words goes, a printed blank (a run) stays.
import _path  # puts tools/ on sys.path
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="held_whole_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.join(ROOT, "tools"))

import crop_window
import file_archive_org_puzzles as fa
import numpy as np
import ocr_clues
from PIL import Image

fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


# suspect: repeated word asPrinted keeps; lone letter stays flagged
pun = "Island where Persian king invested Persian capital"
check("repeat flagged unprinted", [w for _, w in ocr_clues.suspect(pun)] == ["an earlier word repeated inside the clue"], ocr_clues.suspect(pun))
check("repeat stands when asPrinted keeps it", ocr_clues.suspect(pun, printed=["Persian"]) == [], ocr_clues.suspect(pun, printed=["Persian"]))
# a word doubled: the same, unless the word is one asPrinted may keep for its spelling alone, or stands a third time
for clue, word in (("Could he eat a dozen dozen oysters?", "dozen"), ("Alter alter", "alter"),
                   ("Regular standard not all all there", "all"), ("It is finished with you you may need it", "you")):
    check(f"doubled {word!r} flagged unprinted", ocr_clues.suspect(clue) == [(word, "a word doubled")], ocr_clues.suspect(clue))
    check(f"doubled {word!r} stands when asPrinted keeps it", ocr_clues.suspect(clue, printed=[word]) == [], ocr_clues.suspect(clue, printed=[word]))
    check(f"doubled {word!r} stays flagged when asPrinted keeps another", ocr_clues.suspect(clue, printed=["oysters?"]) != [])
spelt = "Follow the ignis ignis over the marsh"
twice = [spelt, "Follow the ignis over the marsh"]
check("two readings hold the spelling of an unlisted word", "ignis" in ocr_clues.printed_alike(spelt, twice), ocr_clues.printed_alike(spelt, twice))
check("... which does not vouch it doubled", ocr_clues.suspect(spelt, printed=["ignis"]) == [("ignis", "a word doubled")],
      ocr_clues.suspect(spelt, printed=["ignis"]))
check("... nor a capitalised one kept for an earlier repeat", ocr_clues.suspect("Persian Persian king invested Persian capital", printed=["Persian"])
      == [("Persian", "a word doubled")], ocr_clues.suspect("Persian Persian king invested Persian capital", printed=["Persian"]))
check("a small word the clue holds elsewhere too stands doubled", ocr_clues.suspect("Make for for those at sea for once", printed=["for"]) == [])
lone = "freed f not at a seance"
check("lone letter stays flagged though printed", ocr_clues.suspect(lone, printed=["f"]) != [], ocr_clues.suspect(lone, printed=["f"]))

# clipped_edge: white page, words ending at the window's right edge
x0, top, x1, bottom = 100, 100, 400, 400
words = [(150, top + 30 * k, x1, top + 30 * k + 20, f"{k + 1} Clue") for k in range(crop_window.CUT + 1)]
page = np.full((600, 1000), 255, dtype=np.uint8)
check("gutter at the window's own edge is no clip", crop_window.clipped_edge(Image.fromarray(page), words, (x0, top, x1, bottom)) is None)
page[:, x1:x1 + 4] = 0  # ink runs on past the edge, the gutter after it
got = crop_window.clipped_edge(Image.fromarray(page), words, (x0, top, x1, bottom))
check("ink past the edge then a gutter is a clip", got is not None and got > x1, got)


# linked_by_count
def entry(n, d, length, text, enum=None, **more):
    clue = {"text": text}
    if enum:
        clue["enumeration"] = enum
    return {"number": n, "direction": d, "position": {"x": 0, "y": 0}, "length": length, "clue": clue, **more}


def puzzle(lead_text, enum="4,3"):
    return {"id": "x-1", "number": 1, "entries": [entry(1, "across", 4, lead_text, enum), entry(2, "down", 3, "See 1"),
                                                  entry(3, "down", 5, "Another clue", "5")]}


p = puzzle("Something old")
check("count fault before the link", "1-across" in fa.count_faults(p), fa.count_faults(p))
q, linked = fa.linked_by_count(p)
check("linked by count", linked == ["1-across"] and q["entries"][0].get("group") == ["1-across", "2-down"], (linked, q["entries"][0].get("group")))
check("no count fault once linked", not fa.count_faults(q), fa.count_faults(q))
check("the reading itself is not changed", "group" not in p["entries"][0])
q2, linked2 = fa.linked_by_count(puzzle("and 2 down. Something old"))
check("a leader naming its partner is linked by its count", linked2 == ["1-across"], linked2)
q3, linked3 = fa.linked_by_count(puzzle("Something old", "4,5"))
check("a count that cuts into no lights links nothing", linked3 == [], linked3)
q4, linked4 = fa.linked_by_count(puzzle("Something old", "4;3"))
check("a semicolon the cells call a comma is linked", linked4 == ["1-across"] and q4["entries"][0]["clue"]["enumeration"] == "4,3", (linked4, q4["entries"][0]["clue"]))

# cut_rejudged
v = {"cutClues": ["3-across", "5-down"], "cutKey": "1999-01-01_1"}
check("cut verdict unchanged where nothing was replaced", fa.cut_rejudged(v, {"entries": []}, set()) == ["3-across", "5-down"])
check("cut verdict unchanged with no cutKey", fa.cut_rejudged({"cutClues": ["3-across"]}, {"entries": []}, {"3-across"}) == ["3-across"])
check("cut verdict unchanged where the archive text flagged", fa.cut_rejudged({**v, "nationCheck": "flagged 3-across"}, {"entries": []}, {"3-across"}) == ["3-across", "5-down"])
check("a replaced light with no cached readers is no longer cut; the other stays",
      fa.cut_rejudged(v, {"entries": [entry(3, "across", 4, "A whole clue", "4")]}, {"3-across"}) == ["5-down"], fa.cut_rejudged(v, {"entries": []}, {"3-across"}))

# unspecked
check("underscore between words goes", ocr_clues.unspecked("Offal_ which is pooled") == "Offal which is pooled")
check("underscore before a word goes", ocr_clues.unspecked("Cyclist going round the _bend?") == "Cyclist going round the bend?")
check("a printed blank stays", ocr_clues.unspecked("Freedom and _____") == "Freedom and _____")

# TIMES_SIGN: a lone x between two figures is the multiplication sign; between words or beside one figure it stays a stray letter
check("x between figures is no stray letter", ocr_clues.suspect("Vision of 500 x 500 sheets") == [], ocr_clues.suspect("Vision of 500 x 500 sheets"))
check("x between figures with a pound sign", ocr_clues.suspect("Pay 3 x \u00a35 for the lot") == [], ocr_clues.suspect("Pay 3 x \u00a35 for the lot"))
check("x between words stays flagged", ocr_clues.suspect("Vision of five x pieces") != [], ocr_clues.suspect("Vision of five x pieces"))
check("x after a figure only stays flagged", ocr_clues.suspect("Vision of 500 x pieces") != [], ocr_clues.suspect("Vision of 500 x pieces"))

# CUT_AGREED: a reader's longest line misread the clue's tail; its other window and the other reader print it alike
def seen_line(who, words, gone, k, at=17):
    return (words.split(), [False] * len(words.split()), words.split(), False, gone, k, at, who, (0, 0, 9, 9))


long0 = seen_line(0, "an abundance of food is lictie mor", "is", 4)
long1 = seen_line(1, "an abundance of food is littie more", "is", 4)
good0 = seen_line(0, "an abundance of food is little more", "is", 4)
good1 = seen_line(1, "an abundance of food is little more", "is", 4)
got = fa._cut_agreed([long0, long1], [[long0, good0], [long1, good1]])
check("the tail two readers print alike stands over each longest line", [s[0][4:] for s in got] == [["is", "little", "more"]] * 2, got)
got = fa._cut_agreed([long0, long1], [[long0], [long1]])
check("no two readers alike: each reader keeps its longest line", got == [long0, long1], got)
got = fa._cut_agreed([long0], [[long0, good0]])
check("one reader alone is no agreement", got == [long0], got)

# CUT_SWAP: one clue word where the line has one other word is that word spliced in; a clue word with no line word is no swap
check("one clue word for one line word pairs", fa._swapped({1: 1, 2: 2}, 3, 3) == ({0: 0, 1: 1, 2: 2}, {0}), fa._swapped({1: 1, 2: 2}, 3, 3))
check("a clue word with no line word opposite is no swap", fa._swapped({0: 1, 1: 2}, 3, 2) == (None, set()), fa._swapped({0: 1, 1: 2}, 3, 2))
check("two clue words for one line word is no swap", fa._swapped({2: 2}, 3, 3) == (None, set()), fa._swapped({2: 2}, 3, 3))

# CUT_EDGE_SETTLED: a line a window's edge cut is settled by the same line another window holds with room after it
cut_line = (["a", "b", "c"], [False] * 3, ["a", "b", "c"], True, None, 1, 2, 0, (10, 20, 90, 40))
room = (["a", "b", "c"], [False] * 3, ["a", "b", "c"], False, None, 1, 2, 1, (12, 22, 90, 40))
check("another window with room after the word settles the line", fa._end_settled([cut_line], [cut_line[:5] + (cut_line[8],)] and [(room[0], room[1], room[2], room[3], room[8])]))
check("no window with room leaves it unsettled", not fa._end_settled([cut_line], [(cut_line[0], cut_line[1], cut_line[2], True, cut_line[8])]))
check("another window with another last word leaves it unsettled", not fa._end_settled([cut_line], [(["a", "b", "d"], [False] * 3, ["a", "b", "d"], False, room[8])]))

# CUT_LISTED: a mended clue holds only words the clue checks' word list has, or two engines print alike
rap0 = (["fix", "ir", "all"], [False] * 3, ["fix", "ir", "all"], False, None, 3, 7, 0, (0, 0, 9, 9))
rap1 = (["fix", "ir", "all"], [False] * 3, ["fix", "ir", "all"], False, None, 3, 7, 1, (0, 0, 9, 9))
tess = (["fix", "ir", "all"], [False] * 3, ["fix", "ir", "all"], False, None, 3, 7, 2, (0, 0, 9, 9))
check("a listed word and a capital pass", fa._words_listed("Make pert eyes to fix it, Bob", [rap0, rap1]))
check("a word no list holds, printed by one engine, fails", not fa._words_listed("Make pert eyes to fix ir all", [rap0, rap1]))
check("a word two engines print alike passes", fa._words_listed("Make pert eyes to fix ir all", [rap0, tess]))
check("a hyphenated word's parts are each judged", fa._words_listed("A well-made thing", [rap0]) and not fa._words_listed("A well-mxde thing", [rap0]))

# CUT_LATER: a mend at one line's end holds only where each later line of the clue is settled and its words stand in the clue
clue = ["in", "parliament", "it", "might", "come", "from", "an", "opposition", "member", "governments", "supporter"]
check("a later line's words stand in the clue in order", fa._in_clue(["an", "opposition", "member"], clue, 0) == 9)
check("a later line with a word the clue lacks is not held by it", fa._in_clue(["an", "opposition", "member", "or", "gov"], clue, 0) is None)
check("a word broken at the line's end is the clue word's start, the next line's first the end", fa._in_clue(["an", "opposition", "member", "gov"], clue, 0) == 10
      and fa._in_clue(["ernment", "supporter"], ["government", "supporter"], 1) == 2)
first = (3358, 3766, 3811, 3794, "25 In Parliament it might come from")
rest = [(3390, 3784, 3811, 3814, "an Opposition member or gov-"), (3390, 3806, 3662, 3828, "ernment supporter (7)")]
win = [(4019, [first, *rest])]
check("two readers alike print the later lines: settled where the clue holds them",
      fa._later_settled([win, win], 25, (3358, 3766, 3811, 3794), "In Parliament it might come from an Opposition member or government supporter"))
check("the clue missing a word a later line holds is not settled",
      not fa._later_settled([win, win], 25, (3358, 3766, 3811, 3794), "In Parliament it might come from an Opposition member governments supporter"))
check("one reader's later lines are not two readers alike",
      not fa._later_settled([win, []], 25, (3358, 3766, 3811, 3794), "In Parliament it might come from an Opposition member or government supporter"))
check("a window that cut the first line and shows no later line settles nothing", not fa._later_settled([[(4019, [first])]] * 2, 25, (3358, 3766, 3811, 3794), "In Parliament it might come from"))

# whole_now refuses a file not this tool's
check("whole_now refuses another tool's file", fa.whole_now({"entries": [entry(1, "across", 4, "Something old", "4")], "source": {"acquiredBy": "x"}}, "a_1") is False)

# whole/suspect fixtures for the owner tests
def _page(texts):
    return {"id": "x-9", "number": 9, "source": {"acquiredBy": fa.TOOL}, "dimensions": {"cols": 15, "rows": 15},
            "entries": [{**entry(i + 1, "across", 4, t, "4"), "position": {"x": 0, "y": 2 * i}} for i, t in enumerate(texts)]}


whole_p = _page(["Large bird to study and measure up", "Fixed allowance in proportion", "Take in expert to a very important meeting"])
suspect_p = _page(["Large bird to study and measure up", "Fixed allowance in proportion", "Take in expert to a very impor tantx gqzx meeting"])

# 12-18: one owner of "is this page whole" (filing_whole), the read's steps replayed on the page's last reading (reading_whole)
check("words_run: a clue cut at a line's end is a run of the whole one",
      fa.words_run("Forces one's attentions assembly of doubters", "Forces one's attentions on an assembly of doubters"))
check("words_run: the whole clue holds the cut one either way round",
      fa.words_run("Forces one's attentions on an assembly of doubters", "Forces one's attentions assembly of doubters"))
check("words_run: another clue is none", not fa.words_run("Large bird sure up", "Fixed allowance in proportion"))
check("words_run: the same words in another order are none", not fa.words_run("bird large sure", "Large bird sure"))
check("filing_whole: a cut verdict holds a clean puzzle", not fa.filing_whole(whole_p, {"cutClues": ["1-across"]}))
check("filing_whole: a clipped verdict holds it", not fa.filing_whole(whole_p, {"clipped": 1062}))
check("filing_whole: a clean puzzle, no verdict flags, files", fa.filing_whole(whole_p, {}))
check("filing_whole: a suspect clue holds it", not fa.filing_whole(suspect_p, {}))
copy = {**whole_p, "source": {"acquiredBy": fa.TOOL}}
check("whole_now: no reading, the copy's own text", fa.whole_now(copy, "a_1") is True)
check("whole_now: the reading the read refused is not called whole for its copy", fa.whole_now(copy, "a_1", {**suspect_p}) is False)
check("whole_now: a clean reading with the copy is whole", fa.whole_now(copy, "a_1", {**whole_p}) is True)
check("whole_now: another puzzle's reading is not this page's", fa.whole_now(copy, "a_1", {**suspect_p, "number": 2}) is True)
blank_read = _page(["Large bird to study and measure up", "", "Take in expert to a very important meeting"])
blank_copy = _page(["", "Fixed allowance in proportion", "Take in expert to a very important meeting"])
check("reading_whole: a reading short of a clue the copy holds, the copy short of the reading's, files whole joined", fa.reading_whole(blank_read, blank_copy, "a_1") is True)
check("... and is not whole alone", fa.filing_whole(blank_read, {}) is False)
check("reading_whole: a reading with a spoiled clue is held, the copy's whole one not taking its place", fa.reading_whole(suspect_p, copy, "a_1") is False)
twice_p = _page(["Rocket's hot air got spirals", "Fixed allowance in proportion", "Rocket's hot air got in spirals"])
check("read_twice: one clue on two lights is found", fa.read_twice(twice_p) == [("1-across", "3-across")])
check("filing_whole: one clue on two lights is held", fa.complete(twice_p) and not fa.filing_whole(twice_p, {}))
check("read_twice: a pair that differs by a number is the setter's",
      not fa.read_twice(_page(["Succeed in getting a posh carriage", "Succeed in getting a posh 25 carriage"])))
print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
