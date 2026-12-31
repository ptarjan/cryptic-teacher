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


def test_an_unprinted_number_the_preamble_names_stands_where_the_count_gives_it():
    printed = {(0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5}
    def held(number, way, preamble, x=0, y=0, numbers=printed):
        entry = {"number": number, "direction": way, "length": 3, "position": {"x": x, "y": y}}
        return typed.misnumbered_print({"entries": [entry]}, numbers, preamble)
    assert held(1, "across", "Unclued are 1A and 5.") is None
    assert held(1, "down", "Unclued are 1.") is None
    assert held(1, "across", "")                                    # not named
    assert held(1, "across", "Unclued is 1D.")                      # named the other way
    assert held(1, "across", "There is 1 word to find.")            # a count, no light
    assert held(6, "across", "Unclued is 6.")                       # not the count's number
    assert held(4, "across", "Unclued is 4.")                       # printed elsewhere
    assert held(2, "across", "Unclued is 2.", numbers={(0, 0): 9})  # another number printed there


if __name__ == "__main__":
    _calls.run(globals())
