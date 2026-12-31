"""Marks the page prints at a clue that every reader left off: file_typed_pages.signs_untyped."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


def windows(*texts):
    """Our saved readings of a scan, one line of words each."""
    return [[[0, 0, 9, 9, text]] for text in texts]


def why(page, clues, preamble="", names=None, times=2):
    typing = {light: (text, None) for light, text in clues.items()}
    return typed.signs_untyped(windows(*[page] * times), {"opus": typing, "sonnet": typing}, preamble, names)


def test_a_way_letter_star_or_anag_nobody_typed_holds_the_page():
    for page, light, text, mark in (
            ("38 (3). 42B. When 19 went at Juno's, a king", "42-across", "When 19 went at Juno's, a king", "42B"),
            ("places. (28[R]) She might suitably", "28-across", "She might suitably", "28R"),
            ("(18 (R)) Blue, (25 (R) Pied with it.", "25-across", "Pied with it.", "25R"),
            ("battle. (8U)* Sweet on Hector's shield.", "8-down", "Sweet on Hector's shield.", "8U*"),
            ("(26) anag. A queen's son", "26-down", "A queen's son", "26 anag"),
            ("(36)*** Flower that betrayed", "36-down", "Flower that betrayed", "36*")):
        said = why(page, {light: text})
        assert said and f"['{mark}']" in said, (page, said)
        assert why(page, {light: text}, times=1) is None  # one window alone may be dirt


def test_a_mark_typed_as_a_name_a_label_or_in_the_clue_is_carried():
    page, light = "battle. (8U)* Sweet on Hector's shield.", "8-down"
    assert why(page, {light: "Sweet on Hector's shield."}, names={light: "(8U)*"}) is None
    assert "8*" in why(page, {light: "Sweet on Hector's shield."}, names={light: "8U"})
    assert why("(36B, 51B) Fallen into by one.", {"36-across": "(36B, 51B) Fallen into by one."}) is None
    assert why("7. R. Sheep's eye", {"7-across": "R. Sheep's eye"}) is None
    assert why("(26) anag. A queen's son", {"26-down": "anag. A queen's son"}) is None


def test_a_way_letter_in_square_brackets_is_carried_by_the_label_that_holds_it():
    for page, light, label, mark in (("places. (28[R]) She might suitably", "28-across", "(28[R])", "28R"),
                                     ("places. [(14[R])] She might suitably", "14-down", "(14[R])", "14R")):
        assert why(page, {light: "She might suitably"}, names={light: label}) is None, page
        assert f"['{mark}']" in why(page, {light: "She might suitably"}, names={light: "(%s)" % light.split("-")[0]}), page


def test_a_plain_page_and_one_window_s_dirt_hold_nothing():
    clues = {"7-across": "Browsed by goats", "17-across": "Up the wall again"}
    assert why("7. Browsed by goats. 17. Up the wall again. 27B. Other", clues) is None
    dirt = windows("7*. Browsed by goats", "7. Browsed by goats", "7* Browsed by goats", "7 Browsed by goats")
    assert typed.signs_untyped(dirt, {"a": {"7-across": ("Browsed by goats", None)}}, "") is None
    assert typed.signs_untyped([], {"a": {"7-across": ("Browsed by goats", None)}}, "") is None


def test_a_star_s_footnote_nobody_typed_holds_the_page():
    clue = {"7-across": "Browsed by goats"}
    assert "Last letter omitted." in why("*Last letter omitted.", clue)
    assert "Last two letters missing" in why("** Last two letters missing", clue)
    assert why("*Last letter omitted.", clue, preamble="Greek throughout. * Last letter omitted.") is None
    assert why("* The Editor thanks all solvers", clue) is None


if __name__ == "__main__":
    _calls.run(globals())
