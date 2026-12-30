"""Two readings of one formula that space it differently are one reading, and a preamble may tell a story of an editor."""
import _calls
import _path  # puts tools/ on sys.path
import file_gale_listener as fgl
import file_typed_pages as ft


def test_spaces_inside_a_formula_are_no_difference():
    assert ft.same_words("\u03d5\u2081(\u03d5\u2081 N\u2212\u03b8\u2081)", "\u03c6\u2081(\u03c6\u2081N\u2212\u03b8\u2081)")
    assert ft.same_words("\u03b8\u2081(\u03b8\u2081 N + \u03b8\u2082)", "\u03b8\u2081(\u03b8\u2081N + \u03b8\u2082)")


def test_another_sign_or_figure_is_another_formula():
    assert ft.formula("\u03b8\u2081(\u03b8\u2081 N + \u03b8\u2082)") != ft.formula("\u03b8\u2081(\u03b8\u2081N \u2212 \u03b8\u2082)")
    assert not ft.same_words("\u03b8\u2081(\u03b8\u2081 N + \u03b8\u2082)", "\u03b8\u2081(\u03b8\u2082N + \u03b8\u2082)")
    assert ft.formula("x\u00b2 + 1") != ft.formula("x2 + 1")


def test_words_are_no_formula():
    assert ft.formula("Not a (rev.) clue") == ""
    assert not ft.same_words("Take a part (of it)", "Take apart (of it)")


def test_an_editor_in_the_preambles_story_is_no_notice():
    assert not ft.loose_notice("When the editor gave him a crossword puzzle he had to code the clues.")


def test_the_notices_editor_still_is():
    assert ft.loose_notice("Solutions should be sent to the Editor of The Listener.")
    assert ft.loose_notice("The editor will open them after the closing date.")


def test_an_edge_of_single_blocks_is_no_outline():
    lattice = ["#.#.#.#", ".......", "#.#.#.#", ".......", "#.#.#.#", ".......", "#.#.#.#"]
    assert ft.outline_unheld(lattice) is None
    assert ft.outline_unheld(["##...##", *["......."] * 6]).startswith("held: outline")


def test_only_a_typed_list_with_no_counts_may_have_a_blocked_times_grid():
    sums, quick = {"1-across": {"text": "A + F"}}, {"1-across": {"text": "Dog", "enumeration": "3"}}
    assert fgl.uncounted_blocked({"typed": True, "clues": sums})
    assert not fgl.uncounted_blocked({"typed": False, "clues": sums})
    assert not fgl.uncounted_blocked({"clues": sums})
    assert not fgl.uncounted_blocked({"typed": True, "clues": {**sums, "2-down": quick["1-across"]}})


if __name__ == "__main__":
    _calls.run(globals())
