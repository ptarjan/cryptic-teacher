#!/usr/bin/env python3
"""A hole the page prints white inside a barred grid (Listener 4038) is `blank`: the bars make runs of it, and once it is
laid none of its squares is an unclued light's or an unnumbered run's."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages
import puzzle_integrity


def run(x, y, direction, length=2):
    return [{"x": x + (i if direction == "across" else 0), "y": y + (i if direction == "down" else 0)} for i in range(length)]


def laid(blank, **more):
    """Two down lights and the across one below them, the two squares between shut in by bars."""
    def light(number, direction, x, y):
        return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": 3, "clue": {"text": "A clue"}}
    puzzle = {"id": "listener-9999", "preamble": "", "dimensions": {"cols": 3, "rows": 3}, "bars": ["r+r", "rr.", "..."],
              "entries": [light(1, "down", 0, 0), light(2, "down", 2, 0), light(3, "across", 0, 2)], **more}
    assert file_typed_pages.lay_shapes(puzzle, {"blank": blank}) is None
    return puzzle


LONE, PAIR = {"cells": run(1, 0, "down", 1)}, {"cells": run(1, 1, "down")}
BARE = {"x": 1, "y": 1, "direction": "down"}


def test_a_blank_square_is_in_no_unclued_light():
    puzzle = laid([".s.", "...", "..."], unclued=[LONE, PAIR], unnumberedRuns=[BARE])
    assert puzzle["unclued"] == [PAIR] and puzzle["unnumberedRuns"] == [BARE]


def test_what_is_left_under_two_squares_is_dropped():
    puzzle = laid([".s.", ".s.", "..."], unclued=[LONE, PAIR], unnumberedRuns=[BARE])
    assert "unclued" not in puzzle and "unnumberedRuns" not in puzzle
    assert [row[1] for row in puzzle_integrity.grid_of(puzzle)] == ["#", "#", "."]
    assert puzzle_integrity.blank_faults(puzzle, {(0, 0), (2, 0), (0, 1), (2, 1), (0, 2), (1, 2), (2, 2)}) == []


def test_a_long_run_is_cut_at_the_hole():
    puzzle = {"blank": ["...s......"], "unclued": [{"cells": run(0, 0, "across", 7)}],
              "unnumberedRuns": [{"x": 0, "y": 0, "direction": "across", "length": 7}]}
    file_typed_pages.off_blank(puzzle)
    assert puzzle["unclued"] == [{"cells": run(x, 0, "across", 3)} for x in (0, 4)]
    assert puzzle["unnumberedRuns"] == [{"x": x, "y": 0, "direction": "across", "length": 3} for x in (0, 4)]


def test_a_light_with_an_answer_is_left_for_the_check():
    light = {"cells": run(1, 0, "down"), "solution": "AB"}
    puzzle = laid([".o.", "...", "..."], unclued=[light])
    assert puzzle["unclued"] == [light]
    assert puzzle_integrity.blank_faults(puzzle, {(1, 0), (1, 1)})


if __name__ == "__main__":
    _calls.run(globals())
