"""A typed clue that only points at two or more other lights, with no count (made up)."""
import sys

import _path  # puts tools/ on sys.path
from _check import check

import file_trove_puzzles as ftp


def test_a_pointer_at_several_lights_parses_with_its_words_as_printed():
    for text in ("See 11 and 24.", "See 8 or 25.", "See 10 across & 3 down"):
        parsed, why = ftp.typed_lists({"2-down": (text, None), "1-across": ("Old bird", "4")})
        check(why is None, why)
        got = parsed and parsed["down"][0]
        check(bool(got) and got["text"] == text and got["see"] == int(text.split()[1]), got)


def test_words_after_the_numbers_are_no_pointer():
    parsed, why = ftp.typed_lists({"2-down": ("See 11 and wait.", None), "1-across": ("Old bird", "4")})
    check(parsed is None, parsed)


def test_a_clue_that_opens_on_a_pointers_words_keeps_them():
    text = "See 21. So here's a division"
    parsed, why = ftp.typed_lists({"6-down": (text, "4,4,7"), "1-across": ("Old bird", "4")})
    check(why is None, why)
    got = parsed and parsed["down"][0]
    check(bool(got) and got["text"] == text and got["enums"] == {"4,4,7"} and got["see"] is None, got)


if __name__ == "__main__":
    from _check import fails
    test_a_pointer_at_several_lights_parses_with_its_words_as_printed()
    test_words_after_the_numbers_are_no_pointer()
    test_a_clue_that_opens_on_a_pointers_words_keeps_them()
    sys.exit(1 if fails else 0)
