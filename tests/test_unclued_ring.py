#!/usr/bin/env python3
"""One unclued light that bends round the grid (Azed 2000's edge squares): its straight sides are `unnumberedRuns`, so the
numbering passes over them."""
import copy

import _calls
import _path  # puts tools/ on sys.path
import puzzle_integrity

RING = [(x, 0) for x in (1, 2, 3)] + [(4, y) for y in (1, 2, 3)] + [(x, 4) for x in (3, 2, 1)] + [(0, y) for y in (3, 2, 1)]


def light(number, direction, x, y):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": 3, "clue": {"text": "A clue"}}


def ringed():
    return {"id": "azed-9999", "dimensions": {"cols": 5, "rows": 5}, "bars": ["+bb+b", "r..r.", "r..r.", "+bb+b", "r..r."],
            "entries": [light(1, "across", 1, 1), light(4, "across", 1, 2), light(5, "across", 1, 3),
                        light(1, "down", 1, 1), light(2, "down", 2, 1), light(3, "down", 3, 1)],
            "unclued": [{"cells": [{"x": x, "y": y} for x, y in RING]}],
            "unnumberedRuns": [{"x": x, "y": y, "direction": d, "length": 3}
                               for x, y, d in ((1, 0, "across"), (0, 1, "down"), (4, 1, "down"), (1, 4, "across"))]}


def numbering(puzzle):
    flags = []
    puzzle_integrity.check_numbering(puzzle, flags)
    return flags


def test_the_sides_of_a_ring_are_unnumbered():
    assert puzzle_integrity.unnumbered_fault(ringed()) is None
    assert numbering(ringed()) == []
    bare = ringed()
    del bare["unnumberedRuns"]
    assert numbering(bare)


def test_a_side_that_is_no_stretch_of_the_ring_is_refused():
    broken = copy.deepcopy(ringed())
    cells = broken["unclued"][0]["cells"]
    cells[0], cells[1] = cells[1], cells[0]
    assert "is not listed in unclued" in puzzle_integrity.unnumbered_fault(broken)


if __name__ == "__main__":
    _calls.run(globals())
