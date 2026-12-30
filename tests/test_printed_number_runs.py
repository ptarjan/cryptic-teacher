"""A page numbered its own way that also leaves lights without a number: the runs of two shut for the join stay named, and a
longer light with no number is named beside them."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


def test_runs_already_named_stay_named_beside_a_longer_one():
    rows = ["...", "...", "..."]
    at = {"1-across": (0, 0), "4-across": (1, 0), "5-across": (2, 0), "1-down": (0, 0), "2-down": (0, 1), "3-down": (0, 2)}
    numbers = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (2, 0): 4}   # the page prints none at the second row
    to_usual = {"1-across": "1-across", "4-across": "5-across", "1-down": "1-down", "2-down": "2-down", "3-down": "3-down"}
    entries = [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": 3, "position": {"x": x, "y": y},
                "clue": {"text": k}, "solution": None} for k, (y, x) in at.items()]
    two = {"x": 1, "y": 1, "direction": "down"}
    puzzle = {"id": "listener-1", "dimensions": {"cols": 3, "rows": 3}, "bars": rows, "entries": entries, "unnumberedRuns": [two]}
    typed.numbered_as_printed(puzzle, rows, to_usual, ["4-across"], numbers)
    assert puzzle["unnumberedRuns"] == [two, {"x": 0, "y": 1, "direction": "across", "length": 3}]
    assert puzzle["unclued"] == [{"cells": [{"x": x, "y": 1} for x in range(3)]}]


if __name__ == "__main__":
    _calls.run(globals())
