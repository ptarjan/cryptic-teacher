#!/usr/bin/env python3
# A typed barred grid with next to no bar or block is refused unless the page says so.
import _path  # puts tools/ on sys.path
import file_typed_pages as ft


def test_a_blank_grid_is_refused_unless_the_page_says_so():
    blank = ["..........."] * 11
    assert ft.next_to_unmarked(blank)
    assert ft.next_to_unmarked(blank[1:] + [".....r....."])
    assert not ft.next_to_unmarked(blank, "Solvers will have to work out the directions in which they travel.")
    assert ft.next_to_unmarked(blank, "Solvers must insert the bars.")
    assert ft.next_to_unmarked(blank, "The missing numbers and bars, which would be symmetrical, need not be added.")
    assert not ft.next_to_unmarked(["..r...b...#"] + blank[1:] + ["..+...r...."])


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
