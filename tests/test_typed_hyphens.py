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


def test_a_shortened_words_stop_before_a_comma_is_print():
    import punctuation
    for text in ('"I can call" (Henry IV., Pt. I.)', "Might also cover 11 ac., but is far more likely to rob"):
        assert punctuation.faults(text) == [] and punctuation.mended(text) == text
    assert punctuation.mended("By the water., perhaps") == "By the water, perhaps"


def test_a_closer_looks_hyphen_goes_before_a_spaced_one():
    import file_typed_pages
    typed, look = "Village name, of Anglo \u2014 Saxon origin", "Village name, of Anglo-Saxon origin"
    of = lambda text: {"a": {"3-down": (text, "6")}}
    assert file_typed_pages.settled(of(typed), one_reader=True, looks={"b": of(look)["a"]})[0]["3-down"][0] == look
    assert file_typed_pages.look_hyphens(typed, "6", {}) == typed
    assert file_typed_pages.look_hyphens(typed, "6", {"b": (look, "6"), "c": (typed, "6")}) == typed


def test_two_stops_are_an_ellipsis():
    from file_held_copies import two_stops
    assert two_stops('"The Justice . . full of') == '"The Justice \u2026 full of'
    assert two_stops("One bright spot . .") == "One bright spot \u2026"
    for text in ("[. . = CA] Mate", ". \u2014 . .", "m . . al . mania", "Landl . . d!", "a, b . . . c", "of jocose M.P. ."):
        assert two_stops(text) == text


def test_a_heading_line_is_no_clue():
    import tempfile
    from pathlib import Path
    import file_held_copies
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "x.txt"
        path.write_text("ACROSS.\nA 1 Cat (5)\nDOWN\nD 2 Dog (3)\n")
        assert file_held_copies.typed_clues([path]) == ({"1-across": ("Cat", "5"), "2-down": ("Dog", "3")}, None)


if __name__ == "__main__":
    _calls.run(globals())
