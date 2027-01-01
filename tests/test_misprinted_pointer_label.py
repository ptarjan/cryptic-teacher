#!/usr/bin/env python3
# A pointer line printed under a wrong number and in the wrong list (FT 10,707, 2001-09-13).
#
#     python3 tests/test_misprinted_pointer_label.py
"""A clue_number_wrong row may name the list its printed line stands in, "D 26 See 29" for an across light."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft
import source_rows

ROWS = {("made-1", "30-across"): ("D 26 See 29", "30 See 29", "a made-up row"),
        ("made-1", "26-down"): ("24 Some words (4)", "26 Some words (4)", "a made-up row")}


def with_rows(test):
    held, source_rows.CLUE_NUMBER_WRONG = source_rows.CLUE_NUMBER_WRONG, ROWS
    try:
        test()
    finally:
        source_rows.CLUE_NUMBER_WRONG = held


def test_printed_line_names_the_list():
    assert ft.printed_line("30-across", "D 26 See 29") == ("26-down", "See 29")
    assert ft.printed_line("26-down", "24 Some words (4)") == ("24-down", "Some words (4)")
    assert ft.printed_line("26-down", None) is None


def test_typed_pointer_moves_to_its_light_and_lies_over_no_clue():
    def check():
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "made-1.txt"
            p.write_text("A 29 (29, 30) Head words (8,6)\nD 24 Some words (4)\nD 26 See 29\n", encoding="utf-8")
            clues, why = ft.typed_clues([p], ft.moved_lines("made-1"))
        assert why is None
        assert clues["30-across"] == ("See 29", None)
        assert clues["26-down"] == ("Some words", "4")
        assert "24-down" not in clues
    with_rows(check)


def test_moved_clues_and_own_left_read_the_named_list():
    def check():
        assert ft.moved_clues("made-1", {"26-down": ("See 29", None)}) == {"30-across": ("See 29", None)}
        clues = {"30-across": ("See 29", None)}
        assert ft.own_left("made-1", clues, {"26-down": "x", "30-across": "y"}) == {"30-across": "y"}
        assert ft.renumbered_by("made-1", {"26-down": "r"}, clues)["30-across"] == "r"
    with_rows(check)


if __name__ == "__main__":
    _calls.run(globals())
