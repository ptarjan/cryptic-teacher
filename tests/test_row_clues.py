#!/usr/bin/env python3
# A page that gives its across clues by row is read as an open grid from its own words and headings (row_way).
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft


UNSAID = "Downs are normal. Each across clue is for an unspecified line (row)."
NAMED = ("Across clues are mixtures, in which the definitions of all the solutions to be entered in a named row are found "
         "in the clue in the order in which the solutions must be entered, while the rest is hidden. Down clues are in "
         "alphabetical order: all must be located in the grid by solvers.")


def line(text, count=None, label=None, heading=None):
    return {**({"heading": heading} if heading else {}), **({"label": label} if label else {}),
            "clue": {"text": text, **({"enumeration": count} if count else {})}}


def unsaid(counts=("4", "3", "4")):
    return [line("one", heading="Across"), line("two"),
            *(line("down", n, str(i), "Down" if i == 1 else None) for i, n in enumerate(counts, 1))]


def test_an_unspecified_row_is_plain_where_the_downs_fit_the_bars():
    grid = ["...", ".b.", "...", "..."]
    assert ft.row_way(UNSAID, unsaid(("4", "4")), grid, {}) == ("Each across clue is for an unspecified line", "plain")
    assert ft.row_way(UNSAID, unsaid(), grid, {}) is None                       # a down too many for the bars
    assert ft.row_way(UNSAID, unsaid(("4", "4")), grid, {(0, 0): 1}) is None    # a number is printed in the grid
    assert ft.row_way("Downs are normal.", unsaid(("4", "4")), grid, {}) is None
    assert ft.row_way(UNSAID, unsaid(("4", "4"))[1:], grid, {}) is None         # no Across heading


def test_a_named_row_is_an_edge_where_its_first_squares_print_the_names():
    lines = [line("one", "3", "1", "Across"), line("two", "2,2", "2"), line("down", "2", heading="Down")]
    grid = ["#..", "..."]
    words, way = ft.row_way(NAMED, lines, grid, {(0, 1): 1, (1, 0): 2})
    assert words in NAMED and way == "edge printed plain=down"
    assert ft.row_way(NAMED, lines, grid, {(0, 1): 1, (1, 1): 2}) is None       # a number inside the grid
    assert ft.row_way(NAMED, [*lines, line("more", "3", "5")], grid, {(0, 1): 1, (1, 0): 2}) is None
    assert ft.row_way(NAMED.split(" Down")[0], lines, grid, {(0, 1): 1, (1, 0): 2}) is None


if __name__ == "__main__":
    _calls.run(globals())
