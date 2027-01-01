#!/usr/bin/env python3
# All the lights one way said to be names or one text, and so without clues (tools/described_way.py).
#
#     python3 tests/test_described_way.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import described_way as d
from _check import indented as check, fails

NAMES = "The across lights are names of persons (living and dead) well known in their spheres. Two are fictional. Down clues are normal."
PHRASE = "Across is a continuous substantival phrase—grammatical—of 26 words. The numbered Down clues are a series of clues."
SUCH = "Many science fiction characters might be invented by modifying the name of their star. The across lights are such characters; down clues are normal."
for text, way in (
        (NAMES, "across"), (PHRASE, "across"),
        ("The across lights are the names of plant forms. They were made by modifying (but retaining letters) names.", "across"),
        (SUCH, "across"),
        ("The across lights are such characters; down clues are normal.", None),
        ("Some of the words are jumbled. The across lights are such words; down clues are normal.", None),
        (SUCH.replace("such characters", "such characters, except 7"), None),
        (SUCH.replace("The across", "Nine of the across"), None),
        (SUCH.replace("; down clues", "; across clues"), None),
        ("Many characters are hidden. The across lights are such that each has one.", None),
        ("All the down answers are titles of novels.", "down"),
        ("Six of the across lights are names of rivers.", None),
        ("The across lights are names of rivers, except one.", None),
        ("The across lights are names of rivers. The remaining across lights are normal.", None),
        ("The across lights are names of rivers. Across clues are jumbled.", None),
        ("The across lights are names of rivers. Each clue to an across light has a misprint.", None),
        ("The across lights are names of rivers. The down lights are names of hills.", None),
        ("The across lights are real words.", None), ("The across lights are of six letters.", None),
        ("Solvers must find what the across lights are.", None), ("", None)):
    check(f"{text[:60]!r} tells of {way}", d.said(text) == way)

ROWS = ["...."] * 4
DOWNS = {(0, x): x + 1 for x in range(4)}
CLUED = {f"{n}-down" for n in range(1, 5)}
ALL = {"1-across", "5-across", "6-across", "7-across"}
lay = lambda rows=ROWS, numbers=DOWNS, clued=CLUED, said=(NAMES,) * 3, typed=CLUED: d.laid(rows, numbers, clued, said, typed)
check("every across light, where only the downs are numbered", lay() == ALL)
check("none where one preamble does not say so", lay(said=(NAMES, NAMES, "Down clues are normal.")) == set())
check("none on one reader's word", lay(said=(NAMES,) * 2) == set())
check("none where one reader typed a line for an across light", lay(typed=CLUED | {"5-across"}) == set())
check("none where an across light has its clue", lay(clued=CLUED | {"1-across"}) == set())
check("none where a down light has no clue", lay(clued=CLUED - {"4-down"}) == set())
check("none where the page numbers the across lights too", lay(numbers={**DOWNS, (1, 0): 5, (2, 0): 6, (3, 0): 7}) == set())
check("none where most across lights share a down light's number", lay(
    rows=["....", "####", "....", "...."], numbers={**DOWNS, **{(2, x): x + 5 for x in range(4)}},
    clued={f"{n}-down" for n in range(1, 9)}, typed=()) == set())

# Two squares between bars of a column that crosses described lights alone: no light, where the page numbers each down light (1326).
import file_typed_pages as ft
rows = ["...b", "....", "...b", "...."]
numbers, clued = {(0, 0): 1, (0, 1): 2, (0, 2): 3}, {"1-down", "2-down", "3-down"}
idle = lambda said=(SUCH,) * 3, numbers=numbers, clued=clued: {c for way, c in ft.idle_twos(rows, numbers, clued, list(said)) if way == "down"}
check("the run of two is no light", idle() == {((1, 3), (2, 3))})
check("not on one reader's word, nor where a preamble does not say so", not idle((SUCH,) * 2) and not idle((SUCH, SUCH, "Down clues are normal.")))
shut = d.reconstruct_grid.shut(rows, {("down", c) for c in idle()})
check("all the across lights are then described", len(d.laid(shut, numbers, clued, (SUCH,) * 3, clued)) == 4)
check("none with the run of two a light, as where its clue and number were lost", d.laid(rows, numbers, clued, (SUCH,) * 3, clued) == set())
check("one continuous text over full columns, each clued, has no bar", d.unbarred(ROWS, CLUED, PHRASE))
check("names parted by bars are not one text", not d.unbarred(ROWS, CLUED, NAMES))
check("a column without its clue", not d.unbarred(ROWS, CLUED - {"4-down"}, PHRASE))
check("a clue for a light the grid has not, as where a bar was left out", not d.unbarred(ROWS, CLUED | {"5-down"}, PHRASE))
check("a clue for an across light", not d.unbarred(ROWS, CLUED | {"1-across"}, PHRASE))
check("a grid with a block", not d.unbarred(["...#", *ROWS[1:]], CLUED, PHRASE))

# A blocked grid numbered for its down lights alone, its across lights unclued (Listener 1435).
import puzzle_integrity as pi
rows = ["....", ".##.", "....", "#.#.", "...."]
at = lambda y, xs: {"cells": [{"x": x, "y": y} for x in xs]}
puzzle = {"id": "listener-0", "dimensions": {"cols": 4, "rows": 5}, "entries": [
    {"number": n, "direction": "down", "position": {"x": x, "y": y}, "length": size, "clue": {"text": "A clue"}}
    for n, x, y, size in ((1, 0, 0, 3), (2, 3, 0, 5), (3, 1, 2, 3))], "unclued": [at(y, range(4)) for y in (0, 2, 4)]}
def faults(**other):
    flags = []
    pi.check_numbering({**puzzle, **other}, flags)
    return flags
check("the down lights' numbers are the grid's, with every across light unclued", not faults())
check("not with an across light left out", faults(unclued=puzzle["unclued"][:1] + puzzle["unclued"][2:]))
check("nor with a down light under another number", faults(entries=[*puzzle["entries"][:2], {**puzzle["entries"][2], "number": 4}]))
print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
