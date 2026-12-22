#!/usr/bin/env python3
# The mend for a filed clue that lost words at its line ends, or borrowed a neighbour's, where two cached readings of
# the page's own lines hold the whole clue: laid from line boxes (numbers split off or lost, counts on their own line,
# an article beside the lists), compared word by word, written through set_clue_text with the filed row beside it.
#
#     python3 tests/test_mend_garbled_clues.py
import _path  # puts tools/ on sys.path
import mend_garbled_clues as M

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def box(x, y, text, w=300):
    return (x, y, x + w, y + 20, text)


# A page: ACROSS in the left column, DOWN in the middle, an article on the right. The "5" of 5-across is lost, the "2" of
# 2-down stands apart from its text, 3-down's count stands on its own line, the article's figures do not climb.
ACROSS = [box(190, 0, "ACROSS:", 100),
          box(190, 30, "1 It takes us ages when working to"), box(220, 55, "absorb oxygen in its natural state"),
          box(220, 80, "(7)", 40),
          box(220, 110, "He has to do better than one"), box(220, 135, "coming into vessel! (7)"),
          box(190, 165, "9Acknowledge a mark's what you"), box(220, 190, "are looking for (5)")]
DOWN = [box(570, 0, "DOWN:", 100),
        box(570, 30, "1 Leaders of ground radar have"), box(600, 55, "plane fixed to hook-up instru-"),
        box(600, 80, "ment (7)"),
        box(570, 110, "2", 20), box(600, 110, "Belt for women decorated with"), box(600, 135, "bars (3,6)"),
        box(570, 165, "3 It's a name given to a"), box(600, 190, "friend")]
ARTICLE = [box(950, 30, "4 the match was drawn after"), box(950, 55, "17 overs of play"), box(950, 80, "2 and no more")]
LINES = M.reading_lines(ACROSS + DOWN + ARTICLE)
SEG = M.segments(LINES, 9)

check("a clue runs from its number to its count, hyphen halves kept for the join",
      SEG["across"][0] == (1, "It takes us ages when working to absorb oxygen in its natural state", [7]))
check("a lost number leaves the clue unnumbered, in its place", SEG["across"][1][0] is None
      and SEG["across"][1][1].startswith("He has to do better") and SEG["across"][1][2] == [7])
check("a number glued to its word is read", SEG["across"][2][0] == 9 and SEG["across"][2][2] == [5])
check("a number box apart from its text joins it", SEG["down"][1][:2] == (2, "Belt for women decorated with bars"))
check("a count with a comma is the count's digits", SEG["down"][1][2] == [3, 6])
check("the article beside the lists is no list", len(SEG["down"]) == 3 and all(
    "match" not in s[1] and "overs" not in s[1] for s in SEG["down"]))
check("a clue with no count keeps its place, count None", SEG["down"][2][0] == 3 and SEG["down"][2][2] is None)
check("a reading with plain lines (a vision model's reply) lays the same",
      M.reply_listing(["ACROSS:", "1 It takes us ages when working to", "absorb oxygen in its natural state", "(7)",
                       "5 He has to do better than one", "coming into vessel! (7)", "9 Acknowledge a mark's what you",
                       "are looking for (5)"], 9)["across"][0] == SEG["across"][0])

lights = [("1-across", 1, "across", 7), ("5-across", 5, "across", 7), ("9-across", 9, "across", 5),
          ("1-down", 1, "down", 7), ("2-down", 2, "down", 9), ("3-down", 3, "down", 5)]
got = M.laid(SEG, lights)
check("a lost number is filled by place when the list holds as many clues as lights",
      got["5-across"][0].startswith("He has to do better") and got["2-down"][1] == [3, 6])
check("a list of other length is laid by the numbers it reads", "5-across" not in M.laid(
    {"across": [SEG["across"][0], SEG["across"][2]]}, lights))


# mend_text: the same edit in two readings.
FILED = "It takes us ages when absorb oxygen in its natural"
FULL = "It takes us ages when working to absorb oxygen in its natural state"
new, why = M.mend_text(FILED, [FULL, FULL])
check("words the filed clue lost are put back where two readings hold them", new == FULL and why is None)
check("one reading is not enough", M.mend_text(FILED, [FULL])[0] is None)
check("two readings that differ from each other leave the clue",
      M.mend_text(FILED, [FULL, "It takes us ages when working absorb oxygen in its natural state"])[0] is None)
check("a clue the readings hold as filed is left", M.mend_text(FULL, [FULL, FULL])[1] == "the readings hold the filed words")
new, why = M.mend_text("Fancy vehicle for group perts", ["Fancy vehicle for group of experts"] * 2)
check("a fragment is replaced by the whole words", new == "Fancy vehicle for group of experts")
new, why = M.mend_text("… it's not fashionable again? Churchman's fantastic!",
                       ["...it's not fashionable again? That's fantastic!"] * 2, ["Churchman's pouch on front of robe"])
check("a run borrowed from another light is replaced, the opening mark kept", new == "… it's not fashionable again? That's fantastic!")
new, why = M.mend_text("… it's not fashionable again? Churchman's fantastic!",
                       ["...it's not fashionable again? That's fantastic!"] * 2, ["Another clue altogether"])
