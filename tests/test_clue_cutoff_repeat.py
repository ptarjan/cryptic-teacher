#!/usr/bin/env python3
# Which repeated clues does the burn's cut-short gate hold a puzzle for?
#
#     python3 tests/test_clue_cutoff_repeat.py
#
# A source that serves one light's clue on another has lost the other's
# (sundaytel-2559's CANNERY and TIFF). The publisher's own feed, an answer
# held by every light of the repeat (toughie-233's DEJAVU), and "Unclued"
# stubs are not that: the gate let 20 redo puzzles out of the burn's queue
# for them (genius-151, genius-230, cryptic-24319, cryptic-25646, toughie-233).
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import clue_cutoff
from _check import quiet_got_wanted as check, fails


def light(n, d, text, sol):
    return {"number": n, "direction": d, "solution": sol, "clue": {"text": text, "enumeration": str(len(sol))}}


def puzzle(channel, *entries):
    return {"id": "x-1", "source": {"retrievedFrom": channel}, "entries": list(entries)}


two = (light(25, "across", "Knowing about monarch preserving business", "CANNERY"),
       light(26, "across", "Knowing about monarch preserving business", "TIFF"))
check("a blog serving one clue on two answers is held", clue_cutoff.repeated_lights(puzzle("blog", *two)),
      [["25-across", "26-across"]])
check("the same clue from the publisher's feed is the setter's", clue_cutoff.repeated_lights(puzzle("publisher", *two)), [])
same = (light(1, "across", "Thinking this is familiar", "DEJAVU"), light(29, "across", "Thinking this is familiar", "DEJAVU"))
check("one answer under both lights is not a lost clue", clue_cutoff.repeated_lights(puzzle("blog", *same)), [])
unclued = (light(1, "across", "Unclued", "CHARTER"), light(5, "across", "Unclued", "FARTHER"))
check("unclued stubs are no clue", clue_cutoff.repeated_lights(puzzle("blog", *unclued)), [])
check("a repeat in an OCR'd puzzle is held", clue_cutoff.repeated_lights(puzzle("newspaper", *two)),
      [["25-across", "26-across"]])
theme = (light(8, "across", "Themeword", "ODO"), light(1, "down", "Themeword", "IDEM"))
check("theme-word stubs are no clue", clue_cutoff.repeated_lights(puzzle("newspaper", *theme)), [])
tree = (light(23, "across", "Tree", "YEW"), light(25, "down", "Tree", "ASH"))
check("a short category clue on an across and a down is the print's", clue_cutoff.repeated_lights(puzzle("newspaper", *tree)), [])
check("but not on a puzzle whose page is unchecked",
      clue_cutoff.repeated_lights({**puzzle("newspaper", *tree), "id": "listener-1387"}), [["23-across", "25-down"]])
words = "He often comes back dragging his tail"
for why, a, b in (("a long pair", light(6, "down", words, "SHEEP"), light(21, "across", words, "PUPPY")),
                  ("a same-direction short pair", light(3, "across", "Tree", "YEW"), light(9, "across", "Tree", "ASH")),
                  ("a same-number short pair", light(21, "across", "Hold", "CONTAIN"), light(21, "down", "Hold", "CERTAIN"))):
    check(f"{why} is held", clue_cutoff.repeated_lights(puzzle("newspaper", a, b)),
          [[f"{a['number']}-{a['direction']}", f"{b['number']}-{b['direction']}"]])
check("Greek words in a scanned clue are no garble (listener-10)", clue_cutoff.clue_why("νόσος — πῆμα θάλλον, Philoctetes.", None, True), None)
check("a Greek letter inside a word is", bool(clue_cutoff.clue_why("the wοrdz thrqx of it", None, True)), True)

print("FAIL" if fails else "ok")
sys.exit(1 if fails else 0)
