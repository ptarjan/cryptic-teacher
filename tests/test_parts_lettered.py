#!/usr/bin/env python3
"""Two diagrams under one list of clues, each clue saying its light ("clues lettered", parted_pages.lay_lettered): made-up
lines laid onto made-up lights, and the pointers such a page prints ("See 24(A), 6(B)")."""
import sys
import tempfile
from pathlib import Path

from _check import indented as check, fails
import _path  # puts tools/ on sys.path
import file_gale_listener
import file_typed_pages
import groups
import parted_pages
import puzzle_io

PARTS = [{"name": "A", "x": 0, "y": 0, "cols": 7, "rows": 7}, {"name": "B", "x": 0, "y": 8, "cols": 7, "rows": 7}]
# 1 and 5 across of each diagram, 7 and 5 letters
MAY = {("1", "across"): [("across", (0, 0)), ("across", (8, 0))], ("5", "across"): [("across", (2, 0)), ("across", (10, 0))]}
SIZE = {("across", (0, 0)): 7, ("across", (8, 0)): 7, ("across", (2, 0)): 5, ("across", (10, 0)): 5}


def line(label, text, count=""):
    return {"label": label, "heading": "Across", "clue": {"text": text, **({"enumeration": count} if count else {})}}


def lay(*lines):
    return parted_pages.lay_lettered(list(lines), PARTS, MAY, SIZE)


own, items, why = lay(line("1", "one thing : another", "7;7"), line("5(A)", "top five", "5"), line("5(B)", "bottom five", "5"))
check("a number alone is a clue for each diagram's light, run together", why is None and [i["answers"] for i in items] == [2]
      and sorted(at for _, at in own) == [(2, 0), (10, 0)])
own, items, why = lay(line("1", "one thing : another", "7"), line("5", "five : five", "5"))
check("one count printed once for two lights of that length", why is None and len(items) == 2)
check("a count that is neither the sum nor each light's length holds the page",
      "counts 6 letters" in (lay(line("1", "x", "6"), line("5", "y", "5"))[2] or ""))
own, items, why = lay(line("1(A), 5(B)", "linked", "12"), line("5(A)", "top five", "5"), line("1(B)", "bottom one", "7"))
check("a label naming two lights links them across diagrams",
      why is None and own["across", (0, 0)].get("group") == [("across", (0, 0)), ("across", (10, 0))])
check("a light with no clue holds the page", "lights with no clue" in (lay(line("1", "one", "7"), line("5(A)", "top", "5"))[2] or ""))
own, items, why = lay(line("1", "one : two", "7"), line("5(A)", "part of 1(B)'s plan", "5"), line("5(B)", "bottom five", "5"))
check("a word naming a light of the page is kept as printed", own["across", (2, 0)].get("asPrinted") == ["1(B)'s"])
own, items, why = lay(line("1", "one : two", "7"), line("5(A)", "", "5"), line("5(B)", "bottom five", "5"))
check("a count alone leaves its light with no clue, and keeps the count", why is None
      and own["across", (2, 0)] == {"text": "", "enumeration": "5", "noCluePrinted": True}
      and "noCluePrinted" not in own["across", (10, 0)])
check("a count alone that does not fill its light holds the page",
      "counts 6 letters, its lights have 5" in (lay(line("1", "one : two", "7"), line("5(A)", "", "6"), line("5(B)", "x", "5"))[2] or ""))
check("a count alone still on its words is the count",
      lay(line("1", "one : two", "7"), line("5(A)", "(5)"), line("5(B)", "x", "5"))[0]["across", (2, 0)]["enumeration"] == "5")
for bad in (line("5(A)", ""), line("5", "", "5"), line("5(A), 5(B)", "", "10")):
    check(f"[{bad['label']}] with no words is no count alone at one light",
          "has no words" in (lay(line("1", "one : two", "7"), bad, line("5(B)", "x", "5"))[2] or ""))

# one list that names no diagram, whose preamble says whose clue comes first ("clues in turn")
SAYS = "In all cases clues to the upper diagram precede those to the lower diagram."


def turn(*lines, says=SAYS, parts=PARTS):
    return parted_pages.in_turn(list(lines), parts, MAY, SIZE, says)


