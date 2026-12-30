"""The typed Jumbo's concise-list refusal (file_typed_pages.passed_over)."""
import _calls
import _path  # puts tools/ on sys.path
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


COLUMN = [(n, "A whole cryptic clue of seven or so words", "5") for n in range(1, 30)]
END = [(51, "Necklace given to Catholic", "4"), (52, "Enthusiastic cry", "4"), *((n, "Chews the cud", "9") for n in range(53, 80))]


def test_a_scrap_of_the_concise_is_no_cryptic_clue_passed_over():
    lists = ([COLUMN, [(5, "Still closed", "4"), (52, "Owl's call", "4")]], [END])
    assert not ft.passed_over(gjr, "52-down", {"52-down": ("Enthusiastic cry", "4")}, lists)


def test_a_scrap_of_the_cryptic_list_still_shows_one_passed_over():
    lists = ([COLUMN, [(52, "Dreadful row as bird leaves the ark", "4")]], [END])
    assert ft.passed_over(gjr, "52-down", {"52-down": ("Enthusiastic cry", "4")}, lists)


if __name__ == "__main__":
    _calls.run(globals())
