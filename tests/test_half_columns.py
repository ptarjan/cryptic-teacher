#!/usr/bin/env python3
# Clues that each fill half a column under a number outside the frame, and a page typed wrong is refused (half_columns).
import copy
import hashlib
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import apply_solution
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


def test_few_crossings_want_two_readings():
    """The share of crossed squares is not asked of a page of half-columns whose grid two readers typed alike, and of any other it is."""
    said = ("Each clue applies to its apposite half-column in the frame; clues 1-4 to the upper half (lines 1-5), and clues 5-8 to the lower "
            "half (lines 5-9). Line 5 is shared by both halves. Lines 1 and 9 give a saying.")
    rows = ["...."] * 9
    edges = {**EDGES, "left": {"labels": [*"123456789"]}}
    puzzle, why = half_columns.puzzle_of({"id": "listener-9001", "dimensions": {"cols": 4, "rows": 9}}, rows, edges,
                                         [{"label": str(n), "clue": {"text": "A clue", "enumeration": "5"}} for n in range(1, 9)], said)
    assert why is None
    puzzle["preamble"] = said
    grid = lambda typed: "listener-9001.grid " + hashlib.sha256("".join(f"{row}\n" for row in typed).encode()).hexdigest()[:16]
    line = lambda *typed, pid="listener-9001", method="readings": "\t".join([pid, method, "1.0000", "two readers", ", ".join(map(grid, typed)), "typed apart"])
    other = ["...#", *rows[1:]]
    kept, half_columns.SETTLED = half_columns.SETTLED, Path(tempfile.mkdtemp()) / "settled.tsv"

    def refused(*lines, page=puzzle):
        half_columns.SETTLED.write_text("".join(f"{one}\n" for one in lines), encoding="utf-8")
        faults = apply_solution.check_geometry(page)
        assert all("only 22% of the 36 cells are checked" in fault for fault in faults), faults
        return bool(faults)
    try:
        assert not refused(line(rows, rows))
        for lines in ([], [line(rows)], [line(rows, other)], [line(other, other)], [line(rows, rows), line(other, other)],
                      [line(rows, rows, method="counts")], [line(rows, rows, pid="listener-9002")]):
            assert refused(*lines), lines
        assert refused(line(rows, rows), page={**puzzle, "preamble": said.replace("half-column", "column")})
        assert refused(line(rows, rows), page={**puzzle, "edgeLabels": {k: v for k, v in edges.items() if k != "left"}})
    finally:
        half_columns.SETTLED = kept


if __name__ == "__main__":
    _calls.run(globals())
