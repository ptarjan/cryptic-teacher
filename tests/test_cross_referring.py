"""canberra-920817: "... eloper in 17 22 (19)? (4)" keeps its "(19)?"."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import file_typed_pages as typed_pages
import _calls


def test_a_bracketed_number_naming_another_clue_before_the_count_is_printed():
    clues = {"15-across": ("Eloper in 17 22 (19)?", "4"), "19-across": ("How to know this King", "4")}
    assert typed_pages.cross_referring(clues, set(clues)) == ["15-across"]
    assert typed_pages.cross_referring(clues, set()) == []


def test_the_clues_own_count_left_twice_is_not():
    clues = {"15-across": ("Drink back (4)", "4"), "4-down": ("Paper", "13")}
    assert typed_pages.cross_referring(clues, set(clues)) == []


def test_a_letter_alone_that_two_readers_type_alike_is_printed():
    def lights(text, *said, alike=("1-across",)):
        readings = {f"reader {i}": {"1-across": (t, "4")} for i, t in enumerate(said)}
        return typed_pages.letters_typed_twice({"1-across": (text, "4")}, set(alike), readings)
    poet, care = "Scottish poet b. 1887", "Take b . . . care with the river"
    assert lights(poet, poet, poet) == lights(care, care, care) == ["1-across"]
    assert lights(poet, poet) == []  # a lone reader, whatever a closer look says
    assert lights(poet, poet, poet, alike=()) == []
    assert lights(poet, poet, "Scottish poet 1887") == lights(poet, poet, "Scottish poet h. 1887") == []
    assert lights(poet, poet, poet, "Scottish poet 1887") == []  # a third reader saw no letter
    for other in ("Scottish poet b. 1887 rlver", "A dozen dozen poets b. 1887", "Scottish poet b. (1887"):  # another fault beside it
        assert lights(other, other, other) == [], other
    assert lights("Scottish poet", "Scottish poet", "Scottish poet") == []


def test_a_dash_after_a_bracket_of_words_stays():
    import file_trove_puzzles as ftp
    text = "Drink back Scotch (first one) \u2014 lovely and beautiful"
    parsed, why = ftp.typed_lists({"15-across": (text, "4"), "1-down": ("Some words", "4")})
    assert not why and parsed["across"][0]["text"] == text


if __name__ == "__main__":
    _calls.run(globals())
