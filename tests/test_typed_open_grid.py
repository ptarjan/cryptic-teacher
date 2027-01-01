#!/usr/bin/env python3
# A typed barred grid with next to no bar or block is refused unless the page says so.
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_typed_pages as ft
import typed_forms


def test_a_blank_grid_is_refused_unless_the_page_says_so():
    blank = ["..........."] * 11
    assert ft.next_to_unmarked(blank)
    assert ft.next_to_unmarked(blank[1:] + [".....r....."])
    assert not ft.next_to_unmarked(blank, "Solvers will have to work out the directions in which they travel.")
    assert ft.next_to_unmarked(blank, "Solvers must insert the bars.")
    assert ft.next_to_unmarked(blank, "The missing numbers and bars, which would be symmetrical, need not be added.")
    assert not ft.next_to_unmarked(["..r...b...#"] + blank[1:] + ["..+...r...."])


def signs(text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "a.numbers")
        path.write_text(text, encoding="utf-8")
        return typed_forms.numbers_of(path, pairs=True), typed_forms.numbers_of(path)


def test_an_open_grid_may_print_signs_that_name_no_clue():
    assert signs("† 1 2\n* 4 5\n") == ({(1, 2): "†", (4, 5): "*"}, None)     # Listener 1049; no other page's numbers
    assert signs("162½ 0 5\n75 2 0\n") == ({(0, 5): "162½", (2, 0): "75"}, None)
    # the numbers of two lists in one square, one of them underlined (2407), in whatever order a reader types them
    both = "1 1\u0332"
    assert signs("1 0 0\n1\u0332 0 0\n")[0] == signs("1\u0332 0 0\n1 0 0\n")[0] == {(0, 0): both}
    for bad in ("† 1\n", "† 1 2\n† 1 2\n", "† 0 0\n1 0 0\n2 0 0\n3 0 0\n", "thewords 0 0\n"):
        assert signs(bad) == (None, None), bad


def test_a_label_of_letters_and_a_figure_is_kept_and_one_unread_holds_the_page():
    # the kings and queens of Listener 3654, two of them in its first square
    assert signs("W3 0 0\nM2 0 0\nJa1 0 7\n")[0] == {(0, 0): "M2 W3", (0, 7): "Ja1"}
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp, name) for name in ("a.numbers", "b.numbers", "none.numbers")]
        paths[0].write_text("Ja1 0 7\n", encoding="utf-8")
        paths[1].write_text("W3 M2 0 0\n", encoding="utf-8")
        carried = [n for p in paths if (n := typed_forms.numbers_of(p, pairs=True))]
        assert len(carried) == 1 and ft.unread_numbers([paths[0], paths[2]], carried) is None
        assert ft.unread_numbers(paths, carried).startswith("held: printed numbers")


def test_a_diagram_whose_bars_are_the_solvers():
    seen = {"barsToAdd": [True, True]}
    assert ft.bars_are_solvers([{}], {}, seen)
    assert not ft.bars_are_solvers([{}], {"1-across": {}}, seen) and not ft.bars_are_solvers([], {}, seen)
    assert not ft.bars_are_solvers([{}], {}, None)
    assert ft.bars_are_solvers([{}], {}, {"blocksToAdd": [True, True]}), "a blank diagram whose black squares are the solver's (Listener 1919)"


def test_plain_numbers_are_still_read_as_names():
    assert signs("1 0 0\n2 0 0\n") == (None, None)      # a square with two numbers and no sign: one is mistyped
    assert signs("1,16 0 0\n")[0] == {(0, 0): "1 16"}
    assert signs("1 0 0\n2 0 1\n")[0] == {(0, 0): 1, (0, 1): 2}


def test_signs_are_marked_on_a_page_whose_list_has_names_of_its_own():
    said = "The answers appear in straight lines in the completed puzzle."
    lines = [[{"label": "56,23", "clue": {"text": "A square", "enumeration": "2"}}]] * 2
    body, why = ft.open_puzzle(["...", "..."], {(0, 1): "†", (1, 2): "1 1\u0332"}, {}, said, (said, "own-names"), lines)
    assert why is None and body["marked"] == [{"x": 1, "y": 0, "text": "†"}, {"x": 2, "y": 1, "text": "1 1\u0332"}]
    assert not any(map(any, body["squareLabels"]))


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
