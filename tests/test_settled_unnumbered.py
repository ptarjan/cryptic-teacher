#!/usr/bin/env python3
import _calls
import _path  # puts tools/ on sys.path


"""tools/settled_grid.py: a light the page prints no number in is taken only where the line declares it, and a declared one
that has a number, or is no light, is refused."""
import settled_grid as sg

# a 3 by 3 with no bars: its lights are 1, 2 and 3 down, 1, 4 and 5 across
ROWS = ["...", "...", "..."]
NUMBERS = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5}
LESS = {at: n for at, n in NUMBERS.items() if n != 5}


def test_every_light_numbered():
    assert set(sg.lights_named(ROWS, NUMBERS)) == {"1-across", "4-across", "5-across", "1-down", "2-down", "3-down"}


def test_an_undeclared_light_is_refused():
    assert sg.lights_named(ROWS, LESS) is None


def test_a_declared_light_is_named_by_its_square():
    lights = sg.lights_named(ROWS, LESS, {(2, 0, "across")})
    assert lights["r3c1-across"] == [(2, 0), (2, 1), (2, 2)] and "5-across" not in lights


def test_a_declared_light_with_a_number_is_refused():
    assert sg.lights_named(ROWS, NUMBERS, {(2, 0, "across")}) is None


def test_a_declared_square_that_starts_no_light_is_refused():
    assert sg.lights_named(ROWS, LESS, {(2, 0, "across"), (1, 1, "down")}) is None


def test_a_number_outside_the_rows_is_refused():
    line = {"id": "listener-1", "rows": ROWS, "by": "opus", "evidence": ["seen"], "method": "counts"}
    for y, x in ((1, 3), (3, 1), (-1, 0), (0, -1)):
        got, why = sg.checked({**line, "numbers": [[1, 0, 0], [9, y, x]]}, [])
        assert got is None and f"has 9 in row {y + 1}, column {x + 1}, outside its 3 rows of 3" in why, why


if __name__ == "__main__":
    _calls.run(globals())
