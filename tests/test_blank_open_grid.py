#!/usr/bin/env python3
# A blank diagram whose bars are the solver's goes to the open-grid route, and no bar comes from its solution.
import _path  # puts tools/ on sys.path
import file_typed_pages as ft

BLANK = ["....."] * 5


def fit(rows):
    return {"fit": {"rows": rows}}


def test_our_blank_fit_stands_where_no_grid_is_typed():
    barred_solution = {"a": ["..r.."] + BLANK[1:]}
    assert ft.blank_rows([fit(BLANK)], {}, barred_solution, True) == (BLANK, None)
    assert ft.blank_rows([fit(BLANK)], {}, {}, False) == (BLANK, None)


def test_a_page_that_is_not_blank_is_left_or_held():
    barred = ["..r.."] + BLANK[1:]
    assert ft.blank_rows([fit(barred)], {}, {}, False) == (None, None)
    assert ft.blank_rows([fit(barred)], {}, {}, True)[1]
    assert ft.blank_rows([], {}, {}, True)[1]
    assert ft.blank_rows([], {"a": barred, "b": barred}, {}, False) == (None, None)
    assert ft.blank_rows([], {"a": barred, "b": barred}, {}, True)[1]
    assert ft.blank_rows([fit(BLANK)], {"a": BLANK}, {}, True)[1]
    assert ft.blank_rows([fit(BLANK)], {}, {"a": ["......"] * 6}, True)[1]


def test_open_puzzle_takes_lines_already_held_alike():
    lines = [{"label": "a", "clue": {"text": "One", "enumeration": "5"}}]
    body, why = ft.open_puzzle(BLANK, {}, {}, "Bars need to be marked.", ("Bars need to be marked.", "either"),
                               settled=lines)
    assert why is None and body["offGrid"] == lines and "bars" not in body


def test_a_page_whose_answers_run_in_from_the_edges_has_one_for_each_end_of_a_line():
    told = ("The clues are the cards as played.", "either inwards")
    assert ft.bars_are_solvers([{}], {}, {}, told) and not ft.bars_are_solvers([{}], {}, {}, (told[0], "either"))
    lines = [{"clue": {"text": f"Card {k}"}} for k in range(20)]    # five rows and five columns, from both their ends
    body, why = ft.open_puzzle(BLANK, {}, {}, told[0], told, settled=lines)
    assert why is None and body["openGrid"] == {"way": "either", "inwards": True} and len(body["offGrid"]) == 20
    for some in (lines[:10], lines[1:], [*lines, lines[0]]):
        assert "5 rows and 5 columns have 20 ends" in ft.open_puzzle(BLANK, {}, {}, told[0], told, settled=some)[1]
    assert ft.open_puzzle(BLANK, {}, {}, told[0], (told[0], "either"), settled=lines[:10])[1] is None    # which counts no ends


def test_a_page_whose_lights_run_to_its_printed_bars_keeps_them():
    """Listener 3279: the two typed grids stand, bars and all, and a clue names its squares by the edges of the grid."""
    barred = ["..r.."] + BLANK[1:]
    assert ft.printed_rows({"a": barred, "b": [*barred]}, {}) == (barred, None)
    assert "one alone or differ" in ft.printed_rows({"a": barred}, {})[1]
    assert "one alone or differ" in ft.printed_rows({"a": barred, "b": BLANK}, {})[1]
    assert "not the size" in ft.printed_rows({"a": barred, "b": barred}, {"a": ["......"] * 6})[1]
    told = ("each move along the path is to an adjacent cell", "kings")
    edges = {"top": {"labels": [*"12345"]}, "left": {"labels": [*"ABCDE"]}}
    lines = [{"label": "A1-C5", "clue": {"text": "One"}}, {"heading": "Across", "label": "A1", "clue": {"text": "Two"}}]
    body, why = ft.open_puzzle(barred, {}, {}, told[0], told, edges=edges, settled=lines)
    assert why is None and body["bars"] == barred and body["openGrid"] == {"way": "kings"}
    first, second = body["offGrid"]
    assert (first["starts"], first["ends"]) == ({"x": 0, "y": 0}, {"x": 4, "y": 2})
    assert second["starts"] == {"x": 0, "y": 0} and "ends" not in second
    assert "no square, or two" in ft.open_puzzle(barred, {}, {}, told[0], told, edges=edges, settled=[{**lines[0], "label": "F1"}])[1]


def test_the_ordinal_sign_after_a_number_is_a_degree_sign():
    assert ft.squashed("a 180\u00ba turn") == ft.squashed("a 180\u00b0 turn")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