lines, why = turn(line("1", "one thing another", "7;7"), line("5", "top five", "5"), line("5", "bottom five", "5"))
check("the clues of one number go to the diagrams in turn", why is None and [x["label"] for x in lines] == ["1", "5(A)", "5(B)"]
      and lay(*lines)[0]["across", (10, 0)]["text"] == "bottom five")
check("a single line with one answer's count is a line lost",
      "does not count the answers" in (turn(line("1", "one", "7"), line("5", "x", "5"), line("5", "y", "5"))[1] or ""))
check("more lines than diagrams hold the page", "has 3 lines" in (turn(*[line("5", "x", "5")] * 3)[1] or ""))
check("the order is the preamble's to say", "no preamble" in (turn(line("1", "x", "7;7"), says="Two diagrams.")[1] or ""))
BESIDE = [{**PARTS[0], "name": "left"}, {**PARTS[1], "name": "right", "x": 8, "y": 0}]
PAIR = (line("5", "one", "5"), line("5", "two", "5"))
LEFT_FIRST = "Clues to the left diagram precede those to the right diagram."
RIGHT_FIRST = "Clues to the right diagram precede those to the left."
check("left before right is the order of parts side by side",
      [x["label"] for x in turn(*PAIR, says=LEFT_FIRST, parts=BESIDE)[0] or ()] == ["5(left)", "5(right)"])
check("the reversed sentence holds parts typed left first",
      "not in the preamble's order" in (turn(*PAIR, says=RIGHT_FIRST, parts=BESIDE)[1] or ""))
check("the reversed sentence goes with parts typed right first",
      [x["label"] for x in turn(*PAIR, says=RIGHT_FIRST, parts=BESIDE[::-1])[0] or ()] == ["5(right)", "5(left)"])
check("sides that do not tell the parts apart hold the page",
      "not in the preamble's order" in (turn(*PAIR, says=LEFT_FIRST)[1] or ""))
check("words that name no pair of sides hold the page",
      "not two sides" in (turn(*PAIR, says="Clues to the red diagram precede those to the blue diagram.", parts=BESIDE)[1] or ""))

# a whole page of two diagrams of one row: 1 across of A has a clue, that of B a count alone
GRID = ["...", "###", "..."]
TOLD = {"parts": [{"name": "A", "x": 0, "y": 0, "cols": 3, "rows": 1}, {"name": "B", "x": 0, "y": 2, "cols": 3, "rows": 1}],
        "white": True, "clues": "lettered", "unclued": [], "unnumbered": False, "keys": {}, "shut": set(), "idle": 0, "spans": []}
page, bare, why = parted_pages.parted_page(file_gale_listener, {"number": 1, "name": "", "date": "2000-01-01", "source": {"url": ""}, "clues": {}},
                                           [line("1(A)", "Vehicle in front", "3"), line("1(B)", "", "3")], TOLD, GRID,
                                           {(0, 0): "1", (2, 0): "1"}, None)
check("a page files the count of a light printed with no clue", why is None and bare == {"2-across"}
      and [e["clue"] for e in page["entries"]] == [{"text": "Vehicle in front", "enumeration": "3"}, {"enumeration": "3", "missing": True}])

with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "x.loose").write_text("# Across\n- [1(A)] Vehicle in front (3)\n- [1(B)] (3)\n")
    check("a count alone is filed as its light's count", file_typed_pages.unfiled_lines(page, {"one": Path(tmp)}, "x") is None)
    uncounted = {**page, "entries": [page["entries"][0], {**page["entries"][1], "clue": {"missing": True}}]}
    check("a count alone that is not filed is a line lost",
          "2 loose clues typed, 1 filed" in (file_typed_pages.unfiled_lines(uncounted, {"one": Path(tmp)}, "x") or ""))

check("two known words either side of an equals sign are print", file_typed_pages.equated("added to painter=rose queen") == ["painter=rose"])
for text in ("added to painter=rqse queen", "added to pain:ter queen", "two = one and one", "painter= rose"):
    check(f"{text!r} has none", file_typed_pages.equated(text) == [])

for text, n in (("See 24(A)", 1), ("see 24(A), 6(B), and 11(B)", 3), ("See 5 across", 1)):
    check(f"{text!r} points at {n}", groups.is_pointer(text) and puzzle_io.leaders_named(text) == n)
check("a clue with words of its own is no pointer", not groups.is_pointer("See (A) for yourself, 3 of them"))

sys.exit(1 if fails else 0)
