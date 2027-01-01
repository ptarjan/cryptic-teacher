#!/usr/bin/env python3
"""Two diagrams under one list of clues, each clue saying its light ("clues lettered", parted_pages.lay_lettered): made-up
lines laid onto made-up lights, and the pointers such a page prints ("See 24(A), 6(B)")."""
import sys

from _check import indented as check, fails
import _path  # puts tools/ on sys.path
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

for text, n in (("See 24(A)", 1), ("see 24(A), 6(B), and 11(B)", 3), ("See 5 across", 1)):
    check(f"{text!r} points at {n}", groups.is_pointer(text) and puzzle_io.leaders_named(text) == n)
check("a clue with words of its own is no pointer", not groups.is_pointer("See (A) for yourself, 3 of them"))

sys.exit(1 if fails else 0)
