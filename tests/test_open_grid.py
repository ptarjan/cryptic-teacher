#!/usr/bin/env python3
"""A grid whose answers run a way the solver finds (`openGrid`), and a chain whose words' squares the page leaves open: the
made-up 4x4 page files, and one change breaks each check."""
import copy

import _path  # puts tools/ on sys.path
import apply_solution
import file_typed_pages as typed
import full_squares
import open_grid
import puzzle_integrity
import solve_packet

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


def test_a_plain_page_prints_nothing_in_its_grid_and_a_line_reads_the_way_of_its_list():
    p = {"dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "openGrid": {"way": "plain"}, "looseClues": True,
         "squareLabels": [[""] * 4 for _ in range(4)], "entries": open_grid.row_entries(["...."] * 4),
         "offGrid": [{"heading": "Across", "clue": {"text": "Fish"}}, {"heading": "Down", "clue": {"text": "Trinkets"}},
                     {"clue": {"text": "Points"}}]}
    assert open_grid.faults(p) == []
    for e, row in zip(p["entries"], ("GARS", "EXXE", "MIXW", "SXXN")):
        e["solution"] = row
    for item, answer in zip(p["offGrid"], ("GARS", "GEMS", "SEWN")):
        item["solution"] = answer
    assert open_grid.faults(p) == []
    p["offGrid"][2]["solution"] = "GARS"     # an across answer in the Down list
    assert open_grid.faults(p) == ["openGrid: line 3: GARS does not read down in the grid"]
    p["squareLabels"][0][0] = "1"
    assert "empty grid" in open_grid.faults(p)[0]
    p["squareLabels"][0][0], p["offGrid"][0]["heading"] = "", "Clues"
    assert "neither an Across nor a Down" in open_grid.faults(p)[0]


def blank(way, *words):
    return {"dimensions": {"cols": 4, "rows": 2}, "lightPaths": "line", "openGrid": {"way": way}, "looseClues": True,
            "squareLabels": [[""] * 4 for _ in range(2)], "entries": open_grid.row_entries(["...."] * 2),
            "offGrid": [{"clue": {"text": "A clue"}, "solution": word} for word in words]}


def test_an_empty_page_whose_list_says_no_way_takes_a_line_either_way():
    p = blank("either", "GARS", "AX")
    assert open_grid.faults({**blank("either", None), "offGrid": [{"clue": {"text": "Fish"}}]}) == []
    for e, row in zip(p["entries"], ("GARS", "EXXE")):
        e["solution"] = row
    assert open_grid.faults(p) == []
    p["offGrid"][1]["solution"] = "XA"
    assert open_grid.faults(p) == ["openGrid: line 2: XA does not read across or down in the grid"]
    p["offGrid"][1]["solution"] = "AX"
    p["squareLabels"] = [["1", "2", "3", "4"], ["5", "6", "7", "8"]]
    assert open_grid.faults(p) == []
    p["squareLabels"][1][3] = ""
    assert "empty grid" in open_grid.faults(p)[0]
    p["squareLabels"] = [[""] * 4 for _ in range(2)]
    p["offGrid"][0]["heading"] = "Across"
    assert "says which way" in open_grid.faults(p)[0]
    assert "neither an Across nor a Down" in open_grid.faults(blank("plain", "GARS"))[0]


def test_squares_left_empty_are_filed_from_the_rows_and_read_past():
    p = {**blank("either", "GAS", "SE"), "fullSquares": [], "preamble": "Leave some squares empty",
         "preambleGrants": [{"grants": ["fullSquares"], "words": "Leave some squares empty"}]}
    rows = {"1-across": "G/A//S", "2-across": "EXXE"}
    squares, why = apply_solution.find_squares(p, rows, {})
    assert squares == [{"x": 2, "y": 0, "empty": True}] and not why
    assert "does not read" in str(open_grid.faults({**p, "offGrid": [{"clue": {}, "solution": "GAXS"}], "entries": [
        apply_solution.with_split(p, e, rows[f"{e['number']}-across"]) for e in p["entries"]]}))
    p["fullSquares"] = squares
    p["entries"] = [apply_solution.with_split(p, e, rows[f"{e['number']}-across"]) for e in p["entries"]]
    assert open_grid.faults(p) == [] == full_squares.problems(p)
    assert apply_solution.find_squares({**p, "fullSquares": []}, {**rows, "2-across": "E/XX/X/E"}, {})[1]


def test_a_solving_run_is_told_to_give_rows_and_lines():
    said = "\n".join(solve_packet.line_lines(blank("either", None)))
    assert "-offgrid" in said and "reads across or down" in said and "two strokes" not in said and "No line named" not in said
    empty = {**blank("plain", None), "preambleGrants": [{"grants": ["fullSquares"], "words": "Leave some"}]}
    assert "two strokes" in "\n".join(solve_packet.line_lines(empty))
    assert set(solve_packet.OPEN_WAYS) == set(open_grid.WAYS)


def stairs(way, rows=("CATX", "XROE", "XXWS")):
    return {"dimensions": {"cols": 4, "rows": 3}, "lightPaths": "line", "openGrid": {"way": way} if way else True,
            "looseClues": True, "squareLabels": [["1", "2", "", ""], ["3", "4", "", ""], [""] * 4],
            "entries": [{**e, "solution": row} for e, row in zip(open_grid.row_entries(["...."] * 3), rows)],
            "offGrid": [{"label": str(n), "clue": {}, "solution": answer}
                        for n, answer in enumerate(("CAROWS", "ATOE", "XRXW", "ROWS"), 1)]}


def test_stairs_go_right_then_down_and_a_solve_can_prove_them():
    assert open_grid.faults(stairs("stairs")) == []
    wrong = stairs("stairs", ("CATX", "XRAE", "XXWS"))      # one square where three lines cross
    assert open_grid.faults(wrong) == [f"openGrid: {n}: {a} does not read from its number in the grid"
                                       for n, a in ((1, "CAROWS"), (2, "ATOE"), (4, "ROWS"))]
    assert open_grid.proved_way(stairs(None)) == "stairs" and open_grid.proved_way(wrong) is None
    apart = stairs(None)
    apart["offGrid"] = apart["offGrid"][:1]                  # nothing crosses it
    assert open_grid.proved_way(apart) is None


def test_two_answers_go_in_as_the_letter_their_numbers_work_out_to():
    assert open_grid.value_letter("PUSHCARTFIVE") == "L"       # the page's own example, 64 x 42 / 42
    assert open_grid.value_letter("HEDONISTFLAN") is None and open_grid.value_letter("PUSHCART") is None
    p = {**blank("value", "PUSHCARTFIVE"), "dimensions": {"cols": 1, "rows": 1}, "squareLabels": [["1"]],
         "entries": open_grid.row_entries(["."])}
    p["offGrid"][0]["label"] = "1"
    assert open_grid.faults(p) == []
    p["entries"][0]["solution"] = "L"
    assert open_grid.faults(p) == []
    p["entries"][0]["solution"] = "M"
    assert open_grid.faults(p) == ["openGrid: 1: PUSHCARTFIVE works out to L, and its square holds M"]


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
    # a whole ring of a round board is its plain run, so it has no `cells` (Listener 3256); elsewhere a chain needs them
    ring = copy.deepcopy(p)
    del ring["entries"][0]["cells"]
    assert puzzle_integrity.loose_faults(ring)
    assert puzzle_integrity.loose_faults({**ring, "board": {"shape": "round"}}) == []


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
