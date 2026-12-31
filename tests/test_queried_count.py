"""canberra-850527: a count with "?" among its figures, and a head's number set twice in its label."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import file_trove_puzzles as ftp
import file_typed_pages as typed_pages
import _calls


def test_question_marks_among_a_counts_figures_are_no_part_of_it():
    out = ftp.typed_pointers({"11-across": ("Moan of the flute? (6, 2, 4,? 4, 4, 2, 4?)", "")})
    assert out["11-across"] == ("Moan of the flute?", "6,2,4,4,4,2,4")


def test_a_count_with_no_question_mark_is_left_to_the_parser():
    typed = {"1-across": ("Words (2, 4)", "")}
    assert ftp.typed_pointers(typed) == typed


def test_the_heads_number_set_twice_is_read_once():
    assert typed_pages.linked_form("1-across", "1, 5 Call to youth?") == ", 5 Call to youth?"
    assert typed_pages.linked_form("9-across", "1, 5 Call to youth?") == "1, 5 Call to youth?"


if __name__ == "__main__":
    _calls.run(globals())
