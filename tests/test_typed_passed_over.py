"""The typed Jumbo's concise-list refusal (file_typed_pages.passed_over)."""
import _path  # puts tools/ on sys.path

import _calls
import file_typed_pages as ft
import gale_jumbo_read as gjr


def test_a_short_cryptic_clue_with_no_other_under_its_number_is_the_cryptics():
    clues = {"61-down": ("Dwarf fish", "5"), "61-across": ("Expression of grief at a loss", "5")}
    lists = ([[(61, "Expression of grief at a loss", "5")]], [[(61, "Dwarf fish", "5")]])
    assert not ft.passed_over(gjr, "61-down", clues, lists)


def test_a_concise_clue_typed_for_the_cryptics_is_caught():
    clues = {"61-down": ("Dwarf fish", "5")}
    lists = ([[(61, "Blunder, placing queen on king", "3")]], [[(61, "Dwarf fish", "5")]])
    assert ft.passed_over(gjr, "61-down", clues, lists)


if __name__ == "__main__":
    _calls.run(globals())
