#!/usr/bin/env python3
# Answers a printed solution puts in place: along the way aslant between two printed numbers (open_grid.lay_aslant), and
# in the squares round a number whose letters may stand in any order (ring_lights.turn with `printed`).
#
#     python3 tests/test_printed_places.py
import copy
import sys

import _path  # puts tools/ on sys.path
from _check import detailed_below as check, fails

import groups
import hand_answers
import open_grid
import ring_lights

# From 1 to 2 there are two ways with one bend, above and below; 1 to 3 is straight.
page = {"id": "listener-1", "dimensions": {"cols": 3, "rows": 3},
        "marked": [{"x": 0, "y": 1, "text": "1"}, {"x": 2, "y": 1, "text": "2"}, {"x": 1, "y": 0, "text": "3"}],
        "offGrid": [{"label": "1-2", "text": "A clue"}, {"label": "1-3", "text": "A clue"}], "entries": []}
held = {(0, 1): "C", (1, 0): "A", (1, 2): "O", (2, 1): "T"}


def lay(words, letters=held, **more):
    return open_grid.lay_aslant({**page, **more}, letters, dict(zip(("1-offgrid", "2-offgrid"), words)))


check("the way that reads the answer", lay(("COT", "CA")) == ({"1-offgrid": "0,1 1,2 2,1", "2-offgrid": "0,1 1,0"}, None), lay(("COT", "CA")))
check("an answer no way reads", lay(("CUT", "CA"))[0] is None and "along 0 of the 2" in lay(("CUT", "CA"))[1], lay(("CUT", "CA")))
both = {**held, (1, 2): "A"}
check("an answer both ways read", lay(("CAT", "CA"), both)[0] is None and "along 2 of the 2" in lay(("CAT", "CA"), both)[1], lay(("CAT", "CA"), both))
unnamed = lay(("COT", "CA"), offGrid=[{"label": "1-9"}, {"label": "1-3"}])
check("a number the page does not print", unnamed[0] is None and "along 0 of the 0" in unnamed[1], unnamed)

for what, way, said, count in (("two printed numbers are no count", "aslant", "1-3", 0), ("a number not printed is one", "aslant", "1-5", 6),
                               ("a plain count is one", "aslant", "3", 3), ("nor are they numbers on another page", "straight", "1-3", 4)):
    got = groups.off_grid_count({**page, "openGrid": {"way": way}, "offGrid": [{"label": "1-2", "clue": {"text": "A", "enumeration": said}}]}, "1-offgrid")
    check(what, got == count, got)

# One light of four squares, its letters in any order: nothing but the print says which stands where.
SQUARES = [(0, 0), (1, 0), (1, 1), (0, 1)]
ring = {"id": "listener-1", "dimensions": {"cols": 2, "rows": 2}, "lightPaths": "line", "preamble": "",
        "startHidden": {"squares": "light", "centre": "any", "way": "any"},
        "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4, "solution": None,
                     "cells": [{"x": x, "y": y} for x, y in SQUARES], "clue": {"text": "A clue"}}]}


def turn(word, printed):
    puzzle = copy.deepcopy(ring)
    why = ring_lights.turn(puzzle, {"1-across": word}, printed=printed)
    return why, [(c["x"], c["y"]) for c in puzzle["entries"][0]["cells"]]


print_ = dict(zip(SQUARES, "TSRA"))
check("the print places the letters", turn("STAR", print_) == ([], [(1, 0), (0, 0), (0, 1), (1, 1)]), turn("STAR", print_))
check("without it they fit in more ways than one", "more ways than one" in str(turn("STAR", None)[0]), turn("STAR", None))
check("a word of other letters is refused", "no way" in str(turn("STIR", print_)[0]), turn("STIR", print_))
check("a letter two readers type apart is not the print's", hand_answers.printed_letters([["AB", "C#"], ["AD", "C#"]]) == {(0, 0): "A", (0, 1): "C"})
check("no readers, no letters", hand_answers.printed_letters([]) == {})

# A page of tiles whose second row has two wide ones, on columns 0 and 2 of the file's four.
tiles = {"dimensions": {"cols": 4, "rows": 2}, "board": {"shape": "tiles"}, "entries": [
    {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 6,
     "cells": [{"x": x, "y": y} for x, y in [(0, 0), (1, 0), (2, 0), (3, 0), (0, 1), (2, 1)]]}]}
check("a letter a tile goes on the tile's column", hand_answers.tiled_rows(tiles, ["ABCD", "EF"]) == ["ABCD", "E#F#"])
check("a row of another count stays as typed", hand_answers.tiled_rows(tiles, ["ABCD", "EFG"]) == ["ABCD", "EFG"])
check("a row with a block stays as typed", hand_answers.tiled_rows(tiles, ["ABCD", "E#"]) == ["ABCD", "E#"])
check("a page of squares stays as typed", hand_answers.tiled_rows({**tiles, "board": {}}, ["ABCD", "EF"]) == ["ABCD", "EF"])

sys.exit(1 if fails else 0)
