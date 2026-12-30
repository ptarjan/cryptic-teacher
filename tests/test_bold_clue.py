#!/usr/bin/env python3
"""A clue the page prints in bold (`clue.bold`): filed from two agreeing readings, held where the preamble speaks of bold
clues and too few are filed, and said by the page and the solver's packet."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages
import page_html
import puzzle_integrity
import typed_forms

PREAMBLE = "The answers to the two clues in bold type are names."


def puzzle(preamble=PREAMBLE):
    return {"id": "listener-9999", "preamble": preamble,
            "entries": [{"number": n, "direction": "across", "length": 4, "clue": {"text": text} if text else {"missing": True}}
                        for n, text in enumerate(("One", "Two", "Three", ""), 1)]}


def test_the_lights_of_two_agreeing_rows_are_marked():
    laid = puzzle()
    values, why = file_typed_pages.shape_values({"boldClues": [["1-across", "3-across"]] * 2})
    assert why is None and file_typed_pages.lay_shapes(laid, values) is None
    assert [e["clue"].get("bold") for e in laid["entries"]] == [True, None, True, None] and "boldClues" not in laid
    assert file_typed_pages.shape_values({"boldClues": [["1-across"], ["2-across"]]})[1].startswith("held")


def test_a_light_with_no_clue_is_refused():
    assert all(file_typed_pages.bold_clues(puzzle(), [light]).startswith("held") for light in ("4-across", "9-down"))


def test_a_preamble_that_speaks_of_bold_clues_holds_a_page_filed_with_too_few():
    laid = puzzle()
    assert "two clues in bold and 0" in typed_forms.unkept(laid)
    file_typed_pages.bold_clues(laid, ["1-across"])
    assert "two clues in bold and 1" in typed_forms.unkept(laid)
    file_typed_pages.bold_clues(laid, ["2-across"])
    assert typed_forms.unkept(laid) is None
    assert typed_forms.unkept(puzzle("The perimeter is to be shown in bold.")) is None


def test_the_page_prints_the_words_in_bold_and_not_the_count():
    assert page_html.clue_html_text({"text": "One", "bold": True, "enumeration": "4"}) == "<b>One</b> (4)"


def test_bold_on_no_words_is_refused():
    assert puzzle_integrity.bold_faults({"entries": [{"number": 1, "direction": "across", "clue": {"missing": True, "bold": True}}]})


if __name__ == "__main__":
    _calls.run(globals())
