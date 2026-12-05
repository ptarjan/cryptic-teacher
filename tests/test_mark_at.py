#!/usr/bin/env python3
# Does annotation.view() say where each indicator and link word sits (markAt), so a word the
# clue prints twice is lit on the copy that does the work? The app (app-view.js placedFragments)
# and validate_link.place_fragments both read it; neither searches a word that has an offset.
#
#   cryptic-26369 1D     "of" twice: one inside the wordplay, one linking
#   timesclub-20166 8D   "for" twice: "heads for" holds one, the substitution's "for" is the other
#   a clue whose indicator and link word are the same word ("in ... in"), as cryptic-21945 25A prints
#
#     python3 tests/test_mark_at.py
import _path  # puts tools/ on sys.path
import copy
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import annotation
from validate_link import place_fragments

fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


def entry(clue, solution, number=1, direction="down"):
    return {"number": number, "direction": direction, "solution": solution, "clue": {"text": clue}}


def view(clue, solution, ann):
    return annotation.view(copy.deepcopy(ann), entry(clue, solution))


def lit(clue, v):
    """What the page lights: kind, text, offset, by placing as the app does."""
    return [(k, t, i) for k, t, i in place_fragments(v, clue)]


# cryptic-26369 1D
clue = "Either end of a carton of cereal?"
v = view(clue, "CORN", {
    "definitions": [{"text": "cereal", "at": 26}],
    "wordplay": {"op": "phrase", "reading": "C OR N", "parts": [{"words": "Either end of a carton", "at": 0}]}})
check("26369 1D link word is the second 'of'", v.get("markAt") == {"indicators": [], "linkWords": [23]}, v.get("markAt"))
check("26369 1D validator places it there", ("link", "of", 23) in lit(clue, v), lit(clue, v))

# timesclub-20166 8D
clue = "As monarch heads for exit, nobody looks for resistance in dispute"
v = view(clue, "QUEENLY", {
    "definitions": [{"text": "As monarch", "at": 0}],
    "wordplay": {"op": "substitution", "indicators": [{"text": "for", "at": 40, "pick": 2}], "parts": [
        {"words": "dispute", "at": 58, "gives": "QUERY"},
        {"words": "resistance", "at": 44, "gives": "R"},
        {"op": "first", "indicators": [{"text": "heads for", "at": 11}], "parts": [
            {"words": "exit", "at": 21}, {"words": "nobody", "at": 27}, {"words": "looks", "at": 34}]}]}})
check("20166 8D indicators in clue order, the second 'for' at 40",
      v.get("markAt") == {"indicators": [11, 40], "linkWords": [55]}, v.get("markAt"))
check("20166 8D validator agrees", ("ind", "for", 40) in lit(clue, v) and ("ind", "heads for", 11) in lit(clue, v),
      lit(clue, v))

# The same word as indicator (first copy) and link (last copy), the 25A shape: "in" three times.
clue = "Mess in Spanish in bed"
v = view(clue, "PAN", {
    "definitions": [{"text": "bed", "at": 19}],
    "wordplay": {"op": "hidden", "indicators": [{"text": "in", "at": 5, "pick": 1}],
                 "parts": [{"words": "Spanish", "at": 8}]}})
check("a first-copy indicator keeps its copy, the link word is the other", v.get("markAt", {}).get("indicators") == [5],
      v.get("markAt"))

# A link word the tree's words sit across is still found by its own offset, never by search.
check("link offsets are the clue's own", all(
    clue[a:a + len(t)] == t for a, t in zip(v["markAt"]["linkWords"], v.get("linkWords", []))),
      (v.get("linkWords"), v["markAt"]))

print("markAt:", "FAIL" if fails else "ok")
raise SystemExit(1 if fails else 0)
