#!/usr/bin/env python3
import _calls
import _path  # puts tools/ on sys.path


"""tools/settled_grid.py: which light two blind readings of the diagram may leave with no clue, and which bracketed number
that ends a clue is another light's and no count."""
import settled_grid as sg

LIGHTS = {"1-down": [(0, 0), (1, 0), (2, 0)], "2-down": [(0, 1), (1, 1), (2, 1)], "3-down": [(0, 2), (1, 2), (2, 2)],
          "r3c1-across": [(2, 0), (2, 1), (2, 2)], "4-across": [(1, 0), (1, 1)], "5-across": [(0, 0), (0, 1), (0, 2)]}
DOWNS = {"1-down", "2-down", "3-down"}


def test_an_unnumbered_run_in_clued_lights_needs_no_clue():
    assert sg.drawn_clueless("r3c1-across", LIGHTS, DOWNS)
    assert not sg.drawn_clueless("r3c1-across", LIGHTS, DOWNS - {"2-down"})


def test_a_numbered_light_may_go_without_only_at_two_squares():
    assert sg.drawn_clueless("4-across", LIGHTS, DOWNS)
    assert not sg.drawn_clueless("5-across", LIGHTS, DOWNS)


def test_a_bracketed_light_number_is_no_count():
    assert sg.points_on("2-down", ("See", "5"), LIGHTS)
    assert not sg.points_on("2-down", ("See", "3"), LIGHTS)
    assert not sg.points_on("2-down", ("See", "9"), LIGHTS)
    assert not sg.points_on("2-down", ("See the sights", "5"), LIGHTS)


if __name__ == "__main__":
    _calls.run(globals())
