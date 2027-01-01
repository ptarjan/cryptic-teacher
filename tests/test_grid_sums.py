#!/usr/bin/env python3
"""Clue lines that only relate the numbers of an open numerical's grid (tools/grid_sums.py)."""
import _path  # puts tools/ on sys.path
import grid_sums

ROWS = ["448", "560", "216"]
HELD = {(x, y): ch for y, row in enumerate(ROWS) for x, ch in enumerate(row)}


def page(*texts, marks=(("1", 0, 0), ("2", 2, 0), ("3", 0, 2), ("4", 2, 2)), **more):
    return {"numeric": True, "openGrid": {"ownNames": True}, "marked": [{"text": t, "x": x, "y": y} for t, x, y in marks],
            "offGrid": [{"clue": {"text": text}} for text in texts], **more}


LETTERS = (("A", 0, 0), ("B", 2, 0), ("a", 0, 2), ("b", 2, 2), ("c", 1, 1))


def test_an_equation_the_grid_makes_true_is_a_statement():
    """Listener 1402's first two: 452² - 448² = 3600."""
    assert grid_sums.statements(page("(1-3)² - (1-2)² = 3600"), HELD) == ({"1-offgrid"}, None)
    assert grid_sums.statements(page("(1-2) = (2-1) - 396", "(1-4) = 466"), HELD) == ({"1-offgrid", "2-offgrid"}, None)


def test_letters_name_the_ends_and_a_dash_is_a_minus():
    """Listener 1212."""
    assert grid_sums.statements(page("AB = Aa—4", "2AB = 896 = Aa + 444", marks=LETTERS), HELD)[0] == {"1-offgrid", "2-offgrid"}
    held = {**HELD, (0, 2): "9", (1, 2): "1"}
    marks = (("j", 0, 2), ("k", 1, 2))
    assert grid_sums.statements(page("kj is prime", marks=marks), held) == ({"1-offgrid"}, None)
    assert "does not make it true" in grid_sums.statements(page("jk is prime", marks=marks), held)[1]


def test_a_false_one_refuses_the_grid():
    assert "does not make it true" in grid_sums.statements(page("(1-3) = (1-2)"), HELD)[1]


def test_what_it_cannot_read_is_left_to_want_its_answer():
    for text in ("(1-9) = 452", "AB = Aa", "Pet = cat", "A square", "(1-3) + = 452", "= 452"):
        assert grid_sums.statements(page(text), HELD) == (set(), None), text
    assert grid_sums.statements(page("Ac = Bc", marks=(("A", 0, 0), ("B", 2, 1), ("c", 1, 2))), HELD) == (set(), None)  # no straight line
    assert grid_sums.statements(page("(1-3) = 452", numeric=False), HELD) == (set(), None)
    assert grid_sums.statements(page("(1-3) = 452", openGrid={"way": "either"}), HELD) == (set(), None)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
