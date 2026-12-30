"""A preamble that keys a way letter ("R=reversed, U=up") holds a page whose readers all left the letter off its numbers
(Listener 2136): file_typed_pages.ways_untyped."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


KEY = "Clue numbers show the way of entry: R=reversed, U=up."


def why(preamble, *texts):
    return typed.ways_untyped({"opus": {f"{n}-across": (text, "4") for n, text in enumerate(texts, 1)}}, preamble)


def test_a_letter_no_clue_has_is_print_lost():
    assert "['R']" in why(KEY, "(8U, 18A) A clue", "Another")
    assert "['R']" in why(KEY, "(8U, 18A) A clue", "See 16R")  # the pointer has it, its light does not
    assert "['R', 'U']" in why(KEY, "A clue for R", "Another")


def test_letters_typed_or_never_keyed_pass():
    assert why(KEY, "(8U, 18A) A clue", "(16R-57) Another") is None
    assert why(KEY, "(8 U) A clue", "10 (R) Another") is None
    assert why(KEY, "U. A clue", "(R) Another") is None  # Listeners 1636, 1656
    assert why("Some answers are reversed. Clue R: up to you.", "A clue") is None
    assert why(None, "A clue") is None


if __name__ == "__main__":
    _calls.run(globals())
