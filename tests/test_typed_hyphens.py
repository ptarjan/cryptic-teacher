"""file_typed_pages: a typed hyphen is joined only where the page shows it at a line's end."""
import _calls
import _path  # puts tools/ on sys.path


def test_a_hyphen_inside_a_printed_line_stays():
    import clue_text
    import file_typed_pages
    ended = file_typed_pages.ended_on([[[0, 0, 1, 1, "Pot-herb called"], [0, 0, 1, 1, "A vege-"], [0, 0, 1, 1, "table"]]])
    word, compound = lambda w: True, lambda a, b: (0, 5)
    assert clue_text.line_end_hyphens("Pot-herb and vege-table", word, compound, ended) == "Pot-herb and vegetable"


def test_a_half_that_is_no_word_needs_no_line():
    import clue_text
    import file_typed_pages
    ended = file_typed_pages.ended_on([[[0, 0, 1, 1, "a line with no hyphen"]]])
    word, compound = lambda w: w.lower() in {"document", "ment", "potherb", "pot", "herb"}, lambda a, b: (0, 5)
    assert clue_text.line_end_hyphens("docu-ment of Pot-herb", word, compound, ended) == "document of Pot-herb"


def test_a_stop_of_anag_before_its_comma_is_print():
    import punctuation
    assert punctuation.faults("Mike's anger (anag., two words).") == []


if __name__ == "__main__":
    _calls.run(globals())