check("a different word that is neither a fragment nor borrowed is not written", new is None and "neither" in why)
check("two readings that lose a lone word leave the clue, though another light holds it",
      M.mend_text("Composer will receive praise", ["Composer will praise"] * 2, ["Receive the news"])[0] is None)
new, why = M.mend_text("Piece of land, spot that's painting is put up talked about",
                       ["Piece of land, spot that's talked about"] * 2, ["Gallery: painting is put up here"])
check("a run of two words or more another light holds is cut", new == "Piece of land, spot that's talked about")
check("words are not added before a clue's own capital first word", M.mend_text(
    "Brave soldier trapped in cargo vessel", ["Registered as a newspaper Brave soldier trapped in cargo vessel"] * 2)[0] is None)
check("two readings that drop a word no other light holds leave the clue",
      M.mend_text("Composer will receive praise", ["Composer will praise"] * 2)[0] is None)
new, why = M.mend_text("Gloomy appearance has let-down", ["Gloomy appearance has to be let-down"] * 2
                       + ["Gloomy appearance has to be Jet-down"])
check("a word one reading misread does not stop the two that agree", new == "Gloomy appearance has to be let-down")
check("two readings, one of them misreading, are not two that agree", M.mend_text(
    "Gloomy appearance has let-down", ["Gloomy appearance has to be let-down", "Gloomy appearance has to be Jet-down"])[0] is None)
new, why = M.mend_text("Gloomy appearance has let-down", ["Gloomy appearance has to be let-down", "Gloomy appearance has to be Jet-down", "Gloomy appearance has to be Jet-down"])
check("a misread two readings share is a dispute, not a mend", new is None)


# mend_puzzle: annotation, italics, asPrinted, the row.
def puz(text, **clue):
    e = {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 7,
         "clue": {"text": text, "enumeration": "7", **clue}, "solution": "GASEOUS"}
    return {"id": "independent-1", "entries": [e, {"number": 2, "direction": "down", "position": {"x": 0, "y": 0},
                                                    "length": 5, "clue": {"text": "Other", "enumeration": "5"}}]}


def listing(text):
    return {"across": [(1, text, [7])], "down": [(2, "Other", [5])]}


reads = {"ch": listing("Sanction the ultimate rose vari- ety"), "en5": listing("Sanction the ultimate rose variety")}
p = puz("Sanction the ultimate rose ety", asPrinted=["ety"])
done, left, rows = M.mend_puzzle(p, reads)
check("a mended clue loses the asPrinted words it no longer holds", p["entries"][0]["clue"] == {
    "text": "Sanction the ultimate rose variety", "enumeration": "7"})
check("each mend brings its row, with the served text", rows == [("independent-1/1-across", "Sanction the ultimate rose ety",
                                                                 "Sanction the ultimate rose variety", "ch, en5")])
p = puz("Sanction the ultimate rose ety")
p["entries"][0]["annotation"] = {"definitions": [{"text": "Sanction", "at": 0}]}
done, left, rows = M.mend_puzzle(p, reads)
check("an annotated clue is written when its definition still fits, the definition kept in place", "1-across" in done
      and p["entries"][0]["annotation"]["definitions"][0] == {"text": "Sanction", "at": 0})
p = puz("Sanction the ultimate rose ety")
p["entries"][0]["annotation"] = {"definitions": [{"text": "rose ety", "at": 21}]}
done, left, rows = M.mend_puzzle(p, reads)
check("an annotated clue whose quoted words the new text breaks is listed, not written",
      not done and "1-across" in left and p["entries"][0]["clue"]["text"].endswith("rose ety"))

# Words put back that the hint files nowhere would read as link words (sundaytimes-1967 17a, "afternoon amusement").
import copy
import definitions


def charade(at):
    return {"op": "charade", "parts": [{"words": "ultimate", "at": at, "gives": "GAS"},
                                       {"words": "rose", "at": at + 9, "gives": "EOUS"}]}


def hinted(text, defs, at):
    return {"clue": {"text": text, "enumeration": "7"}, "solution": "GASEOUS",
            "annotation": {"definitions": defs, "wordplay": charade(at)}}


def reworded(e, text):
    t = copy.deepcopy(e)
    definitions.set_clue_text(t, text)
    return definitions.settle_new_words(t, e), t


was = hinted("Sanction ultimate rose", [{"text": "Sanction", "at": 0}], 9)
how, t = reworded(was, "Sanction at once ultimate rose")
check("a word the link vocabulary holds leaves the hint untouched", how == "kept" and t["annotation"]["definitions"] == [
    {"text": "Sanction", "at": 0}])
how, t = reworded(was, "Sanction firmly ultimate rose")
check("a word put back beside a definition is taken into it", how == "extended" and t["annotation"]["definitions"] == [
    {"text": "Sanction firmly", "at": 0}])
