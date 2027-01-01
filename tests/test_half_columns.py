#!/usr/bin/env python3
# Clues that each fill half a column under a number outside the frame, and a page typed wrong is refused (half_columns).
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import half_columns

SAID = ("Each clue applies to its apposite half-column in the frame; clues 1-4 to the upper half (lines 1-3), and clues 5-8 to the lower half "
        "(lines 3-5). Line 3 is shared by both halves. Lines 1 and 5 give a saying.")
ROWS = ["....", ".#..", "....", "..#.", "...."]
EDGES = {"top": {"labels": [*"1234"]}, "bottom": {"labels": [*"5678"]}, "left": {"labels": [*"12345"]}}
LINES = [{"label": str(n), "clue": {"text": "A clue", "enumeration": count}} for n, count in enumerate(["3", "2", "3", "1,2", "3", "3", "2", "3"], 1)]


def test_the_preamble():
    assert half_columns.said(SAID) == [(1, 4, 1, 3), (5, 8, 3, 5)]
    assert not half_columns.said(SAID.replace("half-column", "column"))


def test_a_right_page_files_and_a_wrong_one_is_refused():
    puzzle, why = half_columns.puzzle_of({}, ROWS, EDGES, LINES, SAID)
    assert why is None and [e["length"] for e in puzzle["entries"]] == [3, 2, 3, 3, 3, 3, 2, 3]
    assert puzzle["entries"][1]["cells"] == [{"x": 1, "y": 0}, {"x": 1, "y": 2}]    # round the black square
    assert [light["note"] for light in puzzle["unclued"]] == ["Line 1", "Line 5"]
    puzzle["preamble"] = SAID
    assert not half_columns.faults(puzzle, ROWS)
    misread = {**EDGES, "top": {"labels": [*"1284"]}}
    short = [*LINES[:3], {**LINES[3], "clue": {"text": "A clue", "enumeration": "1,1"}}, *LINES[4:]]
    black = ["....", "#...", *ROWS[2:]]
    for bad in ((ROWS, misread, LINES), (ROWS, {k: v for k, v in EDGES.items() if k != "left"}, LINES), (ROWS, EDGES, LINES[:-1]),
                (ROWS, EDGES, short), (black, EDGES, LINES), (ROWS[:-1], EDGES, LINES)):
        assert half_columns.puzzle_of({}, *bad, SAID)[1]
    assert half_columns.faults(puzzle, black)
    odd = copy.deepcopy(puzzle)
    odd["entries"][0]["cells"].reverse()
    assert half_columns.faults(odd, ROWS)
    odd = copy.deepcopy(puzzle)
    odd["unclued"].pop()
    assert half_columns.faults(odd, ROWS)


if __name__ == "__main__":
    _calls.run(globals())
