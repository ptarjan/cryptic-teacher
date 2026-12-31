"""A count whose opening bracket the paper lost is read when it fills the light, and holds the page when it does not."""
import _path  # puts tools/ on sys.path

import _calls
import file_typed_pages as typed

CLUE = "Insect (Myrmeleon) (no Latin translation) 3-4)"


def test_figures_that_fill_the_light_are_its_count():
    clues, why = typed.unopened_counts({"26-across": (CLUE, "")}, {"26-across": 7})
    assert why is None
    assert clues == {"26-across": ("Insect (Myrmeleon) (no Latin translation)", "3-4")}


def test_figures_that_do_not_fill_the_light_hold_the_page():
    for text, cells in ((CLUE, {"26-across": 8}), (CLUE, {}), ("Insect16.4)", {"26-across": 4})):
        clues, why = typed.unopened_counts({"26-across": (text, "")}, cells)
        assert clues is None and why.startswith("held: 26-across"), (text, why)


def test_a_bracket_that_is_opened_is_left_alone():
    said = {"1-across": ("See the other (part 2)", ""), "2-down": ("Words 3)", "5")}
    assert typed.unopened_counts(said, {"1-across": 9, "2-down": 5}) == (said, None)


if __name__ == "__main__":
    _calls.run(globals())