how, t = reworded(was, "Sanction ultimate rose firmly")
check("a word no definition touches drops the hint, so the clue is annotated afresh", how == "dropped" and "annotation" not in t)
was = hinted("Ultimate rose sanction", [{"text": "sanction", "at": 14}], 0)
how, t = reworded(was, "Ultimate rose sanction firmly")
check("a definition grows over a word after it, the punctuation left out", how == "extended"
      and t["annotation"]["definitions"] == [{"text": "sanction firmly", "at": 14}])
wordless = {"clue": {"text": "Sanction", "enumeration": "7"}, "solution": "GASEOUS"}
check("a clue with no hint has nothing to settle", definitions.settle_new_words(copy.deepcopy(wordless), wordless) == "kept")

p = puz("Sanction ultimate rose ty")
p["entries"][0]["annotation"] = {"definitions": [{"text": "Sanction", "at": 0}], "wordplay": charade(9)}
done, left, rows = M.mend_puzzle(p, reads)
check("a mend whose words the hint does not file drops the hint and does not queue the clue",
      done["1-across"][2] is False and "annotation" not in p["entries"][0] and M.queued({"p/independent-1.json": {"done": done}}) == {})

check("only a mended light that holds a hint is queued for a redo, under its clue key", M.queued({
    "p/independent-1.json": {"done": {"16-down": ("a", "b", True), "2-across": ("a", "b", False)}, "left": {}},
    "p/independent-2.json": {"done": {"1-across": ("a", "b", False)}, "left": {}}}) == {"independent-1": ["16d"]})

import validate_committed as V
check("a filed row's evidence opens as a page read, so its multi-word edit is no misread", V.page_read(
    M.evidence("ch, en5", "It takes us ages when working to absorb oxygen in its natural state")))

# A figure that ends a line and is the number of the clue starting beside it is no part of the clue (independent-7007 19a).
lines = [box(912, 2738, "19 Perhaps the fifth musical 3", 339), box(1273, 2738, "With the rest man's had,"), box(951, 2765, "performers to infiltrate"), box(951, 2792, "group of islands (4-3)"),
         box(1274, 2765, "eats out (6)")]
check("a figure glued from the column beside is dropped", M._unglued(lines)[0][4] == "19 Perhaps the fifth musical")
check("a line-end figure with no clue beside it stays", M._unglued([box(900, 100, "Strike 3")])[0][4] == "Strike 3")
check("a numbered clue beside keeps the figure", M._unglued([box(900, 100, "Strike 3"), box(1230, 100, "4 Next clue")])[0][4] == "Strike 3")
HELD = "performers to infiltrate Service supplied by ATS, PO group of islands"
READ = "Perhaps the fifth musical performers to infiltrate group of islands"
check("two readings that print the whole clue alike regain its head and lose the words between", M.mend_text(HELD, [READ, READ])[0] == READ)
check("a third differing reading keeps the deletion refused", M.mend_text(HELD, [READ, READ, "x"])[0] is None)
tall = [box(900, 100, "5 Prince with worried look"), (579, 4522, 926, 4660, "have"), box(900, 130, "accepting bill for sum of")]
check("a blot over twice a line's height is no line", all("have" not in c[1] for c in M.segments(tall)["down"] + M.segments(tall)["across"]))

# --figures: a lone "8" one cached reading prints as "a" is mended, from whichever window or retry read it, its "a" on
# the line's second box; a box of another column beside it and an "8" no reading doubts are left (telegraph-9664).
import json
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "rapid").mkdir()
    first = [box(100, 0, "26 Compasses from all prices (but"), box(130, 25, "no use to 8 mariner) (9)"),
             box(500, 0, "Bet on Number 8 for the swimmer")]
    again = [box(100, 0, "26 Compasses from all prices (but"), box(130, 25, "no use to a mariner) (9)")]
    (Path(tmp) / "rapid" / "1956-12-11_9664.ch.json").write_text(json.dumps({"words": first}))
    (Path(tmp) / "rapid" / "1956-12-11_9664.en5.lift.json").write_text(json.dumps({"0,0,9,9": again}))
    words = [(100 + 50 * i, 100, 140 + 50 * i, 120, w) for i, w in enumerate("noise about a witty remark".split())]
    (Path(tmp) / "rapid" / "1956-12-16_1730.times-0.json").write_text(json.dumps({"words": words}))
    entry = lambda n, text: {"number": n, "direction": "across", "clue": {"text": text}}
    puzzle = {"date": "1956-12-11", "number": 9664, "entries": [
        entry(26, "Compasses from all prices (but no use to 8 mariner)"), entry(1, "Bet on Number 8 for the swimmer")]}
    mends, kept = M.figure_plan(puzzle, tmp)
    check("a figure another reading prints as a is mended",
          mends == {"26-across": ("Compasses from all prices (but no use to a mariner)", {"en5"})})
    check("a figure no reading prints as a is left and listed", list(kept) == ["1-across"])
    puzzle = {"date": "1956-12-16", "number": 1730, "entries": [entry(5, "A noise about 8 witty remark.")]}
    check("a reader's word boxes are read as their line", M.figure_plan(puzzle, tmp)[0] == {
        "5-across": ("A noise about a witty remark.", {"times"})})

raise SystemExit(1 if fails else 0)
