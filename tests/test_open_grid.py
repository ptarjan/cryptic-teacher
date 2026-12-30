#!/usr/bin/env python3
"""A grid whose answers run a way the solver finds (`openGrid`), and a chain whose words' squares the page leaves open: the
made-up 4x4 page files, and one change breaks each check."""
import copy

import _path  # puts tools/ on sys.path
import file_typed_pages as typed
import open_grid
import puzzle_integrity

ROWS = ["....", ".r#.", "....", "...."]
LETTERS = ["TARC", "OP.E", "DINS", "GEMS"]


def page():
    clues = {"1": ("Vehicle, from its end", "4"), "2-down": ("Creature", None), "2-down-2": ("Fool", None)}
    numbers = {(0, 3): 1, (2, 0): 2}
    body, why = typed.open_puzzle(ROWS, numbers, clues, "Lights may run any way.", ("may run any way", "straight"))
    assert why is None
    return {"dimensions": {"cols": 4, "rows": 4}, **body}


def solved():
    p = page()
    for e in p["entries"]:
        x, y = e["position"]["x"], e["position"]["y"]
        e["solution"] = LETTERS[y][x:x + e["length"]]
    for item, answer in zip(p["offGrid"], ("CRAT", "DOTG", "DINS")):
        item["solution"] = answer
    return p


def test_the_rows_are_the_entries_and_the_clues_keep_their_names():
    p = page()
    assert [(e["position"]["y"], e["position"]["x"], e["length"]) for e in p["entries"]] == [
        (0, 0, 4), (1, 0, 2), (1, 3, 1), (2, 0, 4), (3, 0, 4)]
    assert [(i.get("heading"), i["label"]) for i in p["offGrid"]] == [(None, "1"), ("Down", "2"), (None, "2")]
    assert open_grid.faults(p) == [] == open_grid.faults(solved())


def test_a_line_reads_from_its_number_the_way_the_page_says():
    p = solved()
    p["offGrid"][2]["solution"] = "DIP"
    assert "does not read from its number" in open_grid.faults(p)[0]
    p["openGrid"] = {"way": "touching"}   # D, I, P bends; D, O, T, G goes on over an edge
    p["offGrid"][1]["solution"] = "DOT"
    assert open_grid.faults(p) == []


def test_a_row_with_a_clue_and_a_number_not_printed_are_refused():
    p = page()
    p["entries"][0]["clue"] = {"text": "Not a row's"}
    assert open_grid.faults(p)
    p = page()
    p["offGrid"][0]["label"] = "9"
    assert open_grid.faults(p)


def test_the_filer_holds_a_page_whose_preamble_or_numbers_do_not_say_it():
    clues = {"1": ("One", None)}
    told = ("may run any way", "")
    assert "has not the words" in typed.open_puzzle(ROWS, {(0, 0): 1}, clues, "Lights run across.", told)[1]
    assert "one printed number with a clue" in typed.open_puzzle(
        ROWS, {(0, 0): 1, (0, 1): 2}, clues, "Lights may run any way.", told)[1]


def test_an_open_chain_holds_its_lines_letters():
    chain = {"number": 9, "direction": "across", "position": {"x": 0, "y": 0}, "length": 6, "unnumbered": True,
             "chain": "open", "cells": [{"x": x, "y": 0} for x in range(3)] + [{"x": x, "y": 1} for x in (2, 1, 0)],
             "clue": {"lines": []}, "solution": "CATONE"}
    p = {"lightPaths": "line", "looseClues": True, "entries": [chain], "solutions": {"origin": "printed"},
         "offGrid": [{"label": "a", "clue": {"text": "Pet"}, "solution": "CAT"},
                     {"label": "b", "clue": {"text": "Every other square"}, "solution": "CTN"},
                     {"label": "c", "clue": {"text": "Reversed"}, "solution": "NOT"}]}
    assert puzzle_integrity.loose_faults(p) == []
    q = copy.deepcopy(p)
    q["offGrid"][0]["solution"] = "DOG"
    assert puzzle_integrity.loose_faults(q)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
