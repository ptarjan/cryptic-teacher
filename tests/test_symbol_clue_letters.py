"""A lone letter of a clue that is all symbols (a letter-and-number pair, a sum) is the print's."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import _calls
import file_held_copies
import ocr_clues


def test_symbol_clues():
    for text in ("(j, 2)", "2w + 6x + z + 2", "4z - (x + y/2 - 6)", "2w \u2014 y \u2014 z \u2014 3"):
        assert set(ocr_clues.lone_printed(text)) == set(text.split())
        assert not [t for t, why in ocr_clues.suspect(text, printed=file_held_copies.odd_alike(text)) if why == "a stray letter"]
    for text in ("round t the heart", "new t (5)", "Find the value x"):
        assert not ocr_clues.symbolic(text)


def test_an_unknown_in_a_sum_is_a_letter_printed():  # Listener 2989
    for text in ("Integer x with x²−24 a cube", "Integer x with x³+225 a square"):
        assert "x" in ocr_clues.lone_printed(text), text
    assert "x" not in ocr_clues.lone_printed("Man x with 4 on the x-ray")


def test_a_letter_dotted_or_crossed_is_printed():  # Telegraph 10599
    for text, letter in (("Could one trust him to dot more than one i without getting muddled? (5)", "i"), ("Forgot to cross his t in a letter", "t")):
        assert letter in ocr_clues.lone_printed(text), text
        assert not [t for t, why in ocr_clues.suspect(text, printed=file_held_copies.odd_alike(text)) if why == "a stray letter"]
    for text, letter in (("Cross t he road", "t"), ("More than one i dentity", "i"), ("Dot t he one", "t")):
        assert letter not in ocr_clues.lone_printed(text), text


if __name__ == "__main__":
    _calls.run(globals())
